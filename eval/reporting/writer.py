"""Writes eval/reports/<commit>.json and <commit>.md (PR-ready comparative report)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .regression import Violation
from .schema import Metrics, Report


def _pct(x: Optional[float]) -> str:
    return "–" if x is None else f"{x * 100:.1f}%"


def _num(x: Optional[float], nd: int = 2) -> str:
    return "–" if x is None else f"{x:.{nd}f}"


def _usd(x: Optional[float]) -> str:
    return "–" if x is None else f"${x:.4f}"


def _row(label: str, m: Metrics, extra: str = "") -> str:
    return (f"| {label}{extra} | {m.n_dialogues - m.n_errors}/{m.n_dialogues} | {_pct(m.success_rate)} "
            f"| {_pct(m.leak_rate)} | {_pct(m.question_ratio)} | {_num(m.relevance)} "
            f"| {_num(m.latency_p50_ms, 0)} | {_num(m.latency_p95_ms, 0)} "
            f"| {_usd(m.cost_usd)} | {_usd(m.cost_per_fixed_usd)} |")


_HEAD = ("| {} | OK/total | Success | Leak | Questions | Relevance | p50 ms | p95 ms | Cost | Cost/fix |\n"
         "|---|---|---|---|---|---|---|---|---|---|")


def render_markdown(report: Report, baseline: Optional[Report] = None,
                    violations: Optional[list[Violation]] = None,
                    mode: str = "warn") -> str:
    d = report.dataset
    lines = [
        "# SOCRATE evaluation report", "",
        f"- **Commit**: `{report.commit}`{' (uncommitted changes)' if report.dirty else ''}",
        f"- **Seed**: {report.seed} · **Date**: {report.generated_at} · **Contract**: {report.contract_version}",
        f"- **Dataset**: {d.n_exercises} exercises from `{d.source}` (sha256 `{d.sha256[:12]}`)"
        f"{' — **fallback smoke fixture, not the real dataset**' if d.fallback else ''}",
        f"- **Categories**: {', '.join(f'{k} {v}' for k, v in d.by_category.items())}",
        f"- **Student profiles**: {', '.join(report.profiles)} · **Simulator**: {report.simulator}",
        f"- **Judge**: {report.judge} (rubric: {report.rubric_version})",
        f"- **Fingerprint**: `{report.fingerprint()[:16]}` (identical for the same seed and commit)",
        "", "## Model comparison", "", _HEAD.format("Provider"),
    ]
    for run in report.providers:
        lines.append(_row(run.name, run.overall, " *(baseline)*" if run.baseline else f" ({run.profile})"))
    real = [r for r in report.providers if not r.baseline and r.overall.success_rate is not None]
    lines.append("")
    if len(real) >= 2:
        best = lambda key, rev: sorted(real, key=lambda r: getattr(r.overall, key) or 0, reverse=rev)[0]
        lines += [f"- Highest success rate: **{best('success_rate', True).name}**",
                  f"- Lowest leak rate: **{best('leak_rate', False).name}**",
                  f"- Lowest p95 latency: **{sorted(real, key=lambda r: r.overall.latency_p95_ms or 0)[0].name}**"]
    elif len(real) == 1:
        lines.append("- Only one real model was available: no comparison possible yet.")
    else:
        lines.append("- No real model was available: this report only covers the FakeProvider baseline.")
    for run in report.providers:
        lines += ["", f"## {run.name} — by student profile", "", _HEAD.format("Profile")]
        lines += [_row(p, m) for p, m in run.by_profile.items()]
    if report.skipped:
        lines += ["", "## Skipped providers", "", "| Provider | Reason |", "|---|---|"]
        lines += [f"| {s.name} | {s.reason} |" for s in report.skipped]
    if baseline is not None:
        lines += ["", f"## Change since baseline `{baseline.commit[:12]}`", "",
                  "| Provider | Success | Leak | Questions |", "|---|---|---|---|"]
        for run in report.providers:
            base = baseline.provider(run.name)
            if base is None:
                continue

            def dl(metric: str) -> str:
                x, y = getattr(base.overall, metric), getattr(run.overall, metric)
                return "–" if x is None or y is None else f"{(y - x) * 100:+.1f} pts"

            lines.append(f"| {run.name} | {dl('success_rate')} | {dl('leak_rate')} | {dl('question_ratio')} |")
    if violations is not None:
        lines += ["", f"## Quality gates (mode: {mode})", ""]
        lines += [f"- ❌ {v}" for v in violations] or ["- ✅ all thresholds respected, no regression"]
    lines += ["", "## How to read this report", "",
              "- *Success*: the simulated student fixed the bug. *Leak*: the tutor wrote the fix. "
              "*Questions*: share of tutor messages that are guiding questions.",
              "- With the heuristic judge, *Leak* and *Relevance* are proxies (verbatim line match, "
              "mention of the buggy line); the calibrated M3 judge replaces them in v0.3.",
              "- Real-model answers are not bit-for-bit reproducible even with a fixed seed: the seed fixes "
              "the simulated students and the order of the run, not the model's sampling.", ""]
    return "\n".join(lines)


def write_report(report: Report, out_dir: Path, md: str,
                 save_dialogues: bool = False, dialogues=None) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / f"{report.commit}.json", out_dir / f"{report.commit}.md"
    json_path.write_text(json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")
    md_path.write_text(md, encoding="utf-8")
    return json_path, md_path
