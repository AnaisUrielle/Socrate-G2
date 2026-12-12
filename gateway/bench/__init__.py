"""Banc de mesure des providers (tâches T6a et T6b).

Agnostique du provider : tout ce qui respecte le protocole `Provider` peut
être mesuré, qu'il s'agisse d'un SLM local ou d'une API distante.

Le CSV brut produit par `runner` est la **seule source de vérité** : une ligne
par appel. Les agrégats (p50, p95, débit) sont toujours recalculés à partir de
lui, jamais stockés à sa place.
"""
from .metrics import MemoryProbe, percentile, summarize
from .prompts import PROMPT_SET_VERSION, BenchPrompt, default_prompts
from .runner import CSV_COLUMNS, BenchConfig, CallRecord, run_benchmark, write_csv

__all__ = [
    "BenchConfig",
    "BenchPrompt",
    "CSV_COLUMNS",
    "CallRecord",
    "MemoryProbe",
    "PROMPT_SET_VERSION",
    "default_prompts",
    "percentile",
    "run_benchmark",
    "summarize",
    "write_csv",
]
