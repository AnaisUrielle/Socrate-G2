"""CI gate: `python -m eval.reporting.check eval/reports/<sha>.json --commit <sha>`.

Verifies that the report belongs to the commit, respects eval/thresholds.yaml
and (optionally) does not regress against a baseline report.
Exit code: 0 ok (or mode: warn), 1 violations in `block` mode, 2 unreadable input.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from eval.pipeline.config import DEFAULT_THRESHOLDS
from eval.pipeline.gitinfo import current_commit

from .regression import check_regressions, check_thresholds, load_thresholds, verify_report
from .schema import Report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m eval.reporting.check")
    ap.add_argument("report", type=Path)
    ap.add_argument("--commit", help="expected commit (default: current HEAD)")
    ap.add_argument("--baseline", type=Path, help="report of the target branch, for regressions")
    ap.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    ap.add_argument("--allow-dirty", action="store_true")
    args = ap.parse_args(argv)
    try:
        expected = args.commit or current_commit()[0]
        report, problems = verify_report(args.report, expected)
        th = load_thresholds(args.thresholds)
        if args.allow_dirty:
            problems = [p for p in problems if p.metric != "dirty"]
        problems += check_thresholds(report, th)
        if args.baseline:
            problems += check_regressions(
                Report.model_validate_json(args.baseline.read_text(encoding="utf-8")), report, th)
    except (OSError, ValueError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for p in problems:
        print(f"❌ {p}")
    if not problems:
        print("✅ report matches the commit, thresholds respected, no regression")
        return 0
    structural = any(p.kind == "report" for p in problems)
    return 1 if (th.mode == "block" or structural) else 0


if __name__ == "__main__":
    sys.exit(main())
