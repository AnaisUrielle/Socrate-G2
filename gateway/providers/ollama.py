"""Provider pour un modèle servi localement par Ollama (tâche T5a).

Ne contient que l'appel HTTP et la traduction des erreurs d'Ollama : la
mesure de latence, le comptage des tokens et la construction de la réponse
sont assurés par `BaseProvider`.

L'hôte est lu dans la variable d'environnement `OLLAMA_HOST`, et vaut
`http://localhost:11434` par défaut. Cette variable est à documenter dans
`.env.example`.
"""
from __future__ import annotations

import os
from typing import Any, Optional

import httpx

from contracts.models import Message, ModelProfile

from .base import BaseProvider, RawCompletion
from .errors import (
    ModelNotFound,
    ProviderBadResponse,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)

DEFAULT_HOST = "http://localhost:11434"
CHAT_PATH = "/api/chat"


class OllamaProvider(BaseProvider):
    """Modèle local servi par Ollama. Coût nul par construction.

    Paramètres :
        model:     tag Ollama, par exemple "llama3.2:3b-instruct-q4_K_M".
        name:      nom court ; par défaut "ollama:<model>".
        host:      URL du serveur ; par défaut `OLLAMA_HOST` ou localhost.
        timeout_s: délai d'attente ; généreux car un SLM local peut être lent
                   au premier appel, le temps que le modèle soit chargé.
        client:    client HTTP à injecter, utilisé par les tests.
    """

    def __init__(
        self,
        model: str,
        *,
        name: Optional[str] = None,
        host: Optional[str] = None,
        timeout_s: float = 120.0,
        profile: ModelProfile = "slm",
        client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(
            name=name or f"ollama:{model}",
            model=model,
            profile=profile,
            price_in=0.0,
            price_out=0.0,
            timeout_s=timeout_s,
        )
        self.host = (host or os.getenv("OLLAMA_HOST") or DEFAULT_HOST).rstrip("/")
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=timeout_s)

    # ------------------------------------------------------------------

    def _call(
        self,
        messages: list[Message],
        max_tokens: int,
        temperature: float,
    ) -> RawCompletion:
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }

        try:
            response = self._client.post(f"{self.host}{CHAT_PATH}", json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"pas de réponse en {self.timeout_s:.0f} s",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailable(
                f"serveur Ollama injoignable sur {self.host} ({exc})",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc

        self._raise_for_status(response)
        return self._parse(response)

    # ------------------------------------------------------------------

    def _raise_for_status(self, response: httpx.Response) -> None:
        status = response.status_code
        if status < 400:
            return

        detail = self._error_detail(response)

        if status == 404:
            raise ModelNotFound(
                f"modèle absent ; lancer `ollama pull {self.model}` ({detail})",
                provider=self.name,
                model=self.model,
            )
        if status == 429:
            raise ProviderRateLimited(detail, provider=self.name, model=self.model)
        raise ProviderUnavailable(
            f"erreur HTTP {status} ({detail})", provider=self.name, model=self.model
        )

    @staticmethod
    def _error_detail(response: httpx.Response) -> str:
        try:
            body: Any = response.json()
        except ValueError:
            return (response.text or "").strip()[:200]
        if isinstance(body, dict):
            return str(body.get("error") or body)[:200]
        return str(body)[:200]

    def _parse(self, response: httpx.Response) -> RawCompletion:
        try:
            data: Any = response.json()
        except ValueError as exc:
            raise ProviderBadResponse(
                "réponse non JSON",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc

        if not isinstance(data, dict):
            raise ProviderBadResponse(
                f"réponse JSON inattendue de type {type(data).__name__}",
                provider=self.name,
                model=self.model,
            )

        message = data.get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str):
            raise ProviderBadResponse(
                "champ `message.content` absent ou invalide",
                provider=self.name,
                model=self.model,
            )

        return RawCompletion(
            text=text,
            input_tokens=_as_int(data.get("prompt_eval_count")),
            output_tokens=_as_int(data.get("eval_count")),
            model=str(data.get("model") or self.model),
        )

    # ------------------------------------------------------------------

    def close(self) -> None:
        """Ferme le client HTTP si ce provider en est propriétaire."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "OllamaProvider":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def _as_int(value: Any) -> int:
    """Convertit un compteur de tokens, en tolérant absence et valeur sale."""
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0
