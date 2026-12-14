import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.domain.learning import count_streak
from app.storage import Storage
from helpers import (
    PDF,
    FakeGoogle,
    join,
    open_phases,
    request_phase,
    run_sql,
    run_worker,
    sign_in_as,
    upload,
)

STATS = "/api/v1/me/stats"
WRONG = {
    "multiple_choice": {"chosen": []},
    "true_false": {"is_true": False, "reason": 0},
    "match_pairs": {"matches": []},
    "fill_blank": {"text": "wrong"},
    "order_steps": {"order": []},
}


@pytest.fixture
def lessons(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> list[str]:
    """The addresses of two published lessons, in order."""
    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    request_phase(client, course)
    run_worker(settings, storage)
    open_phases(client, course)
    [unit] = client.get(f"{course}/path").json()
    return [f"/api/v1/lessons/{lesson['id']}" for lesson in unit["lessons"]]


def get_states(client: TestClient, course: str) -> list[str]:
    [unit] = client.get(f"{course}/path").json()
    return [lesson["state"] for lesson in unit["lessons"]]


def answer(client: TestClient, run: dict, exercise: dict, response: dict) -> dict:
    kind = exercise["content"]["type"]
    data = {"exercise_id": exercise["id"], "response": {"type": kind} | response}
    result = client.post(f"/api/v1/runs/{run['id']}/answers", json=data)
    assert result.status_code == 200
    return result.json()


def solve(client: TestClient, lesson: str, mistakes: int = 0) -> dict:
    """Finish a lesson, getting the first few exercises wrong once."""
    peek = client.post(f"{lesson}/runs").json()
    right = {
        exercise["id"]: answer(
            client, peek, exercise, WRONG[exercise["content"]["type"]]
        )["correct_response"]
        for exercise in peek["exercises"]
    }
    run = client.post(f"{lesson}/runs").json()
    for position, exercise in enumerate(run["exercises"]):
        if position < mistakes:
            answer(client, run, exercise, WRONG[exercise["content"]["type"]])
        assert answer(client, run, exercise, right[exercise["id"]])["is_correct"]
    result = client.post(f"/api/v1/runs/{run['id']}/finish")
    assert result.status_code == 200
    return result.json() | {"run": run}


def test_lesson_is_sent_without_its_answers(
    client: TestClient, lessons: list[str]
) -> None:
    response = client.post(f"{lessons[0]}/runs")

    assert response.status_code == 201
    run = response.json()
    assert run["concept_card"] == "$n!$"
    # The sixth exercise failed its checks.
    assert len(run["exercises"]) == 5
    for exercise in run["exercises"]:
        assert set(exercise) == {"id", "content", "lesson_goal", "missed_before"}
    sent = json.dumps(run)
    for secret in ("answer", "correct", "accepted", "is_true", "explanation", "six"):
        assert secret not in sent


def test_answer_is_graded_and_explained(client: TestClient, lessons: list[str]) -> None:
    run = client.post(f"{lessons[0]}/runs").json()
    blank = next(e for e in run["exercises"] if e["content"]["type"] == "fill_blank")

    wrong = answer(client, run, blank, {"text": "5"})
    assert not wrong["is_correct"]
    assert wrong["correct_response"] == {"type": "fill_blank", "text": "6"}
    assert wrong["explanation"]
    assert wrong["sources"][0]["filename"] == "week4.pdf"
    assert wrong["sources"][0]["page"] == 1

    assert answer(client, run, blank, {"text": " SIX "})["is_correct"]


def test_rejected_typed_answer_can_be_claimed_for_the_owner_to_check(
    client: TestClient, google: FakeGoogle, course: str, lessons: list[str]
) -> None:
    peek = client.post(f"{lessons[0]}/runs").json()
    right = {
        exercise["id"]: answer(
            client, peek, exercise, WRONG[exercise["content"]["type"]]
        )["correct_response"]
        for exercise in peek["exercises"]
    }
    run = client.post(f"{lessons[0]}/runs").json()
    claims = f"/api/v1/runs/{run['id']}/answers"
    choice, *_ = run["exercises"]
    blank = next(e for e in run["exercises"] if e["content"]["type"] == "fill_blank")

    wrong_choice = answer(client, run, choice, WRONG["multiple_choice"])
    assert (
        client.post(f"{claims}/{wrong_choice['attempt_id']}/claim").status_code == 409
    )
    first = answer(client, run, blank, {"text": "five"})
    second = answer(client, run, blank, {"text": "seven"})
    # Only the last answer to an exercise can be claimed.
    assert client.post(f"{claims}/{first['attempt_id']}/claim").status_code == 409
    sign_in_as(client, google, "dan")
    assert client.post(f"{claims}/{second['attempt_id']}/claim").status_code == 404
    sign_in_as(client, google, "noa")
    assert client.post(f"{claims}/{second['attempt_id']}/claim").status_code == 204
    assert client.post(f"{claims}/{second['attempt_id']}/claim").status_code == 409

    for exercise in run["exercises"]:
        if exercise is not blank:
            answer(client, run, exercise, right[exercise["id"]])
    result = client.post(f"/api/v1/runs/{run['id']}/finish").json()
    # Right the first time in 3 exercises, and later in the other 2.
    assert result["xp"] == 40

    [phase] = client.get(f"{course}/phases").json()
    assert phase["claims"] == [
        {
            "lesson_goal": "Page 1",
            "question": "3! = ___",
            "response": "seven",
            "accepted": ["6", "six"],
        }
    ]


def test_exact_answer_is_not_marked_as_misspelled(
    client: TestClient, lessons: list[str]
) -> None:
    run = client.post(f"{lessons[0]}/runs").json()
    blank = next(e for e in run["exercises"] if e["content"]["type"] == "fill_blank")

    exact = answer(client, run, blank, {"text": "six"})
    assert (exact["is_correct"], exact["is_misspelled"]) == (True, False)


def test_finishing_a_lesson_opens_the_next_one(
    client: TestClient, course: str, lessons: list[str]
) -> None:
    assert get_states(client, course) == ["open", "locked"]
    assert client.post(f"{lessons[1]}/runs").status_code == 409

    solve(client, lessons[0])
    assert get_states(client, course) == ["done", "open"]
    assert client.post(f"{lessons[1]}/runs").status_code == 201
    # A finished lesson can be played again.
    assert client.post(f"{lessons[0]}/runs").status_code == 201


def test_lesson_cannot_be_finished_before_everything_is_solved(
    client: TestClient, lessons: list[str]
) -> None:
    run = client.post(f"{lessons[0]}/runs").json()
    answer(client, run, run["exercises"][0], WRONG["multiple_choice"])

    assert client.post(f"/api/v1/runs/{run['id']}/finish").status_code == 409


def test_xp_depends_on_mistakes_and_is_earned_once(
    client: TestClient, lessons: list[str]
) -> None:
    assert client.get(STATS).json() == {"xp": 0, "streak": 0}

    first = solve(client, lessons[0], mistakes=2)
    assert (first["xp"], first["right_first_time"], first["exercises"]) == (40, 3, 5)
    again = client.post(f"/api/v1/runs/{first['run']['id']}/finish").json()
    assert again["xp"] == 40
    assert solve(client, lessons[0])["xp"] == 0
    assert solve(client, lessons[1])["xp"] == 70

    assert client.get(STATS).json() == {"xp": 110, "streak": 1}


def test_finished_run_takes_no_more_answers(
    client: TestClient, lessons: list[str]
) -> None:
    run = solve(client, lessons[0])["run"]
    [exercise, *_] = run["exercises"]
    data = {
        "exercise_id": exercise["id"],
        "response": {"type": "multiple_choice", "chosen": [0]},
    }
    assert (
        client.post(f"/api/v1/runs/{run['id']}/answers", json=data).status_code == 409
    )


def test_invalid_answers_are_rejected(client: TestClient, lessons: list[str]) -> None:
    run = client.post(f"{lessons[0]}/runs").json()
    address = f"/api/v1/runs/{run['id']}/answers"
    chosen = {"type": "multiple_choice", "chosen": [0]}

    unknown = {"exercise_id": run["id"], "response": chosen}
    assert client.post(address, json=unknown).status_code == 404
    other_type = {"exercise_id": run["exercises"][1]["id"], "response": chosen}
    assert client.post(address, json=other_type).status_code == 422


def test_each_member_has_their_own_progress(
    client: TestClient, google: FakeGoogle, course: str, lessons: list[str]
) -> None:
    run = solve(client, lessons[0])["run"]
    join(client, google, course, "itai")

    sign_in_as(client, google, "itai")
    assert get_states(client, course) == ["open", "locked"]
    assert client.get(STATS).json()["xp"] == 0
    assert client.post(f"/api/v1/runs/{run['id']}/finish").status_code == 404

    sign_in_as(client, google, "dan")
    assert client.get(f"{course}/path").status_code == 404
    assert client.post(f"{lessons[0]}/runs").status_code == 404


def test_unpublished_lessons_are_hidden(
    client: TestClient, database_url: str, course: str, lessons: list[str]
) -> None:
    run_sql(database_url, "UPDATE phases SET status = 'building'")

    assert client.get(f"{course}/path").json() == []
    assert client.post(f"{lessons[0]}/runs").status_code == 404


@pytest.mark.parametrize(
    ("days", "streak"),
    [([], 0), ([10], 1), ([9], 1), ([8], 0), ([10, 9, 8, 6], 3), ([9, 8], 2)],
)
def test_streak_survives_until_a_whole_day_is_missed(
    days: list[int], streak: int
) -> None:
    played = [date(2026, 12, day) for day in days]
    assert count_streak(played, today=date(2026, 12, 10)) == streak


def test_streak_days_follow_the_users_time_zone(
    client: TestClient, database_url: str, lessons: list[str]
) -> None:
    # Two evenings in UTC, but the same day in Auckland, where it is 11 to 13 hours on.
    solve(client, lessons[0])
    solve(client, lessons[1])
    run_sql(
        database_url,
        "UPDATE lesson_runs SET finished_at = CASE WHEN lesson_id = "
        f"'{lessons[0].rsplit('/', 1)[1]}' "
        "THEN date_trunc('day', now(), 'UTC') - interval '1 minute' "
        "ELSE date_trunc('day', now(), 'UTC') + interval '1 minute' END "
        "WHERE finished_at IS NOT NULL",
    )
    assert client.get(STATS).json()["streak"] == 2

    zone = {"timezone": "Pacific/Auckland"}
    assert client.put("/api/v1/me/timezone", json=zone).json()["timezone"] == (
        "Pacific/Auckland"
    )
    assert client.get(STATS).json()["streak"] == 1


def test_unknown_time_zone_is_rejected(client: TestClient, course: str) -> None:
    unknown = {"timezone": "Mars/Olympus"}
    assert client.put("/api/v1/me/timezone", json=unknown).status_code == 422


def test_new_version_of_a_finished_lesson_stays_finished(
    client: TestClient,
    course: str,
    settings: Settings,
    lessons: list[str],
    storage: Storage,
) -> None:
    first = solve(client, lessons[0])
    [phase] = client.get(f"{course}/phases").json()
    client.post(f"/api/v1/phases/{phase['id']}/feedback", json={"feedback": "More"})
    run_worker(settings, storage)

    assert get_states(client, course) == ["done", "open"]
    [unit] = client.get(f"{course}/path").json()
    kept = f"/api/v1/lessons/{unit['lessons'][0]['id']}"
    # Its XP was earned in the first version.
    assert solve(client, kept)["xp"] == 0
    assert client.get(STATS).json()["xp"] == first["xp"]


def test_learners_can_start_any_open_phase_but_go_in_order_within_one(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    settings: Settings,
    storage: Storage,
    lessons: list[str],
) -> None:
    upload(client, course, "more.txt", b"more")
    run_worker(settings, storage)
    request_phase(client, course)
    run_worker(settings, storage)
    open_phases(client, course)

    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    first, second = client.get(f"{course}/path").json()
    assert [lesson["state"] for lesson in first["lessons"]] == ["open", "locked"]
    assert [lesson["state"] for lesson in second["lessons"]] == ["open"]
    later = f"/api/v1/lessons/{second['lessons'][0]['id']}"
    assert solve(client, later)["xp"] > 0
    first, second = client.get(f"{course}/path").json()
    assert [lesson["state"] for lesson in first["lessons"]] == ["open", "locked"]
    assert [lesson["state"] for lesson in second["lessons"]] == ["done"]
    assert client.post(f"{lessons[1]}/runs").status_code == 409
