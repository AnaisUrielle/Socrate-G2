"""Full, reproducible evaluation:  python -m eval.run --provider all

Runs every exercise of the dataset against every selected provider with each
simulated student profile, grades the dialogues, and writes
eval/reports/<commit>.json and .md.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from eval.pipeline.config import (ALL_PROFILES, DEFAULT_OUT_DIR, DEFAULT_PROFILES, DEFAULT_SEED,
                                  DEFAULT_THRESHOLDS, ConfigError, RunConfig)
from eval.pipeline.dataset import DatasetError
from eval.pipeline.providers import check_available, load_specs
from eval.pipeline.runner import run_evaluation
from eval.reporting.regression import check_regressions, check_thresholds, load_thresholds
from eval.reporting.schema import Report
from eval.reporting.writer import render_markdown, write_report


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m eval.run", description=__doc__.split("\n\n")[0])
    ap.add_argument("--provider", action="append", default=None, metavar="NAME[,NAME]",
                    help="'all' (default), 'fake', or names from gateway/config/models.yaml")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--profiles", default=",".join(DEFAULT_PROFILES),
                    help=f"comma list among {', '.join(ALL_PROFILES)}")
    ap.add_argument("--dataset", type=Path, help="JSON file (default: data/cases.json)")
    ap.add_argument("--limit", type=int, help="only the first N exercises")
    ap.add_argument("--judge", choices=("heuristic", "llm"), default="heuristic")
    ap.add_argument("--judge-provider", help="provider name for --judge llm")
    ap.add_argument("--simulator", choices=("builtin", "m2"), default="builtin")
    ap.add_argument("--engine", default="placeholder", help="'placeholder' or 'module:factory'")
    ap.add_argument("--models-config", type=Path)
    ap.add_argument("--max-turns", type=int)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--baseline", type=Path, help="earlier report JSON: adds a 'change' section")
    ap.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    ap.add_argument("--check", action="store_true",
                    help="apply thresholds/regressions; exit 1 on violations when mode is 'block'")
    ap.add_argument("--list-providers", action="store_true", help="show availability and exit")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.list_providers:
            for name, spec in load_specs(args.models_config).items():
                ok, why = check_available(spec)
                print(f"{'✅' if ok else '⛔'} {name:28s} {spec.kind:7s} {why}")
            return 0
        cfg = RunConfig(
            providers=tuple(args.provider or ["all"]), seed=args.seed,
            profiles=tuple(p.strip() for p in args.profiles.split(",") if p.strip()),
            dataset=args.dataset, limit=args.limit, judge=args.judge,
            judge_provider=args.judge_provider, simulator=args.simulator, engine=args.engine,
            models_config=args.models_config, max_turns=args.max_turns, out_dir=args.out)
        report = run_evaluation(cfg)
        baseline = (Report.model_validate_json(args.baseline.read_text(encoding="utf-8"))
                    if args.baseline else None)
        violations, mode = None, "warn"
        if args.check:
            th = load_thresholds(args.thresholds)
            mode = th.mode
            violations = check_thresholds(report, th)
            if baseline:
                violations += check_regressions(baseline, report, th)
        md = render_markdown(report, baseline, violations, mode)
        json_path, md_path = write_report(report, cfg.out_dir, md)
    except (ConfigError, DatasetError, RuntimeError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(md)
    print(f"\nReport written: {json_path}\n                {md_path}", file=sys.stderr)
    return 1 if (violations and mode == "block") else 0


if __name__ == "__main__":
    sys.exit(main())
