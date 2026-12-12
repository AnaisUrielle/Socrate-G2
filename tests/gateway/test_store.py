"""Tests de la persistance et du journal de coût (tâche T2)."""
from __future__ import annotations

import pytest

from contracts import FakeProvider, Message, Provider, SessionState, TestFailure, TestReport
from contracts.models import ProviderResponse
from gateway.logging_provider import LoggingProvider, session_scope
from gateway.providers.errors import ProviderTimeout
from gateway.store import SessionStore


def _response(**overrides) -> ProviderResponse:
    data = dict(
        text="q?", model="m", profile="api", latency_ms=100.0,
        input_tokens=10, output_tokens=5, cost_usd=0.01,
    )
    data.update(overrides)
    return ProviderResponse(**data)


@pytest.fixture()
def store():
    s = SessionStore(":memory:")
    yield s
    s.close()


def _state(session_id: str = "s1") -> SessionState:
    return SessionState(session_id=session_id, code="def f(): pass", tests="def test_f(): pass")


# ---------- sessions ----------

def test_unknown_session_returns_none(store):
    assert store.get_session("nope") is None


def test_session_roundtrip_keeps_every_field(store):
    state = _state().model_copy(update={
        "history": [Message(role="user", content="hi"), Message(role="assistant", content="q?")],
        "hint_level": 2,
        "attempts": 3,
        "last_report": TestReport(
            passed=1, failed=1, failures=[TestFailure(test_name="test_f", line=2)]
        ),
    })
    store.save_session(state)
    assert store.get_session("s1") == state


def test_save_twice_updates_instead_of_duplicating(store):
    store.save_session(_state())
    store.save_session(_state().model_copy(update={"hint_level": 3}))
    assert store.get_session("s1").hint_level == 3


def test_sessions_survive_a_restart(tmp_path):
    path = str(tmp_path / "socrate.db")
    first = SessionStore(path)
    first.save_session(_state())
    first.close()
    second = SessionStore(path)
    assert second.get_session("s1") is not None
    second.close()


# ---------- journal et coût ----------

def test_cost_of_a_session_without_calls_is_zero(store):
    cost = store.session_cost("s1")
    assert (cost.calls, cost.failed_calls, cost.input_tokens, cost.cost_usd) == (0, 0, 0, 0.0)


def test_cost_adds_up_calls_tokens_and_money(store):
    store.log_response("s1", _response(latency_ms=100.0))
    store.log_response("s1", _response(latency_ms=300.0, input_tokens=20, output_tokens=10, cost_usd=0.02))
    cost = store.session_cost("s1")
    assert cost.calls == 2
    assert cost.input_tokens == 30 and cost.output_tokens == 15
    assert cost.cost_usd == pytest.approx(0.03)
    assert cost.avg_latency_ms == pytest.approx(200.0)


def test_failed_calls_are_counted_apart_and_cost_nothing(store):
    store.log_response("s1", _response())
    store.log_call("s1", model="m", profile="api", latency_ms=5.0, ok=False, error="boom")
    cost = store.session_cost("s1")
    assert cost.calls == 1 and cost.failed_calls == 1
    assert cost.cost_usd == pytest.approx(0.01)
    assert cost.avg_latency_ms == pytest.approx(100.0)  # l'échec n'entre pas dans la moyenne


def test_sessions_do_not_share_their_cost(store):
    store.log_response("a", _response(cost_usd=0.05))
    store.log_response("b", _response(cost_usd=0.01))
    assert store.session_cost("a").cost_usd == pytest.approx(0.05)
    assert store.session_cost("b").cost_usd == pytest.approx(0.01)


def test_list_calls_keeps_chronological_order_and_error_text(store):
    store.log_response("s1", _response(model="first"))
    store.log_call("s1", model="second", profile="slm", latency_ms=1.0, ok=False, error="down")
    calls = store.list_calls("s1")
    assert [c.model for c in calls] == ["first", "second"]
    assert calls[1].ok is False and calls[1].error == "down"


# ---------- LoggingProvider ----------

def test_logging_provider_still_satisfies_the_provider_contract(store):
    assert isinstance(LoggingProvider(FakeProvider(), store), Provider)


def test_logging_provider_records_the_call_for_the_current_session(store):
    logged = LoggingProvider(FakeProvider(name="fake-slm"), store)
    with session_scope("s1"):
        logged.complete([Message(role="user", content="help")])
    calls = store.list_calls("s1")
    assert len(calls) == 1 and calls[0].model == "fake-slm" and calls[0].ok


def test_logging_provider_records_a_failure_and_reraises(store):
    class Failing:
        name = "failing"
        profile = "api"

        def complete(self, messages, max_tokens=512, temperature=0.2):
            raise ProviderTimeout("too slow", provider="failing", model="x")

    logged = LoggingProvider(Failing(), store)
    with session_scope("s1"):
        with pytest.raises(ProviderTimeout):
            logged.complete([Message(role="user", content="help")])
    cost = store.session_cost("s1")
    assert cost.failed_calls == 1 and cost.calls == 0
    assert "ProviderTimeout" in store.list_calls("s1")[0].error
