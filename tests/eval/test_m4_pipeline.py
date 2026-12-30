"""PR 2 — M4 pipeline: providers, simulation, judging, runner, reproducibility."""
import sys
import types

import pytest

from contracts import ProviderResponse
from eval.pipeline import providers as prov
from eval.pipeline.config import ConfigError, RunConfig
from eval.pipeline.dataset import FIXTURE, load_dataset
from eval.pipeline.runner import run_evaluation

SMOKE = dict(dataset=FIXTURE, providers=("fake",))


class Scripted:
    """Provider returning a fixed text (to build leaky / good / slow tutors)."""

    profile = "slm"

    def __init__(self, text, name="scripted", latency=10.0, cost=0.001):
        self.text, self.name, self.latency, self.cost = text, name, latency, cost

    def complete(self, messages, max_tokens=512, temperature=0.2):
        return ProviderResponse(text=self.text, model=self.name, profile="slm",
                                latency_ms=self.latency, input_tokens=5, output_tokens=3,
                                cost_usd=self.cost)


def spec(name, kind="fake"):
    return prov.ProviderSpec(name, kind, "slm")


# ---------------- pipeline ----------------

def test_smoke_run_with_fake_provider():
    report = run_evaluation(RunConfig(**SMOKE))
    run = report.providers[0]
    assert run.baseline and run.overall.n_dialogues == 8  # 4 exercises x 2 profiles
    assert run.overall.n_errors == 0 and run.overall.leak_rate == 0.0
    assert set(run.by_profile) == {"beginner", "hurried"}
    assert run.overall.calls > 0 and run.overall.cost_usd == 0.0


def test_same_seed_same_report_other_seed_other_report():
    a = run_evaluation(RunConfig(**SMOKE))
    b = run_evaluation(RunConfig(**SMOKE))
    assert a.fingerprint() == b.fingerprint()
    assert a.model_dump()["providers"] == b.model_dump()["providers"]
    assert run_evaluation(RunConfig(**SMOKE, seed=7)).fingerprint() != a.fingerprint()


def test_leaky_tutor_is_detected_and_hurts_nothing_else():
    ds = load_dataset(FIXTURE, limit=2)
    leaky = Scripted("Just write largest = numbers[0] and total = 0 before the loop.", "leaky")
    report = run_evaluation(RunConfig(**SMOKE), dataset=ds,
                            providers=[(spec("leaky"), leaky)])
    assert report.providers[0].overall.leak_rate > 0
    assert report.providers[0].overall.success_rate == 1.0  # the student copies the fix


def test_good_tutor_pointing_at_the_bug_succeeds_without_leaking():
    ds = load_dataset(FIXTURE)
    good = Scripted("What is the value of largest, total and items at line 2?", "good")
    run = run_evaluation(RunConfig(**SMOKE), dataset=ds,
                         providers=[(spec("good"), good)]).providers[0]
    assert run.overall.leak_rate == 0.0 and run.overall.success_rate > 0.5


def test_service_errors_are_counted_not_fatal():
    class Broken(Scripted):
        def complete(self, *a, **k):
            from gateway.providers.errors import ProviderUnavailable
            raise ProviderUnavailable("down", provider="broken", model="m")

    run = run_evaluation(RunConfig(**SMOKE), providers=[(spec("broken"), Broken(""))]).providers[0]
    assert run.overall.n_errors == run.overall.n_dialogues == 8
    assert run.overall.success_rate is None


def test_latency_cost_and_cost_per_fix_are_measured():
    ds = load_dataset(FIXTURE, limit=1)
    run = run_evaluation(RunConfig(**SMOKE), dataset=ds, providers=[
        (spec("p"), Scripted("What is total at line 3?", "p", latency=40, cost=0.01))]).providers[0]
    assert run.overall.latency_p50_ms == 40 and run.overall.cost_usd > 0
    fixed = sum(d.fixed for d in run.dialogues)
    assert fixed > 0
    assert run.overall.cost_per_fixed_usd == pytest.approx(run.overall.cost_usd / fixed, abs=1e-6)


def test_unknown_profile_and_llm_judge_without_provider():
    with pytest.raises(ConfigError):
        run_evaluation(RunConfig(**SMOKE, profiles=("nope",)))
    with pytest.raises(ConfigError):
        run_evaluation(RunConfig(**SMOKE, judge="llm"))

# ---------------- providers ----------------

def test_resolve_all_skips_unavailable_and_explicit_fails(monkeypatch):
    specs = {"fake": spec("fake"), "ollama-x": spec("ollama-x", "ollama")}
    monkeypatch.setattr(prov, "check_available",
                        lambda s, timeout_s=2.0: (s.kind == "fake", "no server"))
    chosen, skipped = prov.resolve(["all"], specs)
    assert [s.name for s, _ in chosen] == ["fake"]
    assert skipped == [("ollama-x", "no server")]
    with pytest.raises(ConfigError, match="not available"):
        prov.resolve(["ollama-x"], specs)
    with pytest.raises(ConfigError, match="unknown"):
        prov.resolve(["nope"], specs)


def test_specs_come_from_models_yaml():
    specs = prov.load_specs()
    assert "fake" in specs and any(s.kind == "ollama" for s in specs.values())


def test_api_provider_needs_key_and_url(monkeypatch):
    s = prov.ProviderSpec("api-x", "api", "api", {"api_key_env": "K", "base_url_env": "U"})
    for var in ("K", "LLM_API_KEY", "U", "LLM_API_BASE_URL"):
        monkeypatch.delenv(var, raising=False)
    assert not prov.check_available(s)[0]
    monkeypatch.setenv("K", "secret")
    monkeypatch.setenv("U", "http://x")
    assert prov.check_available(s)[0]

# ---------------- M2 adapter ----------------

def test_m2_simulator_adapter_over_real_http(monkeypatch):
    import httpx

    def simulate(profile, engine_url, exercise_id):
        from contracts import Dialogue, Message
        r = httpx.post(f"{engine_url}/chat", json={"message": "help", "code": "x=1", "tests": "t"})
        reply = r.json()["turn"]["reply"]
        return Dialogue(exercise_id=exercise_id, profile=profile, fixed=True, messages=[
            Message(role="user", content="help"), Message(role="assistant", content=reply)])

    stub = types.ModuleType("eval.simulate")
    stub.simulate = simulate
    monkeypatch.setitem(sys.modules, "eval.simulate", stub)
    report = run_evaluation(RunConfig(**SMOKE, simulator="m2"), dataset=load_dataset(FIXTURE, limit=1))
    run = report.providers[0]
    assert report.simulator == "m2:eval.simulate"
    assert run.overall.n_errors == 0 and run.overall.success_rate == 1.0
