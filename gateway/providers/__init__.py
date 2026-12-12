"""Providers de l'équipe B : accès unifié aux modèles.

Un provider respecte le protocole `Provider` de `contracts/`. Les deux
implémentations (locale et API) partagent `BaseProvider`, qui porte la mesure
de latence, le comptage des tokens, le calcul du coût et la gestion des
erreurs.
"""
from .base import BaseProvider, RawCompletion
from .errors import (
    ModelNotFound,
    ProviderBadResponse,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    ProviderUnavailable,
)
from .ollama import OllamaProvider
from .api_provider import ApiProvider

__all__ = [
    "BaseProvider",
    "ModelNotFound",
    "OllamaProvider",
    "ApiProvider",
    "ProviderBadResponse",
    "ProviderError",
    "ProviderRateLimited",
    "ProviderTimeout",
    "ProviderUnavailable",
    "RawCompletion",
]

