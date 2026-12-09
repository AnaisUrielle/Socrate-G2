"""Socle commun aux providers de l'équipe B.

`BaseProvider` implémente `complete()` une fois pour toutes : chronométrage,
relevé des tokens, calcul du coût, construction du `ProviderResponse` défini
dans `contracts/`, et conversion de toute erreur en `ProviderError`.

Une sous-classe n'écrit jamais `complete()`. Elle implémente uniquement
`_call()`, qui fait l'appel brut au modèle et renvoie un `RawCompletion`.

Conséquence : la latence, les tokens et le coût sont mesurés exactement de la
même façon pour un SLM local et pour une API distante, donc les chiffres sont
comparables (benchmark T6a/T6b, journal de coût T2).

Rien n'est ajouté ici au format d'échange entre équipes : `RawCompletion` est
interne au gateway. Toute évolution de `contracts/` exige un RFC.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Sequence

from contracts.models import Message, ModelProfile, ProviderResponse

from .errors import ProviderBadResponse, ProviderError

TOKENS_PER_MILLION = 1_000_000

#: Profils autorisés par le contrat.
VALID_PROFILES: tuple[str, ...] = ("slm", "api")


@dataclass(frozen=True)
class RawCompletion:
    """Résultat brut d'un appel modèle, avant mise au format du contrat.

    Type interne au gateway : il ne circule pas entre les équipes.

    `model` permet au provider de remonter le nom réel renvoyé par le service
    quand il diffère de celui demandé ; laissé vide, le nom configuré est
    utilisé.
    """

    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""


class BaseProvider(ABC):
    """Socle de tous les providers. Satisfait le protocole `Provider`.

    Paramètres :
        name:      nom court du provider, repris dans les journaux et les CSV.
        model:     identifiant réel du modèle (tag Ollama, nom côté API).
        profile:   "slm" ou "api", recopié tel quel dans la réponse.
        price_in:  prix par million de tokens d'entrée, en USD. 0 si local.
        price_out: prix par million de tokens de sortie, en USD. 0 si local.
        timeout_s: délai au-delà duquel l'appel est abandonné.

    Le socle ne lit aucun fichier de configuration : il reçoit ces valeurs
    déjà prêtes. C'est au chargeur de `models.yaml` de les lui fournir, ce qui
    rend les deux morceaux indépendants l'un de l'autre.
    """

    def __init__(
        self,
        *,
        name: str,
        model: str,
        profile: ModelProfile = "slm",
        price_in: float = 0.0,
        price_out: float = 0.0,
        timeout_s: float = 60.0,
    ) -> None:
        if not name:
            raise ValueError("name ne peut pas être vide")
        if not model:
            raise ValueError("model ne peut pas être vide")
        if profile not in VALID_PROFILES:
            raise ValueError(f"profile doit valoir {VALID_PROFILES}, reçu {profile!r}")
        if price_in < 0 or price_out < 0:
            raise ValueError("les prix ne peuvent pas être négatifs")
        if timeout_s <= 0:
            raise ValueError("timeout_s doit être strictement positif")

        self.name = name
        self.model = model
        self.profile: ModelProfile = profile
        self.price_in = float(price_in)
        self.price_out = float(price_out)
        self.timeout_s = float(timeout_s)

    # ------------------------------------------------------------------
    # Partie publique : identique pour tous les providers
    # ------------------------------------------------------------------

    def complete(
        self,
        messages: Sequence[Message],
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> ProviderResponse:
        """Appelle le modèle et renvoie une réponse au format du contrat.

        Lève `ProviderError` (ou l'une de ses sous-classes) si l'appel échoue,
        et `ValueError` si les arguments sont invalides.
        """
        messages = self._validate_call_args(messages, max_tokens, temperature)

        started = time.perf_counter()
        raw = self._invoke(messages, max_tokens, temperature)
        latency_ms = (time.perf_counter() - started) * 1000.0

        if not isinstance(raw, RawCompletion) or not isinstance(raw.text, str):
            raise ProviderBadResponse(
                "le provider n'a pas renvoyé un RawCompletion exploitable",
                provider=self.name,
                model=self.model,
            )

        input_tokens = max(0, int(raw.input_tokens or 0))
        output_tokens = max(0, int(raw.output_tokens or 0))

        return ProviderResponse(
            text=raw.text,
            model=raw.model or self.model,
            profile=self.profile,
            latency_ms=latency_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=self.estimate_cost(input_tokens, output_tokens),
        )

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Coût en USD de l'appel. Toujours 0.0 pour un modèle local."""
        total = input_tokens * self.price_in + output_tokens * self.price_out
        return max(0.0, total / TOKENS_PER_MILLION)

    # ------------------------------------------------------------------
    # Partie à implémenter par chaque provider
    # ------------------------------------------------------------------

    @abstractmethod
    def _call(
        self,
        messages: list[Message],
        max_tokens: int,
        temperature: float,
    ) -> RawCompletion:
        """Appel brut au modèle. Seule méthode à écrire dans une sous-classe.

        Doit lever une sous-classe de `ProviderError` adaptée en cas d'échec ;
        toute autre exception sera enveloppée par le socle.
        """

    # ------------------------------------------------------------------
    # Interne
    # ------------------------------------------------------------------

    def _invoke(
        self,
        messages: list[Message],
        max_tokens: int,
        temperature: float,
    ) -> RawCompletion:
        """Exécute `_call` en garantissant que toute erreur est enveloppée."""
        try:
            return self._call(messages, max_tokens, temperature)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001 - conversion volontaire
            raise ProviderError(
                f"échec de l'appel au modèle : {exc}",
                provider=self.name,
                model=self.model,
                cause=exc,
            ) from exc

    def _validate_call_args(
        self,
        messages: Sequence[Message],
        max_tokens: int,
        temperature: float,
    ) -> list[Message]:
        if not messages:
            raise ValueError("messages ne peut pas être vide")
        listed = list(messages)
        for item in listed:
            if not isinstance(item, Message):
                raise ValueError(
                    f"messages doit contenir des Message, reçu {type(item).__name__}"
                )
        if max_tokens <= 0:
            raise ValueError("max_tokens doit être strictement positif")
        if not 0.0 <= temperature <= 2.0:
            raise ValueError("temperature doit être comprise entre 0.0 et 2.0")
        return listed

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(name={self.name!r}, model={self.model!r}, "
            f"profile={self.profile!r})"
        )
