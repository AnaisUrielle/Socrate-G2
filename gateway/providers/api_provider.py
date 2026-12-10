from __future__ import annotations

import os
import time
from typing import Any, Optional

import httpx

from contracts.models import Message

from .base import BaseProvider, RawCompletion
from .errors import (
    ModelNotFound,
    ProviderBadResponse,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)


class ApiProvider(BaseProvider):
    """Provider pour une API distante compatible OpenAI (/chat/completions).

    Gère l'authentification par clé, les quotas locaux (requêtes et tokens),
    la traduction des erreurs HTTP en erreurs métier, et les retries avec
    backoff exponentiel sur les erreurs temporaires (429, 5xx, timeout).
    """

    def __init__(
        self,
        *,
        name: str = "api",
        model: str,
        base_url: str = "https://api.openai.com/v1",
        api_key: Optional[str] = None,
        api_key_env: str = "OPENAI_API_KEY",
        price_in: float = 0.0,
        price_out: float = 0.0,
        timeout_s: float = 30.0,
        max_retries: int = 3,
        backoff_s: float = 0.5,
        max_requests: Optional[int] = None,
        max_tokens_budget: Optional[int] = None,
        client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(
            name=name,
            model=model,
            profile="api",
            price_in=price_in,
            price_out=price_out,
            timeout_s=timeout_s,
        )
        resolved_key = (
            api_key
            if api_key is not None
            else (os.getenv(api_key_env) or os.getenv("LLM_API_KEY") or "")
        ).strip()
        if not resolved_key:
            raise ValueError(
                f"Clé API manquante : renseignez `api_key` ou la variable d'environnement "
                f"`{api_key_env}` / `LLM_API_KEY`."
            )

        self.base_url = base_url.rstrip("/")
        self.api_key = resolved_key
        self.max_retries = max(0, int(max_retries))
        self.backoff_s = max(0.0, float(backoff_s))
        self.max_requests = max_requests
        self.max_tokens_budget = max_tokens_budget
        self._requests_used = 0
        self._tokens_used = 0
        self.last_attempts: int = 0
        self.last_attempt_latency_ms: float = 0.0
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=self.timeout_s)

    # Quotas
    def _check_quota_before_call(self, max_tokens: int) -> None:
        if self.max_requests is not None and self._requests_used >= self.max_requests:
            raise ProviderRateLimited(
                f"Quota de requêtes atteint ({self._requests_used}/{self.max_requests})",
                provider=self.name,
                model=self.model,
            )
        if (
            self.max_tokens_budget is not None
            and self._tokens_used + max_tokens > self.max_tokens_budget
        ):
            raise ProviderRateLimited(
                f"Quota de tokens dépassé ({self._tokens_used} utilisés, "
                f"budget {self.max_tokens_budget})",
                provider=self.name,
                model=self.model,
            )

    def _record_usage(self, input_tokens: int, output_tokens: int) -> None:
        self._requests_used += 1
        self._tokens_used += max(0, input_tokens) + max(0, output_tokens)

    @staticmethod
    def _retry_delay_s(
        exc: ProviderError,
        attempt: int,
        backoff_s: float,
        retry_after_s: Optional[float] = None,
    ) -> float:
        default_delay = backoff_s * (2**attempt)
        if isinstance(exc, ProviderRateLimited) and retry_after_s is not None:
            return max(0.0, retry_after_s)
        return default_delay

    @staticmethod
    def _parse_retry_after(response: httpx.Response) -> Optional[float]:
        header = response.headers.get("Retry-After")
        if not header:
            return None
        try:
            val = float(header.strip())
            return val if val >= 0 else None
        except ValueError:
            return None

    # Erreurs HTTP
    def _map_http_error(self, response: httpx.Response) -> ProviderError:
        status = response.status_code
        detail = response.text[:300]
        if status == 429:
            err = ProviderRateLimited(
                f"Limite de débit ou quota dépassé (HTTP 429) : {detail}",
                provider=self.name,
                model=self.model,
            )
            err._retry_after_s = self._parse_retry_after(response)  # type: ignore[attr-defined]
            return err
        if status in (401, 403):
            return ProviderError(
                f"Authentification refusée (HTTP {status}), vérifier la clé API : {detail}",
                provider=self.name,
                model=self.model,
            )
        if status == 404:
            return ModelNotFound(
                f"Modèle ou endpoint introuvable (HTTP 404) : {detail}",
                provider=self.name,
                model=self.model,
            )
        if status >= 500:
            return ProviderUnavailable(
                f"Erreur serveur (HTTP {status}) : {detail}",
                provider=self.name,
                model=self.model,
            )
        return ProviderError(
            f"Erreur HTTP {status} : {detail}",
            provider=self.name,
            model=self.model,
        )

    # Appel unique
    def _send_once(
        self,
        messages: list[Message],
        max_tokens: int,
        temperature: float,
    ) -> RawCompletion:
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        try:
            resp = self._client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=self.timeout_s,
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeout(
                f"Timeout lors de l'appel à l'API : {exc}",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailable(
                f"Erreur réseau lors de l'appel à l'API : {exc}",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc

        if resp.status_code >= 400:
            raise self._map_http_error(resp)

        try:
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderBadResponse(
                f"Réponse de l'API illisible : {exc}",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc

        if not isinstance(text, str):
            raise ProviderBadResponse(
                "Le texte de la réponse n'est pas une chaîne de caractères",
                provider=self.name,
                model=self.model,
            )

        usage = data.get("usage") or {}
        return RawCompletion(
            text=text,
            model=str(data.get("model") or self.model),
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
        )

    # Appel avec quotas et retries (point d'entrée appelé par BaseProvider)
    def _call(
        self,
        messages: list[Message],
        max_tokens: int,
        temperature: float,
    ) -> RawCompletion:
        self._check_quota_before_call(max_tokens)
        attempt = 0
        while True:
            t0 = time.perf_counter()
            try:
                raw = self._send_once(messages, max_tokens, temperature)
            except (ProviderRateLimited, ProviderUnavailable, ProviderTimeout) as exc:
                self.last_attempt_latency_ms = (time.perf_counter() - t0) * 1000.0
                self.last_attempts = attempt + 1
                if attempt >= self.max_retries:
                    raise
                retry_after = getattr(exc, "_retry_after_s", None)
                delay = self._retry_delay_s(exc, attempt, self.backoff_s, retry_after)
                if delay > 0:
                    time.sleep(delay)
                attempt += 1
                continue

            self.last_attempt_latency_ms = (time.perf_counter() - t0) * 1000.0
            self.last_attempts = attempt + 1
            self._record_usage(raw.input_tokens, raw.output_tokens)
            return raw

    def close(self) -> None:
        """Ferme le client HTTP si ce provider en est propriétaire."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "ApiProvider":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


# Alias de compatibilité avec l'ancien nom de la classe.
APIProvider = ApiProvider