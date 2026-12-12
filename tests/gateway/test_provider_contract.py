"""Tests applicables à N'IMPORTE QUEL provider.

Ces tests ne connaissent ni Ollama ni aucune API : ils vérifient uniquement ce
que le contrat exige de tout provider. Pour couvrir une nouvelle
implémentation, il suffit de l'ajouter à `ALL_PROVIDERS` ci-dessous — aucun
test n'est à réécrire.

Tout tourne sans GPU et sans clé d'API : exécutable en CI et sur n'importe
quelle machine.
"""
from __future__ import annotations

import httpx
import pytest

from contracts import FakeProvider, Message, Provider, ProviderResponse
from gateway.providers import BaseProvider, OllamaProvider, ProviderError, RawCompletion
from gateway.providers.api_provider import ApiProvider

PROMPT = [Message(role="user", content="mon code échoue sur le test test_avg")]


# ----------------------------------------------------------------------
# Providers à tester
# ----------------------------------------------------------------------


class EchoProvider(BaseProvider):
    """Provider minimal bâti sur le socle : montre tout ce qu'il reste à écrire."""

    def _call(self, messages, max_tokens, temperature) -> RawCompletion:
        return RawCompletion(
            text=f"Et si tu regardais : {messages[-1].content} ?",
            input_tokens=10,
            output_tokens=5,
        )


class BrokenProvider(BaseProvider):
    """Provider qui échoue avec une erreur quelconque, non prévue par le socle."""

    def _call(self, messages, max_tokens, temperature) -> RawCompletion:
        raise ZeroDivisionError("panne interne imprévue")


def _stubbed_ollama(**kwargs) -> OllamaProvider:
    """OllamaProvider branché sur un faux serveur : aucun service requis."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "llama3.2:3b",
                "message": {"role": "assistant", "content": "Que renvoie ta fonction ?"},
                "prompt_eval_count": 24,
                "eval_count": 7,
                "done": True,
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OllamaProvider("llama3.2:3b", client=client, **kwargs)


def _stubbed_deepseek(**kwargs) -> OllamaProvider:
    """Second SLM local (DeepSeek Coder) branché sur un faux serveur."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "deepseek-coder:1.3b",
                "message": {"role": "assistant", "content": "Quelle valeur retourne test_avg ?"},
                "prompt_eval_count": 24,
                "eval_count": 8,
                "done": True,
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OllamaProvider("deepseek-coder:1.3b", client=client, **kwargs)


def _stubbed_api(**kwargs) -> ApiProvider:
    """ApiProvider branché sur un faux serveur OpenAI-compatible."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "gpt-4o-mini",
                "choices": [
                    {"message": {"role": "assistant", "content": "Piste de réflexion."}}
                ],
                "usage": {"prompt_tokens": 18, "completion_tokens": 6},
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return ApiProvider(
        name="api",
        model="gpt-4o-mini",
        api_key="test-key",
        client=client,
        **kwargs,
    )


def _echo() -> EchoProvider:
    return EchoProvider(name="echo", model="echo-1", profile="slm")


#: Tout provider du projet, socle ou non. FakeProvider vient des contrats.
ALL_PROVIDERS = [
    pytest.param(FakeProvider, id="fake"),
    pytest.param(_echo, id="echo"),
    pytest.param(_stubbed_ollama, id="ollama"),
    pytest.param(_stubbed_deepseek, id="deepseek-coder"),
    pytest.param(_stubbed_api, id="api"),
]

#: Les providers bâtis sur le socle, qui ont en plus ses garanties.
BASE_PROVIDERS = [
    pytest.param(_echo, id="echo"),
    pytest.param(_stubbed_ollama, id="ollama"),
    pytest.param(_stubbed_deepseek, id="deepseek-coder"),
    pytest.param(_stubbed_api, id="api"),
]


# ----------------------------------------------------------------------
# Ce que tout provider doit respecter
# ----------------------------------------------------------------------


@pytest.mark.parametrize("make_provider", ALL_PROVIDERS)
def test_satisfait_le_protocole_provider(make_provider):
    assert isinstance(make_provider(), Provider)


@pytest.mark.parametrize("make_provider", ALL_PROVIDERS)
def test_renvoie_une_reponse_conforme_au_contrat(make_provider):
    response = make_provider().complete(PROMPT)

    assert isinstance(response, ProviderResponse)
    assert response.text.strip(), "le provider doit renvoyer un texte non vide"
    assert response.model, "le modèle utilisé doit être identifié"
    assert response.profile in ("slm", "api")
    assert response.latency_ms >= 0
    assert response.input_tokens >= 0 and response.output_tokens >= 0
    assert response.cost_usd >= 0


@pytest.mark.parametrize("make_provider", ALL_PROVIDERS)
def test_la_reponse_survit_a_un_aller_retour_json(make_provider):
    """La réponse doit traverser le réseau sans perte : /chat la sérialise."""
    response = make_provider().complete(PROMPT)
    assert ProviderResponse.model_validate_json(response.model_dump_json()) == response


@pytest.mark.parametrize("make_provider", ALL_PROVIDERS)
def test_un_modele_local_ne_coute_rien(make_provider):
    response = make_provider().complete(PROMPT)
    if response.profile == "slm":
        assert response.cost_usd == 0.0


# ----------------------------------------------------------------------
# Garanties supplémentaires apportées par le socle
# ----------------------------------------------------------------------


@pytest.mark.parametrize("make_provider", BASE_PROVIDERS)
def test_la_latence_est_reellement_mesuree(make_provider):
    assert make_provider().complete(PROMPT).latency_ms > 0


@pytest.mark.parametrize("make_provider", BASE_PROVIDERS)
def test_les_tokens_sont_renseignes(make_provider):
    response = make_provider().complete(PROMPT)
    assert response.input_tokens > 0 and response.output_tokens > 0


@pytest.mark.parametrize("make_provider", BASE_PROVIDERS)
@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param({"messages": []}, id="messages-vide"),
        pytest.param({"max_tokens": 0}, id="max_tokens-nul"),
        pytest.param({"temperature": -0.5}, id="temperature-negative"),
        pytest.param({"temperature": 3.0}, id="temperature-trop-haute"),
    ],
)
def test_les_arguments_invalides_sont_refuses(make_provider, kwargs):
    call = {"messages": PROMPT, **kwargs}
    with pytest.raises(ValueError):
        make_provider().complete(**call)


def test_une_erreur_imprevue_est_convertie_en_provider_error():
    """Le service /chat ne doit jamais voir fuir une exception interne."""
    provider = BrokenProvider(name="broken", model="broken-1")
    with pytest.raises(ProviderError) as raised:
        provider.complete(PROMPT)
    assert isinstance(raised.value.cause, ZeroDivisionError)
    assert raised.value.provider == "broken"


# ----------------------------------------------------------------------
# Calcul du coût, centralisé dans le socle
# ----------------------------------------------------------------------


def test_le_cout_est_nul_sans_tarif():
    assert _echo().estimate_cost(1_000_000, 1_000_000) == 0.0


def test_le_cout_suit_les_tarifs_configures():
    provider = EchoProvider(
        name="payant", model="m", profile="api", price_in=3.0, price_out=15.0
    )
    # 1 M de tokens d'entrée à 3 $ + 0,5 M de sortie à 15 $ = 10,50 $
    assert provider.estimate_cost(1_000_000, 500_000) == pytest.approx(10.50)


def test_la_configuration_invalide_est_refusee_a_la_construction():
    with pytest.raises(ValueError):
        EchoProvider(name="", model="m")
    with pytest.raises(ValueError):
        EchoProvider(name="x", model="")
    with pytest.raises(ValueError):
        EchoProvider(name="x", model="m", profile="gpu")
    with pytest.raises(ValueError):
        EchoProvider(name="x", model="m", price_in=-1.0)
    with pytest.raises(ValueError):
        EchoProvider(name="x", model="m", timeout_s=0)