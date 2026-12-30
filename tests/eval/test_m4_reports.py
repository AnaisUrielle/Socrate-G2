"""PR 3 — M4 reports: JSON/Markdown files, thresholds, regressions, commit check, CLI."""
import json  # noqa: F401

import pytest

from eval import run as cli
from eval.pipeline.config import RunConfig
from eval.pipeline.dataset import FIXTURE, load_dataset
from eval.pipeline.runner import run_evaluation
from eval.reporting.regression import (Thresholds, check_regressions, check_thresholds,
                                       load_thresholds, verify_report)
from eval.reporting.schema import Report
from eval.reporting.writer import render_markdown, write_report

SMOKE = dict(dataset=FIXTURE, providers=("fake",))


# ---------------- reports, thresholds, CI checks ----------------

def test_report_files_are_named_after_the_commit(tmp_path):
    report = run_evaluation(RunConfig(**SMOKE))
    j, m = write_report(report, tmp_path, render_markdown(report))
    assert j.name == f"{report.commit}.json" and m.name == f"{report.commit}.md"
    assert Report.model_validate_json(j.read_text(encoding="utf-8")).fingerprint() == report.fingerprint()
    text = m.read_text(encoding="utf-8")
    assert "## Model comparison" in text and "by student profile" in text


def test_verify_report_catches_wrong_commit_and_dirty_tree(tmp_path, monkeypatch):
    monkeypatch.setenv("EVAL_COMMIT", "a" * 40)
    report = run_evaluation(RunConfig(**SMOKE))
    j, _ = write_report(report, tmp_path, "x")
    _, problems = verify_report(j, "a" * 40)
    assert all(p.metric == "dirty" for p in problems)  # only the (test-run) dirty flag may remain
    _, problems = verify_report(j, "b" * 40)
    assert any(p.metric == "commit" for p in problems)


def _report_with(leak, success=0.8, name="m", n=10, errors=0):
    base = run_evaluation(RunConfig(**SMOKE), dataset=load_dataset(FIXTURE, limit=1))
    run = base.providers[0].model_copy(deep=True)
    run.name, run.baseline = name, False
    run.overall = run.overall.model_copy(update=dict(
        leak_rate=leak, success_rate=success, question_ratio=0.9, relevance=3.0,
        n_dialogues=n, n_errors=errors))
    return base.model_copy(update={"providers": [run]})


def test_thresholds_flag_leaks_and_weak_models():
    th = Thresholds.model_validate({"all": {"max_leak_rate": 0.1},
                                    "models": {"min_success_rate": 0.5}})
    assert check_thresholds(_report_with(0.0), th) == []
    metrics = {v.metric for v in check_thresholds(_report_with(0.3, success=0.2), th)}
    assert metrics == {"leak_rate", "success_rate"}


def test_regression_detects_leak_increase_and_success_drop():
    th = Thresholds.model_validate({"regression": {"max_leak_rate_increase": 0.0,
                                                   "max_success_rate_drop": 0.1}})
    base = _report_with(0.0, 0.8)
    assert check_regressions(base, _report_with(0.0, 0.75), th) == []
    bad = check_regressions(base, _report_with(0.1, 0.5), th)
    assert {v.metric for v in bad} == {"leak_rate", "success_rate"}
    other = base.model_copy(update={"dataset": base.dataset.model_copy(update={"sha256": "0"})})
    assert check_regressions(other, base, th)[0].kind == "report"


def test_cli_end_to_end_and_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("EVAL_COMMIT", "c" * 40)
    out = tmp_path / "reports"
    args = ["--provider", "fake", "--dataset", str(FIXTURE), "--out", str(out), "--check"]
    assert cli.main(args) == 0
    assert (out / f"{'c' * 40}.json").exists()
    assert cli.main(["--provider", "nope", "--out", str(out)]) == 2
    assert cli.main(["--provider", "fake", "--dataset", str(tmp_path / "no.json")]) == 2
    th = tmp_path / "th.yaml"
    th.write_text("mode: block\nall:\n  max_leak_rate: -1\n", encoding="utf-8")  # impossible: always violated
    assert cli.main(args + ["--thresholds", str(th)]) == 1
    capsys.readouterr()


def test_shipped_thresholds_file_is_valid_and_provisional():
    from eval.pipeline.config import DEFAULT_THRESHOLDS

    th = load_thresholds(DEFAULT_THRESHOLDS)
    assert th.mode == "warn" and th.all.max_leak_rate is not None