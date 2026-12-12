"""Journalisation des appels modèle (tâche T2).

Le moteur de l'équipe A appelle `provider.complete(...)` lui-même. Pour que
chaque appel soit consigné avec sa latence, ses tokens et son coût sans que le
moteur ait à s'en occuper, le service lui donne un `LoggingProvider` : il
enveloppe le vrai provider et écrit dans le journal SQLite.

La session concernée est transmise par une variable de contexte
(`session_scope`), ce qui évite d'ajouter un paramètre à `complete()` et donc
de modifier le contrat `Provider`.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional, Sequence

from contracts.models import Message, ModelProfile, ProviderResponse

from .store import SessionStore

_current_session: ContextVar[Optional[str]] = ContextVar("current_session", default=None)


@contextmanager
def session_scope(session_id: Optional[str]) -> Iterator[None]:
    """Rattache à `session_id` les appels modèle faits dans le bloc."""
    token = _current_session.set(session_id)
    try:
        yield
    finally:
        _current_session.reset(token)


class LoggingProvider:
    """Provider qui journalise chaque appel de l'objet qu'il enveloppe."""

    def __init__(self, inner, store: SessionStore) -> None:
        self._inner = inner
        self._store = store

    @property
    def name(self) -> str:
        return self._inner.name

    @property
    def profile(self) -> ModelProfile:
        return self._inner.profile

    def complete(
        self,
        messages: Sequence[Message],
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> ProviderResponse:
        session_id = _current_session.get()
        started = time.perf_counter()
        try:
            response = self._inner.complete(messages, max_tokens, temperature)
        except Exception as exc:
            self._store.log_call(
                session_id,
                model=self._inner.name,
                profile=self._inner.profile,
                latency_ms=(time.perf_counter() - started) * 1000.0,
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
            )
            raise
        self._store.log_response(session_id, response)
        return response
