"""Tests propres à ApiProvider (T4 / T5b).

Aucun serveur externe ni clé API n'est requis : les échanges HTTP sont
simulés avec `httpx.MockTransport`. Les tests communs à tous les providers
sont dans `test_provider_contract.py`.
"""
from __future__ import annotations

import json

import httpx
import pytest

from contracts import Message
from gateway.providers.api_provider import ApiProvider
from gateway.providers.errors import (
    ModelNotFound,
    ProviderBadResponse,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)

PROMPT = [Message(role="user", content="mon test échoue")]

OK_BODY = {
    "id": "chatcmpl-test",
    "model": "gpt-4o-mini",
    "choices": [
        {"message": {"role": "assistant", "content": "Quelle ligne s'exécute avant l'erreur ?"}}
    ],
    "usage": {
        "prompt_tokens": 20,
        "completion_tokens": 10,
    },
}


def make_provider(handler, **kwargs) -> ApiProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    defaults = {
        "name": "api-test",
        "model": "gpt-4o-mini",
        "api_key": "test-secret",
        "max_retries": 0,
        "backoff_s": 0.0,
        "client": client,
    }
    defaults.update(kwargs)
    return ApiProvider(**defaults)


def responder(status: int = 200, json_data=None, text: str | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if text is not None:
            return httpx.Response(status, text=text)
        return httpx.Response(status, json=json_data)

    return handler


def raiser(exc: Exception):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


# ----------------------------------------------------------------------
# Cas nominal & coût
# ----------------------------------------------------------------------


def test_la_requete_envoyee_a_l_api_est_correcte():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=OK_BODY)

    response = make_provider(handler, base_url="https://example.test/v1").complete(
        PROMPT, max_tokens=256, temperature=0.4
    )

    assert captured["url"] == "https://example.test/v1/chat/completions"
    assert captured["auth"] == "Bearer test-secret"
    assert captured["body"] == {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": "mon test échoue"}],
        "max_tokens": 256,
        "temperature": 0.4,
    }
    assert response.text == "Quelle ligne s'exécute avant l'erreur ?"
    assert response.profile == "api"
    assert response.input_tokens == 20
    assert response.output_tokens == 10


def test_le_cout_est_calcule_selon_les_tarifs():
    # 1 000 000 tokens entrée à 2.0 $ + 500 000 sortie à 4.0 $ = 4.0 $
    body = {
        "model": "gpt-4o-mini",
        "choices": [{"message": {"role": "assistant", "content": "Pourquoi ?"}}],
        "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 500_000},
    }
    provider = make_provider(
        responder(200, json_data=body),
        price_in=2.0,
        price_out=4.0,
    )
    response = provider.complete(PROMPT)
    assert response.cost_usd == pytest.approx(4.0)


def test_usage_avec_valeurs_none_ne_fait_pas_echouer():
    body = {
        "model": "gpt-4o-mini",
        "choices": [{"message": {"role": "assistant", "content": "Et alors ?"}}],
        "usage": {"prompt_tokens": None, "completion_tokens": None},
    }
    response = make_provider(responder(200, json_data=body)).complete(PROMPT)
    assert response.input_tokens == 0
    assert response.output_tokens == 0


# ----------------------------------------------------------------------
# Erreurs & retries
# ----------------------------------------------------------------------


def test_erreurs_http_mappées_correctement():
    with pytest.raises(ProviderRateLimited):
        make_provider(responder(429, json_data={"error": "rate limit"})).complete(PROMPT)

    with pytest.raises(ModelNotFound):
        make_provider(responder(404, json_data={"error": "not found"})).complete(PROMPT)

    with pytest.raises(ProviderUnavailable):
        make_provider(responder(503, json_data={"error": "down"})).complete(PROMPT)

    with pytest.raises(ProviderError):
        make_provider(responder(401, json_data={"error": "unauthorized"})).complete(PROMPT)


def test_timeout_et_erreur_reseau():
    with pytest.raises(ProviderTimeout):
        make_provider(raiser(httpx.ReadTimeout("timed out"))).complete(PROMPT)

    with pytest.raises(ProviderUnavailable):
        make_provider(raiser(httpx.ConnectError("network down"))).complete(PROMPT)


def test_reponse_malformee_leve_provider_bad_response():
    with pytest.raises(ProviderBadResponse):
        make_provider(responder(200, text="pas du json")).complete(PROMPT)

    with pytest.raises(ProviderBadResponse):
        make_provider(responder(200, json_data={"choices": []})).complete(PROMPT)


def test_retry_sur_erreur_transitoire_puis_succes():
    calls = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(500, json={"error": "temporary"})
        return httpx.Response(200, json=OK_BODY)

    provider = make_provider(handler, max_retries=2, backoff_s=0.0)
    response = provider.complete(PROMPT)
    assert calls["count"] == 2
    assert response.text == OK_BODY["choices"][0]["message"]["content"]


# ----------------------------------------------------------------------
# Quotas
# ----------------------------------------------------------------------


def test_quota_nombre_de_requetes_atteint():
    provider = make_provider(responder(200, json_data=OK_BODY), max_requests=1)
    provider.complete(PROMPT)
    with pytest.raises(ProviderRateLimited):
        provider.complete(PROMPT)


def test_quota_budget_tokens_depasse():
    provider = make_provider(responder(200, json_data=OK_BODY), max_tokens_budget=25)
    with pytest.raises(ProviderRateLimited):
        provider.complete(PROMPT, max_tokens=30)