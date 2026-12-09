"""Erreurs communes à tous les providers de l'équipe B.

Tout échec d'appel à un modèle, qu'il vienne d'un SLM local ou d'une API
distante, remonte sous `ProviderError`. L'appelant (le service `/chat`) n'a
donc qu'un seul type à intercepter, quel que soit le provider configuré.
"""
from __future__ import annotations

from typing import Optional


class ProviderError(RuntimeError):
    """Erreur de base : échec d'un appel à un modèle."""

    def __init__(
        self,
        message: str,
        *,
        provider: str = "",
        model: str = "",
        cause: Optional[BaseException] = None,
    ) -> None:
        self.provider = provider
        self.model = model
        self.cause = cause
        prefix = f"[{provider or '?'}/{model or '?'}] "
        super().__init__(f"{prefix}{message}")


class ProviderUnavailable(ProviderError):
    """Service injoignable : Ollama éteint, hôte inaccessible, erreur 5xx."""


class ProviderTimeout(ProviderError):
    """Le modèle n'a pas répondu dans le délai imparti."""


class ProviderRateLimited(ProviderError):
    """Quota ou limite de débit atteint (principalement côté API payante)."""


class ModelNotFound(ProviderError):
    """Le modèle demandé n'existe pas chez ce provider."""


class ProviderBadResponse(ProviderError):
    """Réponse reçue mais inexploitable : JSON invalide, champs manquants."""
