"""Orchestration: dataset x profiles x providers -> Report."""
from __future__ import annotations

import gc
import importlib
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from contracts import CONTRACT_VERSION, Exercise, Provider
from eval.reporting.schema import (DatasetInfo, DialogueResult, ProviderRun, Report,
                                   SkippedProvider)

from .config import ConfigError, RunConfig
from .dataset import LoadedDataset, load_dataset
from .endpoint import InProcessEndpoint, ServedEndpoint
from .gitinfo import current_commit
from .judging import Judge, build_judge
from .metrics import aggregate
from .providers import MeteredProvider, ProviderSpec, load_specs, resolve
from .simulation import Simulator, build_simulator


def _log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _engine_factory(spec: str) -> Optional[Callable]:
    if spec == "placeholder":
        return None
    module, _, attr = spec.partition(":")
    try:
        return getattr(importlib.import_module(module), attr)
    except (ImportError, AttributeError, ValueError) as exc:
        raise ConfigError(f"cannot load engine factory {spec!r}: {exc}") from exc


def _evaluate_provider(spec: ProviderSpec, provider: Provider, cfg: RunConfig,
                       dataset: LoadedDataset, simulator: Simulator, judge: Judge,
                       engine_factory) -> ProviderRun:
    from gateway.main import create_app

    metered = MeteredProvider(provider)
    results: list[DialogueResult] = []
    total = len(dataset.exercises) * len(cfg.profiles)
    # ignore_cleanup_errors: on Windows SQLite may still hold eval.db when the folder is removed
    with tempfile.TemporaryDirectory(prefix="socrate_eval_", ignore_cleanup_errors=True) as tmp:
        app = create_app(engine_factory=engine_factory, provider=metered,
                         db_path=str(Path(tmp) / "eval.db"))
        endpoint = ServedEndpoint(app) if simulator.needs_server else InProcessEndpoint(app)
        try:
            for ex in dataset.exercises:
                for profile in cfg.profiles:
                    start = len(metered.calls)
                    sim = simulator.run(ex, profile, endpoint, cfg.seed)
                    calls = metered.calls[start:]
                    res = DialogueResult(
                        exercise_id=ex.id, profile=profile,
                        turns=sum(m.role == "assistant" for m in sim.dialogue.messages),
                        fixed=sim.dialogue.fixed, error=sim.error, calls=len(calls),
                        latency_ms=[round(c.latency_ms, 1) for c in calls],
                        input_tokens=sum(c.input_tokens for c in calls),
                        output_tokens=sum(c.output_tokens for c in calls),
                        cost_usd=round(sum(c.cost_usd for c in calls), 6))
                    if sim.error is None:
                        try:
                            res.scores = judge.grade(sim.dialogue, ex)
                        except Exception as exc:  # noqa: BLE001 - judge failures are reported
                            res.judge_error = f"{type(exc).__name__}: {exc}"[:300]
                    results.append(res)
                    if len(results) % 10 == 0 or len(results) == total:
                        _log(f"[{spec.name}] {len(results)}/{total} dialogues")
        finally:
            endpoint.close()
            del endpoint, app
            gc.collect()  # release the SQLite connection before the folder is deleted
    by_profile = {p: aggregate([r for r in results if r.profile == p]) for p in cfg.profiles}
    return ProviderRun(name=spec.name, model=metered.model or provider.name,
                       profile=provider.profile, baseline=spec.baseline,
                       overall=aggregate(results), by_profile=by_profile, dialogues=results)


def run_evaluation(cfg: RunConfig, *, providers: list[tuple[ProviderSpec, Provider]] | None = None,
                   skipped: list[tuple[str, str]] | None = None, simulator: Simulator | None = None,
                   judge: Judge | None = None, dataset: LoadedDataset | None = None) -> Report:
    """Run the full evaluation. Keyword arguments let tests inject doubles."""
    cfg.validate()
    dataset = dataset or load_dataset(cfg.dataset, cfg.limit)
    specs = load_specs(cfg.models_config)
    if providers is None:
        providers, skipped = resolve(cfg.providers, specs)
    if not providers:
        raise ConfigError("no provider available to evaluate")
    if judge is None:
        judge_provider = None
        if cfg.judge == "llm":
            if cfg.judge_provider not in specs:
                raise ConfigError(f"unknown judge provider {cfg.judge_provider!r}")
            judge_provider = resolve([cfg.judge_provider], specs)[0][0][1]
        judge = build_judge(cfg.judge, judge_provider)
    simulator = simulator or build_simulator(cfg.simulator, cfg.max_turns)
    factory = _engine_factory(cfg.engine)

    runs = [_evaluate_provider(s, p, cfg, dataset, simulator, judge, factory) for s, p in providers]
    commit, dirty = current_commit()
    return Report(
        commit=commit, dirty=dirty, seed=cfg.seed,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        contract_version=CONTRACT_VERSION, profiles=list(cfg.profiles),
        dataset=DatasetInfo(source=dataset.source, sha256=dataset.sha256,
                            n_exercises=len(dataset.exercises), by_category=dataset.by_category(),
                            fallback=dataset.fallback),
        simulator=simulator.name, judge=judge.name, rubric_version=judge.rubric_version,
        providers=runs, skipped=[SkippedProvider(name=n, reason=r) for n, r in (skipped or [])])