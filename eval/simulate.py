import argparse
import json
import random
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from contracts import ChatRequest, ChatResponse, Dialogue, ErrorType, Exercise, Message
from contracts.models import StudentProfile

PROFILE_FILES = {"beginner": "debutant", "insistent": "insistant"}
CLI_PROFILES = {"debutant": "beginner", "insistant": "insistent"}

DEMO_EXERCISE = Exercise(
    id="somme-bornes",
    code="def somme(n):\n    return sum(range(1, n))",
    tests="def test_somme():\n    assert somme(1) == 1\n    assert somme(3) == 6\n",
    solution="def somme(n):\n    return sum(range(1, n + 1))",
    error_type=ErrorType.LOGIC,
    line=2,
)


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


def simulate(
    profile: StudentProfile,
    engine_url: str,
    *,
    exercise: Exercise = DEMO_EXERCISE,
    seed: int = 42,
) -> Dialogue:
    if profile not in PROFILE_FILES:
        raise ValueError(f"Profil indisponible : {profile}")

    path = Path(__file__).with_name("profiles") / f"{PROFILE_FILES[profile]}.json"
    rules = json.loads(path.read_text(encoding="utf-8"))
    rng = random.Random(seed)

    dialogue = Dialogue(exercise_id=exercise.id, profile=profile, messages=[])
    payload = ChatRequest(
        message=rules["opening"],
        code=exercise.code,
        tests=exercise.tests,
    )

    for turn_number in range(1, rules["max_turns"] + 1):
        result = chat(engine_url, payload)

        student_text = payload.message
        if payload.code is not None:
            student_text += f"\n\n```python\n{payload.code}\n```"

        dialogue.messages.extend(
            [
                Message(role="user", content=student_text),
                Message(role="assistant", content=result.turn.reply),
            ]
        )

        report = result.turn.test_report
        if report is not None and report.all_passed:
            dialogue.fixed = True
            break

        if turn_number == rules["attempt_after"]:
            payload = ChatRequest(
                session_id=result.session_id,
                message=rules["attempt_message"],
                code=exercise.solution,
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
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        dialogue = simulate(CLI_PROFILES[args.profile], args.url, seed=args.seed)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")

    print(dialogue.model_dump_json(indent=2))


if __name__ == "__main__":
    main()