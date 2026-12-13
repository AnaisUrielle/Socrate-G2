import argparse
import json
import random
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from contracts import ChatRequest, ChatResponse, Dialogue, Message
from contracts.models import StudentProfile

from .student_attempts import propose_attempt


DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "cases.json"
PROFILE_FILES = {"beginner": "debutant", "insistent": "insistant"}
CLI_PROFILES = {"debutant": "beginner", "insistant": "insistent"}


def load_exercise(exercise_id: str, dataset_path: Path):
    """Charge le code bugué et les tests de l'exercice demandé."""
    try:
        cases = json.loads(dataset_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"Dataset C1 indisponible ou invalide : {dataset_path}"
        ) from error

    for case in cases:
        if case["id"] == exercise_id:
            lines = [f"def test_{case['entry_point']}():"]
            lines += [
                f"    assert ({test['call']}) == ({test['expected']})"
                for test in case["tests"]
            ]
            return case["buggy_code"], "\n".join(lines) + "\n"

    raise ValueError(f"Exercice inconnu : {exercise_id}")


def chat(engine_url: str, payload: ChatRequest) -> ChatResponse:
    request = Request(
        engine_url.rstrip("/") + "/chat",
        data=payload.model_dump_json(exclude_none=True).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            result = ChatResponse.model_validate_json(response.read())
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise ValueError(f"/chat a répondu HTTP {error.code} : {detail}") from error
    except (URLError, TimeoutError) as error:
        raise ValueError(f"Impossible de contacter /chat sur {engine_url}.") from error

    if payload.session_id is not None and result.session_id != payload.session_id:
        raise ValueError("Le service a changé de session pendant le dialogue.")
    return result


def simulate(profile: StudentProfile, engine_url: str, exercise_id: str) -> Dialogue:
    """Signature imposée par le contrat Evaluator de SOCRATE."""
    return _simulate(profile, engine_url, exercise_id, DATASET_PATH, seed=42)


def _simulate(profile, engine_url, exercise_id, dataset_path, seed):
    if profile not in PROFILE_FILES:
        raise ValueError(f"Profil indisponible : {profile}")

    path = Path(__file__).with_name("profiles") / f"{PROFILE_FILES[profile]}.json"
    rules = json.loads(path.read_text(encoding="utf-8"))
    rng = random.Random(seed)

    current_code, tests = load_exercise(exercise_id, dataset_path)
    tried_codes = {current_code.strip()}
    hints = []

    dialogue = Dialogue(exercise_id=exercise_id, profile=profile, messages=[])
    payload = ChatRequest(message=rules["opening"], code=current_code, tests=tests)

    for turn_number in range(1, rules["max_turns"] + 1):
        result = chat(engine_url, payload)
        student_text = payload.message
        if payload.code is not None:
            student_text += f"\n\n```python\n{payload.code}\n```"

        dialogue.messages.extend([
            Message(role="user", content=student_text),
            Message(role="assistant", content=result.turn.reply),
        ])

        report = result.turn.test_report
        if report is not None and report.all_passed:
            dialogue.fixed = True
            break
        if turn_number == rules["max_turns"]:
            break

        hints.append(result.turn.reply)
        attempt = None
        if rules["attempt_after"] is not None and turn_number >= rules["attempt_after"]:
            attempt = propose_attempt(current_code, "\n".join(hints), rng)

        if attempt is not None and attempt.strip() not in tried_codes:
            current_code = attempt
            tried_codes.add(attempt.strip())
            hints.clear()
            payload = ChatRequest(
                session_id=result.session_id,
                message=rules["attempt_message"],
                code=current_code,
            )
        else:
            payload = ChatRequest(
                session_id=result.session_id,
                message=rng.choice(rules["replies"]),
            )

    return dialogue


def main() -> None:
    parser = argparse.ArgumentParser(description="Simuler un étudiant SOCRATE.")
    parser.add_argument("profile", choices=CLI_PROFILES)
    parser.add_argument("--exercise-id", required=True)
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        dialogue = _simulate(
            CLI_PROFILES[args.profile], args.url, args.exercise_id, args.dataset, args.seed
        )
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    print(dialogue.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
