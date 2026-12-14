from fastapi.testclient import TestClient

from app.config import Settings
from app.domain.mastery import find_next_box
from helpers import FakeGoogle, join, run_sql, sign_in_as
from test_learning import WRONG, answer, lessons, solve  # noqa: F401

STATS = "/api/v1/me/stats"


def learn_answers(client: TestClient, lessons: list[str]) -> dict[str, dict]:  # noqa: F811
    """The right response to every exercise, by replaying the finished lessons."""
    right = {}
    for lesson in lessons:
        run = client.post(f"{lesson}/runs").json()
        for exercise in run["exercises"]:
            wrong = WRONG[exercise["content"]["type"]]
            right[exercise["id"]] = answer(client, run, exercise, wrong)[
                "correct_response"
            ]
    return right


def make_due(settings: Settings) -> None:
    run_sql(
        settings.database_url, "update mastery set due_at = now() - interval '1 hour'"
    )


def play_review(
    client: TestClient, course: str, right: dict[str, dict], mistakes: int = 0
) -> dict:
    """Finish a review, getting the first few exercises wrong once."""
    run = client.post(f"{course}/review/runs").json()
    for position, exercise in enumerate(run["exercises"]):
        if position < mistakes:
            answer(client, run, exercise, WRONG[exercise["content"]["type"]])
        assert answer(client, run, exercise, right[exercise["id"]])["is_correct"]
    result = client.post(f"/api/v1/runs/{run['id']}/finish")
    assert result.status_code == 200
    return result.json() | {"run": run}


def get_boxes(client: TestClient, course: str) -> list[tuple[int, bool]]:
    overview = client.get(f"{course}/review").json()
    return [(idea["box"], idea["is_due"]) for idea in overview["ideas"]]


def test_boxes_go_up_when_right_and_back_to_one_after_a_mistake() -> None:
    assert find_next_box(None, all_right=True) == 2
    assert find_next_box(None, all_right=False) == 1
    assert find_next_box(2, all_right=True) == 3
    assert find_next_box(5, all_right=True) == 5
    assert find_next_box(4, all_right=False) == 1


def test_finished_lessons_are_due_for_review_at_once(
    client: TestClient,
    course: str,
    lessons: list[str],  # noqa: F811
) -> None:
    overview = client.get(f"{course}/review").json()
    assert (overview["exercises"], overview["ideas"]) == (0, [])
    assert client.post(f"{course}/review/runs").status_code == 409

    solve(client, lessons[0])
    assert get_boxes(client, course) == [(2, True)]
    solve(client, lessons[1], mistakes=1)
    assert get_boxes(client, course) == [(2, True), (1, True)]
    assert client.get(f"{course}/review").json()["due_ideas"] == 2


def test_practice_when_nothing_is_due_earns_no_xp_and_only_mistakes_count(
    client: TestClient,
    course: str,
    lessons: list[str],  # noqa: F811
) -> None:
    solve(client, lessons[0])
    solve(client, lessons[1])
    right = learn_answers(client, lessons)
    play_review(client, course, right)
    assert get_boxes(client, course) == [(3, False), (3, False)]
    overview = client.get(f"{course}/review").json()
    assert (overview["exercises"], overview["due_ideas"]) == (0, 0)

    result = play_review(client, course, right)
    assert (result["xp"], result["is_practice"]) == (0, True)
    assert get_boxes(client, course) == [(3, False), (3, False)]

    result = play_review(client, course, right, mistakes=1)
    assert result["xp"] == 0
    assert sorted(box for box, _ in get_boxes(client, course)) == [1, 3]


def test_a_review_moves_lessons_between_boxes_and_earns_xp(
    client: TestClient,
    course: str,
    settings: Settings,
    lessons: list[str],  # noqa: F811
) -> None:
    solve(client, lessons[0])
    solve(client, lessons[1], mistakes=1)
    xp_before = client.get(STATS).json()["xp"]
    right = learn_answers(client, lessons)

    overview = client.get(f"{course}/review").json()
    assert overview["due_ideas"] == 2
    result = play_review(client, course, right)
    exercises = result["run"]["exercises"]
    assert overview["exercises"] == len(exercises) <= 8
    assert result["run"]["is_review"]
    assert not result["is_practice"]
    assert {exercise["lesson_goal"] for exercise in exercises} == {
        "Page 1",
        "Page 2",
    }
    assert result["xp"] == 5 * len(exercises) + 10
    assert [(move["box_before"], move["box_after"]) for move in result["moves"]] == [
        (2, 3),
        (1, 2),
    ]
    assert client.get(STATS).json()["xp"] == xp_before + result["xp"]
    # A review doesn't count as finishing a lesson again.
    [unit] = client.get(f"{course}/path").json()
    assert [lesson["state"] for lesson in unit["lessons"]] == ["done", "done"]

    make_due(settings)
    result = play_review(client, course, right, mistakes=1)
    assert result["xp"] == 5 * (len(result["run"]["exercises"]) - 1) + 10
    assert sorted(move["box_after"] for move in result["moves"]) == [1, 3]


def test_review_exercises_have_no_answers_and_say_which_were_missed(
    client: TestClient,
    course: str,
    settings: Settings,
    lessons: list[str],  # noqa: F811
) -> None:
    solve(client, lessons[0], mistakes=1)
    make_due(settings)
    run = client.post(f"{course}/review/runs").json()
    first = run["exercises"][0]
    assert first["missed_before"]
    assert "answer" not in first["content"]
    assert "explanation" not in first["content"]


def test_others_cannot_see_or_play_your_review(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    settings: Settings,
    lessons: list[str],  # noqa: F811
) -> None:
    solve(client, lessons[0])
    make_due(settings)
    run = client.post(f"{course}/review/runs").json()
    exercise = run["exercises"][0]
    # An exercise of a lesson that isn't in the review.
    other = client.post(f"{lessons[1]}/runs").json()["exercises"][0]
    data = {"exercise_id": other["id"], "response": {"type": other["content"]["type"]}}
    data["response"] |= WRONG[other["content"]["type"]]
    assert (
        client.post(f"/api/v1/runs/{run['id']}/answers", json=data).status_code == 404
    )

    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    assert client.get(f"{course}/review").json()["ideas"] == []
    data = {
        "exercise_id": exercise["id"],
        "response": {"type": exercise["content"]["type"]}
        | WRONG[exercise["content"]["type"]],
    }
    assert (
        client.post(f"/api/v1/runs/{run['id']}/answers", json=data).status_code == 404
    )
    assert client.post(f"/api/v1/runs/{run['id']}/finish").status_code == 404

    sign_in_as(client, google, "dan")
    assert client.get(f"{course}/review").status_code == 404


def test_review_xp_counts_on_the_weekly_leaderboard(
    client: TestClient,
    course: str,
    settings: Settings,
    lessons: list[str],  # noqa: F811
) -> None:
    solve(client, lessons[0])
    right = learn_answers(client, lessons[:1])
    make_due(settings)
    result = play_review(client, course, right)
    [mine] = client.get(f"{course}/leaderboard").json()["standings"]
    assert mine["xp"] == 70 + result["xp"]
