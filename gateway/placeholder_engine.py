"""Moteur provisoire pour `/chat` (version v0.1).

Tant que le moteur socratique de l'équipe A (`engine/`) n'est pas livré, le
service utilise ce moteur : il transmet la conversation au provider et renvoie
sa réponse telle quelle. Il ne fait ni diagnostic ni filtre anti-solution.

Il respecte le protocole `Engine` du contrat : quand l'équipe A livre le sien,
on le branche avec `create_app(engine_factory=...)` sans toucher au reste.
"""
from __future__ import annotations

from contracts.interfaces import Provider
from contracts.models import Message, SessionState, Turn

MAX_HINT_LEVEL = 4


class PlaceholderEngine:
    """Renvoie la réponse du provider, avec un niveau d'indice qui monte à chaque tour."""

    def __init__(self, provider: Provider) -> None:
        self.provider = provider

    def respond(self, state: SessionState, message: str) -> Turn:
        context = Message(
            role="system",
            content=f"Student code:\n{state.code}\n\nTests:\n{state.tests}",
        )
        messages = [context, *state.history, Message(role="user", content=message)]
        response = self.provider.complete(messages)
        return Turn(
            reply=response.text,
            hint_level=min(state.hint_level + 1, MAX_HINT_LEVEL),
            is_question=response.text.strip().endswith("?"),
            model=response.model,
            test_report=None,
        )
