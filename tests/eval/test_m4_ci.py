"""PR 4 — CI workflow, ownership and docs are consistent with the code."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_workflow_is_valid_and_runs_the_m4_commands():
    wf = yaml.safe_load((ROOT / ".github/workflows/eval.yml").read_text(encoding="utf-8"))
    steps = " ".join(s.get("run", "") for s in wf["jobs"]["eval-smoke"]["steps"])
    assert "pytest tests/eval" in steps
    assert "eval.run --provider fake" in steps
    assert "eval.reporting.check" in steps


def test_codeowners_covers_m4_paths():
    text = (ROOT / ".github/CODEOWNERS").read_text(encoding="utf-8")
    for path in ("/eval/run.py", "/eval/thresholds.yaml", "/.github/workflows/eval.yml"):
        assert path in text


def test_docs_mention_every_cli_entry_point():
    doc = (ROOT / "docs/eval-pipeline.md").read_text(encoding="utf-8")
    for needle in ("eval.run", "eval.reporting.check", "--provider all"):
        assert needle in doc
