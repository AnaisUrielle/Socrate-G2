"""Tests propres à OllamaProvider (T5a).

Aucun serveur Ollama n'est requis : les échanges HTTP sont simulés. Les tests
communs à tous les providers sont dans `test_provider_contract.py`.
"""
from __future__ import annotations

import httpx
import pytest

from contracts import Message
from gateway.providers import (
    ModelNotFound,
    OllamaProvider,
    ProviderBadResponse,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)

PROMPT = [Message(role="user", content="mon test échoue")]

OK_BODY = {
    "model": "llama3.2:3b",
    "message": {"role": "assistant", "content": "Quelle ligne s'exécute avant l'erreur ?"},
    "prompt_eval_count": 31,
    "eval_count": 9,
    "done": True,
}


def make_provider(handler, **kwargs) -> OllamaProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OllamaProvider("llama3.2:3b", client=client, **kwargs)


def responder(status: int = 200, json=None, text=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if text is not None:
            return httpx.Response(status, text=text)
        return httpx.Response(status, json=json)

    return handler


def raiser(exc: Exception):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return handler


# ----------------------------------------------------------------------
# Cas nominal
# ----------------------------------------------------------------------


def test_la_reponse_du_modele_est_transmise():
    response = make_provider(responder(json=OK_BODY)).complete(PROMPT)
    assert response.text == OK_BODY["message"]["content"]
    assert response.model == "llama3.2:3b"
    assert response.profile == "slm"


def test_les_compteurs_de_tokens_viennent_du_serveur():
    """Les tokens sont lus dans la réponse, jamais estimés en comptant les mots."""
    response = make_provider(responder(json=OK_BODY)).complete(PROMPT)
    assert response.input_tokens == 31
    assert response.output_tokens == 9


def test_un_modele_local_ne_coute_rien():
    assert make_provider(responder(json=OK_BODY)).complete(PROMPT).cost_usd == 0.0


def test_la_requete_envoyee_a_ollama_est_correcte():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=OK_BODY)

    make_provider(handler).complete(PROMPT, max_tokens=128, temperature=0.7)

    assert captured["url"].endswith("/api/chat")
    body = captured["body"]
    assert body["model"] == "llama3.2:3b"
    assert body["stream"] is False, "le mode flux fausserait la mesure de latence"
    assert body["options"] == {"temperature": 0.7, "num_predict": 128}
    assert body["messages"] == [{"role": "user", "content": "mon test échoue"}]


def test_l_hote_est_configurable():
    provider = make_provider(responder(json=OK_BODY), host="http://192.168.1.10:11434/")
    assert provider.host == "http://192.168.1.10:11434"


def test_l_hote_est_lu_dans_l_environnement(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://gpu-box:11434")
    assert make_provider(responder(json=OK_BODY)).host == "http://gpu-box:11434"


# ----------------------------------------------------------------------
# Erreurs
# ----------------------------------------------------------------------


def test_serveur_eteint():
    handler = raiser(httpx.ConnectError("connection refused"))
    with pytest.raises(ProviderUnavailable, match="injoignable"):
        make_provider(handler).complete(PROMPT)


def test_delai_depasse():
    handler = raiser(httpx.ReadTimeout("too slow"))
    with pytest.raises(ProviderTimeout):
        make_provider(handler).complete(PROMPT)


def test_modele_absent():
    handler = responder(404, json={"error": "model 'llama3.2:3b' not found"})
    with pytest.raises(ModelNotFound, match="ollama pull"):
        make_provider(handler).complete(PROMPT)


def test_limite_de_debit():
    with pytest.raises(ProviderRateLimited):
        make_provider(responder(429, json={"error": "too many requests"})).complete(PROMPT)


def test_erreur_serveur():
    with pytest.raises(ProviderUnavailable, match="500"):
        make_provider(responder(500, json={"error": "boom"})).complete(PROMPT)


def test_reponse_non_json():
    with pytest.raises(ProviderBadResponse):
        make_provider(responder(200, text="<html>pas du JSON</html>")).complete(PROMPT)


def test_reponse_sans_contenu():
    with pytest.raises(ProviderBadResponse, match="message.content"):
        make_provider(responder(200, json={"model": "x", "done": True})).complete(PROMPT)


def test_compteurs_de_tokens_absents_ou_sales():
    """Un serveur qui omet les compteurs ne doit pas faire échouer l'appel."""
    body = {"model": "x", "message": {"role": "assistant", "content": "ok ?"}}
    response = make_provider(responder(json=body)).complete(PROMPT)
    assert response.input_tokens == 0 and response.output_tokens == 0


# ----------------------------------------------------------------------
# Cycle de vie
# ----------------------------------------------------------------------


def test_le_client_injecte_n_est_pas_ferme_par_le_provider():
    client = httpx.Client(transport=httpx.MockTransport(responder(json=OK_BODY)))
    with OllamaProvider("llama3.2:3b", client=client) as provider:
        provider.complete(PROMPT)
    assert not client.is_closed
    client.close()
