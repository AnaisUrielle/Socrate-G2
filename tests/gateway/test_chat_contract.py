"""Tests de contrat du service `/chat` (tâche T3).

Ils vérifient que le service respecte `ChatRequest` et `ChatResponse` de
`contracts/`, les codes d'erreur annoncés dans la description OpenAPI, et la
persistance des sessions. Ils tournent avec le `FakeProvider` : ni clé d'API,
ni GPU.
"""
from __future__ import annotations

import importlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from contracts import CONTRACT_VERSION, ChatResponse
import gateway.main as main_module
from gateway.main import create_app
from gateway.providers.errors import (
    ProviderBadResponse,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)

START = {
    "message": "my code fails",
    "code": "def avg(xs): return sum(xs) / len(xs)",
    "tests": "def test_avg(): assert avg([]) == 0",
}


@pytest.fixture()
def app(tmp_path):
    return create_app(db_path=str(tmp_path / "test.db"))


@pytest.fixture()
def client(app):
    return TestClient(app)


def _start(client):
    response = client.post("/chat", json=START)
    assert response.status_code == 200
    return response.json()


# ---------- réponse conforme au contrat ----------

def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "contract_version": CONTRACT_VERSION}


def test_starting_a_session_returns_a_valid_chat_response(client):
    body = _start(client)
    parsed = ChatResponse.model_validate(body)
    assert parsed.session_id
    assert parsed.contract_version == CONTRACT_VERSION
    assert parsed.turn.is_question is True
    assert 0 <= parsed.turn.hint_level <= 4


def test_same_request_gives_the_same_reply_with_the_fake_provider(client):
    assert _start(client)["turn"]["reply"] == _start(client)["turn"]["reply"]


def test_two_sessions_get_different_ids(client):
    assert _start(client)["session_id"] != _start(client)["session_id"]


# ---------- requêtes invalides ----------

@pytest.mark.parametrize("missing", ["code", "tests"])
def test_starting_a_session_requires_code_and_tests(client, missing):
    payload = {k: v for k, v in START.items() if k != missing}
    assert client.post("/chat", json=payload).status_code == 422


@pytest.mark.parametrize("message", ["", "   "])
def test_empty_message_is_rejected(client, message):
    assert client.post("/chat", json={**START, "message": message}).status_code == 422


def test_unknown_field_is_rejected(client):
    assert client.post("/chat", json={**START, "surprise": 1}).status_code == 422


def test_missing_message_is_rejected(client):
    payload = {k: v for k, v in START.items() if k != "message"}
    assert client.post("/chat", json=payload).status_code == 422


def test_unknown_session_is_a_404(client):
    response = client.post("/chat", json={"session_id": "does-not-exist", "message": "hi"})
    assert response.status_code == 404


# ---------- sessions ----------

def test_follow_up_keeps_the_session_and_its_history(client, app):
    sid = _start(client)["session_id"]
    assert len(app.state.store.get_session(sid).history) == 2
    second = client.post("/chat", json={"session_id": sid, "message": "still stuck"})
    assert second.status_code == 200 and second.json()["session_id"] == sid
    assert len(app.state.store.get_session(sid).history) == 4


def test_hint_level_never_leaves_the_contract_range(client):
    sid = _start(client)["session_id"]
    for _ in range(8):
        turn = client.post("/chat", json={"session_id": sid, "message": "help"}).json()["turn"]
        assert 0 <= turn["hint_level"] <= 4


def test_new_code_on_a_follow_up_replaces_the_stored_code(client, app):
    sid = _start(client)["session_id"]
    client.post("/chat", json={"session_id": sid, "message": "fixed?", "code": "def avg(xs): return 0"})
    assert app.state.store.get_session(sid).code == "def avg(xs): return 0"


def test_session_survives_an_app_restart(tmp_path):
    path = str(tmp_path / "restart.db")
    first = TestClient(create_app(db_path=path))
    sid = first.post("/chat", json=START).json()["session_id"]
    second = TestClient(create_app(db_path=path))
    assert second.post("/chat", json={"session_id": sid, "message": "back"}).status_code == 200


# ---------- erreurs du provider ----------

class _FailingProvider:
    name = "failing"
    profile = "api"

    def __init__(self, error):
        self.error = error

    def complete(self, messages, max_tokens=512, temperature=0.2):
        raise self.error


@pytest.mark.parametrize(
    "error, status",
    [
        (ProviderRateLimited("quota", provider="api", model="m"), 429),
        (ProviderTimeout("slow", provider="api", model="m"), 504),
        (ProviderUnavailable("down", provider="api", model="m"), 502),
        (ProviderBadResponse("garbage", provider="api", model="m"), 502),
    ],
)
def test_provider_errors_become_the_documented_http_errors(tmp_path, error, status):
    app = create_app(provider=_FailingProvider(error), db_path=str(tmp_path / "e.db"))
    response = TestClient(app).post("/chat", json=START)
    assert response.status_code == status
    assert "detail" in response.json()


def test_a_failed_first_turn_creates_no_session_but_is_logged(tmp_path):
    app = create_app(
        provider=_FailingProvider(ProviderUnavailable("down", provider="api", model="m")),
        db_path=str(tmp_path / "e.db"),
    )
    TestClient(app).post("/chat", json=START)
    count = app.state.store._conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    failed = app.state.store._conn.execute("SELECT COUNT(*) FROM calls WHERE ok = 0").fetchone()[0]
    assert count == 0 and failed == 1


# ---------- coût ----------

def test_session_cost_endpoint(client):
    sid = _start(client)["session_id"]
    client.post("/chat", json={"session_id": sid, "message": "again"})
    cost = client.get(f"/sessions/{sid}/cost").json()
    assert cost["session_id"] == sid and cost["calls"] == 2 and cost["cost_usd"] == 0.0


def test_session_cost_of_unknown_session_is_a_404(client):
    assert client.get("/sessions/nope/cost").status_code == 404


# ---------- description OpenAPI ----------

@pytest.fixture()
def schema(client):
    return client.get("/openapi.json").json()


def test_openapi_describes_chat_with_the_contract_models(schema):
    operation = schema["paths"]["/chat"]["post"]
    assert operation["summary"]
    body_ref = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    ok_ref = operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    assert body_ref.endswith("/ChatRequest") and ok_ref.endswith("/ChatResponse")


def test_openapi_documents_every_error_code_of_chat(schema):
    documented = set(schema["paths"]["/chat"]["post"]["responses"])
    assert {"200", "404", "422", "429", "502", "504"} <= documented


def test_openapi_version_follows_the_contract_version(schema):
    assert schema["info"]["version"] == CONTRACT_VERSION


def test_interactive_docs_are_served(client):
    assert client.get("/docs").status_code == 200


# ---------- point d'entrée utilisé par Docker ----------

def test_module_level_app_is_built_lazily_from_db_path(tmp_path, monkeypatch):
    db_file = tmp_path / "lazy.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    module = importlib.reload(main_module)  # repart d'un module neuf
    assert not db_file.exists()  # l'import ne crée aucune base
    built = module.app  # équivalent de `uvicorn gateway.main:app`
    assert isinstance(built, FastAPI) and db_file.exists()
    assert module.app is built  # construit une seule fois
    importlib.reload(main_module)
