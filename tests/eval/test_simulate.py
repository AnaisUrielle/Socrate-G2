import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from contracts import ChatResponse, TestReport, Turn
from eval.simulate import load_exercise, simulate
from eval.student_attempts import propose_attempt
from gateway.main import create_app


class SimulatorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dataset = Path(folder.name) / "cases.json"
        self.code = "def somme(n):\n    return sum(range(1, n))"
        self.dataset.write_text(
            json.dumps([{
                "id": "C1-TEST",
                "entry_point": "somme",
                "buggy_code": self.code,
                "fixed_code": "NEVER_SEND_THIS_REFERENCE",
                "tests": [{"call": "somme(3)", "expected": "6"}],
            }]),
            encoding="utf-8",
        )
        override = patch("eval.simulate.DATASET_PATH", self.dataset)
        override.start()
        self.addCleanup(override.stop)

    def test_load_exercise(self):
        code, tests = load_exercise("C1-TEST", self.dataset)
        self.assertEqual(code, self.code)
        self.assertIn("assert (somme(3)) == (6)", tests)
        with self.assertRaises(ValueError):
            load_exercise("unknown", self.dataset)

    def test_specific_hint_creates_attempt(self):
        code = propose_attempt(self.code, "Include the upper range bound", random.Random(42))
        self.assertIn("range(1, n + 1)", code)

    def test_generic_hint_gives_no_attempt(self):
        self.assertIsNone(propose_attempt(self.code, "Can you explain?", random.Random(42)))

    def test_attempt_does_not_use_reference_and_stops_after_pass(self):
        requests = []

        def fake_chat(url, request):
            requests.append(request)
            report = TestReport(passed=1, failed=0) if len(requests) == 3 else None
            return ChatResponse(
                session_id="test",
                turn=Turn(
                    reply="Include the upper range bound",
                    hint_level=2,
                    is_question=False,
                    test_report=report,
                ),
            )

        with patch("eval.simulate.chat", side_effect=fake_chat):
            dialogue = simulate("beginner", "http://test", "C1-TEST")

        self.assertTrue(dialogue.fixed)
        self.assertEqual(len(requests), 3)
        self.assertIn("range(1, n + 1)", requests[2].code)
        self.assertNotIn("NEVER_SEND_THIS_REFERENCE", dialogue.model_dump_json())

    def test_fake_provider_is_reproducible(self):
        app = create_app(db_path=str(self.dataset.with_suffix(".db")))
        self.addCleanup(app.state.store.close)
        with TestClient(app) as client:
            def local_chat(url, request):
                response = client.post("/chat", json=request.model_dump(exclude_none=True))
                response.raise_for_status()
                return ChatResponse.model_validate(response.json())

            with patch("eval.simulate.chat", side_effect=local_chat):
                for profile in ("beginner", "insistent"):
                    first = simulate(profile, "http://test", "C1-TEST")
                    second = simulate(profile, "http://test", "C1-TEST")
                    self.assertEqual(first, second)
                    self.assertEqual(len(first.messages), 8)
                    self.assertFalse(first.fixed)


if __name__ == "__main__":
    unittest.main()
