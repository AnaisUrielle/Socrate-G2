"""Boucle de mesure et écriture du CSV.

Le CSV brut est la **seule source de vérité** : une ligne par appel, y compris
les appels en échec. Les agrégats de T6b se recalculent à partir de lui.

Ce qui n'est volontairement PAS écrit dans le CSV :

- le texte des prompts et des réponses — garde le fichier léger et évite d'y
  déverser du contenu ;
- l'hôte du provider — une URL d'API peut contenir un identifiant.
"""
from __future__ import annotations

import csv
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional, Protocol, Sequence

from contracts.models import Message, ProviderResponse

from .metrics import MemoryProbe
from .prompts import PROMPT_SET_VERSION, BenchPrompt, default_prompts

#: Ordre des colonnes du CSV. Stable : T6b et le journal de coût en dépendent.
CSV_COLUMNS = (
    "run_id",
    "timestamp",
    "prompt_set_version",
    "provider",
    "model",
    "quantization",
    "profile",
    "prompt_id",
    "iteration",
    "latency_ms",
    "input_tokens",
    "output_tokens",
    "tokens_per_s",
    "cost_usd",
    "vram_mb",
    "rss_mb",
    "ok",
    "error",
)

#: Longueur maximale d'un message d'erreur enregistré.
MAX_ERROR_LEN = 200

#: Caractères qui, en tête de cellule, font interpréter celle-ci comme une
#: formule par Excel et LibreOffice. Neutralisés à l'écriture.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class _Provider(Protocol):
    name: str
    profile: str

    def complete(self, messages: Sequence[Message], max_tokens: int = 512,
                 temperature: float = 0.2) -> ProviderResponse: ...


@dataclass(frozen=True)
class BenchConfig:
    """Paramètres d'une campagne de mesure."""

    #: Appels de chauffe exclus des résultats. Le premier appel charge le
    #: modèle en VRAM et coûte des secondes : l'inclure fausserait la p50.
    warmup: int = 2
    #: Appels mesurés, par prompt.
    iterations: int = 10
    max_tokens: int = 256
    temperature: float = 0.2
    #: Quantisation, champ distinct et non déduit du nom du modèle.
    quantization: str = ""
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def __post_init__(self) -> None:
        if self.warmup < 0:
            raise ValueError("warmup ne peut pas être négatif")
        if self.iterations < 1:
            raise ValueError("iterations doit valoir au moins 1")
        if self.max_tokens < 1:
            raise ValueError("max_tokens doit être strictement positif")
        if not 0.0 <= self.temperature <= 2.0:
            raise ValueError("temperature doit être comprise entre 0.0 et 2.0")


@dataclass
class CallRecord:
    """Une ligne du CSV : un appel, réussi ou non."""

    run_id: str
    timestamp: str
    prompt_set_version: str
    provider: str
    model: str
    quantization: str
    profile: str
    prompt_id: str
    iteration: int
    latency_ms: Optional[float]
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    tokens_per_s: Optional[float]
    cost_usd: Optional[float]
    vram_mb: Optional[float]
    rss_mb: Optional[float]
    ok: bool
    error: str = ""


def _debit(response: ProviderResponse) -> Optional[float]:
    """Tokens de sortie par seconde. `None` si la mesure n'a pas de sens."""
    if response.latency_ms <= 0 or response.output_tokens <= 0:
        return None
    return response.output_tokens / (response.latency_ms / 1000.0)


def run_benchmark(
    provider: _Provider,
    config: BenchConfig,
    prompts: Optional[Sequence[BenchPrompt]] = None,
    probe: Optional[MemoryProbe] = None,
    on_record: Optional[object] = None,
) -> list[CallRecord]:
    """Mesure un provider et renvoie une ligne par appel mesuré.

    Les appels de chauffe sont exécutés mais **jamais** renvoyés. Un appel qui
    échoue est enregistré avec `ok=False` et n'interrompt pas la campagne :
    une panne au milieu ne doit pas faire perdre les mesures déjà obtenues.
    """
    prompts = tuple(prompts) if prompts is not None else default_prompts()
    if not prompts:
        raise ValueError("aucun prompt à mesurer")
    probe = probe if probe is not None else MemoryProbe.disabled()

    enregistrements: list[CallRecord] = []

    for prompt in prompts:
        messages = list(prompt.messages)

        for _ in range(config.warmup):
            try:
                provider.complete(messages, config.max_tokens, config.temperature)
            except Exception:  # noqa: BLE001 - la chauffe ne doit rien casser
                break

        for iteration in range(1, config.iterations + 1):
            enregistrement = _mesurer_un_appel(
                provider, config, prompt, iteration, messages, probe
            )
            enregistrements.append(enregistrement)
            if callable(on_record):
                on_record(enregistrement)

    return enregistrements


def _mesurer_un_appel(
    provider: _Provider,
    config: BenchConfig,
    prompt: BenchPrompt,
    iteration: int,
    messages: list[Message],
    probe: MemoryProbe,
) -> CallRecord:
    commun = {
        "run_id": config.run_id,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prompt_set_version": PROMPT_SET_VERSION,
        "provider": provider.name,
        "model": getattr(provider, "model", provider.name),
        "quantization": config.quantization,
        "profile": str(provider.profile),
        "prompt_id": prompt.id,
        "iteration": iteration,
    }

    try:
        reponse = provider.complete(messages, config.max_tokens, config.temperature)
    except Exception as exc:  # noqa: BLE001 - un échec est une donnée, pas un arrêt
        return CallRecord(
            **commun,
            latency_ms=None,
            input_tokens=None,
            output_tokens=None,
            tokens_per_s=None,
            cost_usd=None,
            vram_mb=None,
            rss_mb=None,
            ok=False,
            error=f"{type(exc).__name__}: {exc}"[:MAX_ERROR_LEN],
        )

    return CallRecord(
        **commun,
        latency_ms=reponse.latency_ms,
        input_tokens=reponse.input_tokens,
        output_tokens=reponse.output_tokens,
        tokens_per_s=_debit(reponse),
        cost_usd=reponse.cost_usd,
        vram_mb=probe.vram_mb(),
        rss_mb=probe.rss_mb(),
        ok=True,
    )


def _neutraliser(valeur: object) -> object:
    """Empêche qu'une cellule soit interprétée comme une formule.

    Un message d'erreur commençant par `=` ou `-` serait exécuté à l'ouverture
    du CSV dans un tableur. On préfixe par une apostrophe.
    """
    if isinstance(valeur, str) and valeur.startswith(_FORMULA_PREFIXES):
        return "'" + valeur
    return valeur


def write_csv(records: Iterable[CallRecord], chemin: Path | str) -> Path:
    """Écrit les lignes dans un CSV, en ajoutant l'en-tête si le fichier est neuf."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    nouveau = not chemin.exists() or chemin.stat().st_size == 0

    with chemin.open("a", newline="", encoding="utf-8") as fichier:
        redacteur = csv.DictWriter(fichier, fieldnames=list(CSV_COLUMNS))
        if nouveau:
            redacteur.writeheader()
        for enregistrement in records:
            ligne = asdict(enregistrement)
            redacteur.writerow({c: _neutraliser(ligne[c]) for c in CSV_COLUMNS})

    return chemin
