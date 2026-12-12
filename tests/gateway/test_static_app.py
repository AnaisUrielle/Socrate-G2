"""Le gateway sert l'interface web (`app/`) à la racine, à côté de l'API."""
from __future__ import annotations

from fastapi.testclient import TestClient

from gateway.main import create_app


def _client(tmp_path, monkeypatch, with_index: bool) -> TestClient:
    web = tmp_path / "web"
    web.mkdir()
    if with_index:
        (web / "index.html").write_text("<h1>SOCRATE</h1>", encoding="utf-8")
        (web / "app.js").write_text("console.log('ok')", encoding="utf-8")
    monkeypatch.setenv("APP_DIR", str(web))
    return TestClient(create_app(db_path=str(tmp_path / "t.db")))


def test_index_served_at_root(tmp_path, monkeypatch):
    r = _client(tmp_path, monkeypatch, True).get("/")
    assert r.status_code == 200
    assert "SOCRATE" in r.text


def test_static_asset_served(tmp_path, monkeypatch):
    r = _client(tmp_path, monkeypatch, True).get("/app.js")
    assert r.status_code == 200


def test_api_routes_not_shadowed_by_static(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch, True)
    assert c.get("/health").json()["status"] == "ok"
    r = c.post(
        "/chat",
        json={"message": "hi", "code": "x = 1", "tests": "assert x == 1"},
    )
    assert r.status_code == 200
    assert "session_id" in r.json()
    assert c.get("/docs").status_code == 200


def test_no_static_when_no_index(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch, False)
    assert c.get("/").status_code == 404
    assert c.get("/health").status_code == 200
