"""Ligne de commande du banc de mesure (T6a).

    python -m gateway.bench --model qwen2.5-coder:3b --quantization q4_K_M
    python -m gateway.bench --fake          # sans GPU, pour la CI

Le banc ne connaît aucun provider en particulier : `--fake` sert à vérifier
le banc lui-même, et le même code mesurera l'ApiProvider sans modification.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from contracts import FakeProvider

from .metrics import MemoryProbe, summarize
from .prompts import PROMPT_SET_VERSION, default_prompts
from .runner import BenchConfig, CallRecord, run_benchmark, write_csv

DEFAULT_OUT = Path("gateway/bench/results/bench.csv")


def build_parser() -> argparse.ArgumentParser:
    analyseur = argparse.ArgumentParser(
        prog="python -m gateway.bench",
        description="Mesure la latence, le débit, la mémoire et le coût d'un provider.",
    )
    analyseur.add_argument("--model", default="", help="tag du modèle Ollama")
    analyseur.add_argument(
        "--quantization", default="",
        help="quantisation, champ distinct dans le CSV (ex. q4_K_M)",
    )
    analyseur.add_argument(
        "--host", default=None,
        help="URL du serveur Ollama ; par défaut OLLAMA_HOST ou localhost",
    )
    analyseur.add_argument("--iterations", type=int, default=10)
    analyseur.add_argument(
        "--warmup", type=int, default=2,
        help="appels de chauffe exclus des résultats (le 1er charge le modèle)",
    )
    analyseur.add_argument("--max-tokens", type=int, default=256)
    analyseur.add_argument("--temperature", type=float, default=0.2)
    analyseur.add_argument("--timeout", type=float, default=300.0)
    analyseur.add_argument("--out", type=Path, default=DEFAULT_OUT)
    analyseur.add_argument(
        "--fake", action="store_true",
        help="mesurer le FakeProvider : vérifie le banc sans GPU ni réseau",
    )
    return analyseur


def _construire_provider(args: argparse.Namespace):
    """Instancie le provider et la sonde mémoire adaptée."""
    if args.fake:
        return FakeProvider(), MemoryProbe.disabled()

    if not args.model:
        raise SystemExit("erreur : --model est requis (ou utiliser --fake)")

    from ..providers import OllamaProvider  # import tardif : httpx inutile en --fake

    provider = OllamaProvider(args.model, host=args.host, timeout_s=args.timeout)
    # Modèle local : la mémoire qui compte est celle du serveur Ollama.
    return provider, MemoryProbe.for_local_model()


def _afficher_synthese(records: Sequence[CallRecord]) -> None:
    """Affiche un résumé à l'écran. Le CSV reste la source de vérité."""
    reussis = [r for r in records if r.ok and r.latency_ms is not None]
    echoues = len(records) - len(reussis)

    print(f"\nappels mesurés : {len(records)}  (échecs : {echoues})")
    if not reussis:
        print("aucune mesure exploitable")
        return

    agrege = summarize([r.latency_ms for r in reussis])  # type: ignore[arg-type]
    print(f"latence  p50 {agrege['p50_ms']:9.1f} ms")
    print(f"         p95 {agrege['p95_ms']:9.1f} ms")
    print(f"         min {agrege['min_ms']:9.1f} ms   max {agrege['max_ms']:9.1f} ms")

    debits = [r.tokens_per_s for r in reussis if r.tokens_per_s]
    if debits:
        print(f"débit    {sum(debits) / len(debits):9.1f} tokens/s en moyenne")

    vram = [r.vram_mb for r in reussis if r.vram_mb is not None]
    rss = [r.rss_mb for r in reussis if r.rss_mb is not None]
    if vram:
        print(f"VRAM     {max(vram):9.0f} Mio au plus haut")
    if rss:
        print(f"RSS      {max(rss):9.0f} Mio au plus haut (serveur de modèles)")

    couts = [r.cost_usd for r in reussis if r.cost_usd is not None]
    if couts:
        print(f"coût     {sum(couts):9.4f} USD au total")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    provider, probe = _construire_provider(args)

    config = BenchConfig(
        warmup=args.warmup,
        iterations=args.iterations,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        quantization=args.quantization,
    )

    prompts = default_prompts()
    total = len(prompts) * config.iterations
    print(f"campagne {config.run_id} — {provider.name}")
    print(f"prompts v{PROMPT_SET_VERSION} : {len(prompts)} cas, "
          f"{config.warmup} chauffe + {config.iterations} mesures = {total} appels")

    fait = 0

    def progression(_record: CallRecord) -> None:
        nonlocal fait
        fait += 1
        print(f"\r  {fait}/{total}", end="", flush=True)

    try:
        records = run_benchmark(provider, config, prompts, probe, progression)
    finally:
        fermer = getattr(provider, "close", None)
        if callable(fermer):
            fermer()

    chemin = write_csv(records, args.out)
    _afficher_synthese(records)
    print(f"\nCSV : {chemin}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
