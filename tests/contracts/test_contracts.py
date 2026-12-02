import pytest
from pydantic import ValidationError

from contracts import (
    ChatRequest,
    ChatResponse,
    ErrorReport,
    ErrorType,
    FakeProvider,
    Message,
    Provider,
    SessionState,
    TestFailure,
    TestReport,
    Turn,
)


def test_fake_provider_matches_provider_contract():
    assert isinstance(FakeProvider(), Provider)


def test_fake_provider_is_deterministic():
    p = FakeProvider()
    msgs = [Message(role="user", content="my code fails")]
    assert p.complete(msgs).text == p.complete(msgs).text


def test_fake_provider_costs_nothing_and_asks_a_question():
    r = FakeProvider().complete([Message(role="user", content="help")])
    assert r.cost_usd == 0 and r.text.endswith("?")


def test_test_report_roundtrip_json():
    report = TestReport(
        passed=1, failed=1,
        failures=[TestFailure(test_name="test_avg", exception_type="AssertionError", line=3)],
    )
    assert TestReport.model_validate_json(report.model_dump_json()) == report


def test_all_passed_logic():
    assert TestReport(passed=2, failed=0).all_passed
    assert not TestReport(passed=2, failed=0, timed_out=True).all_passed
    assert not TestReport(passed=0, failed=0).all_passed


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        TestReport(passed=1, failed=0, extra_field=True)


def test_hint_level_bounds():
    with pytest.raises(ValidationError):
        SessionState(session_id="s", code="", tests="", hint_level=5)


def test_error_report_uses_enum():
    assert ErrorReport(error_type="logic").error_type is ErrorType.LOGIC


def test_chat_response_carries_contract_version():
    turn = Turn(reply="What is i?", hint_level=1, is_question=True)
    resp = ChatResponse(session_id="s1", turn=turn)
    assert resp.contract_version
    ChatRequest(message="hi", code="x = 1", tests="def test(): pass")
