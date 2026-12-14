import pytest
from fastapi.testclient import TestClient

import fake_agent
from app.agent.challenge import ChallengeRequest, WrittenChallenge
from app.agent.result import AgentResult
from app.config import Settings
from app.storage import Storage
from helpers import FakeGoogle, join, run_sql, run_worker, sign_in_as
from test_learning import lessons  # noqa: F401

CHALLENGES = "/api/v1/challenges"


def open_challenge(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> dict:
    assert client.get(f"{course}/challenge").json()["status"] == "waiting"
    run_worker(settings, storage)
    overview = client.get(f"{course}/challenge").json()
    assert overview["status"] == "ready"
    return overview


def respond(step: dict, right: bool) -> dict:
    content = step["content"]
    if content["type"] == "fill_blank":
        return {"type": "fill_blank", "text": "6" if right else "7"}
    chosen = content["options"].index("120" if right else "60")
    return {"type": "multiple_choice", "chosen": [chosen]}


def answer(
    client: TestClient, challenge: str, problem: dict, number: int, right: bool
) -> dict:
    step = problem["steps"][-1]
    data = {"problem": number, "response": respond(step, right)}
    result = client.post(f"{CHALLENGES}/{challenge}/answers", json=data)
    assert result.status_code == 200
    return result.json()


def take(client: TestClient, challenge: str, rights: list[list[bool]]) -> dict:
    """Answer each problem's steps right or wrong, then finish."""
    sheet = client.post(f"{CHALLENGES}/{challenge}/start").json()
    for number, problem in enumerate(sheet["problems"]):
        for right in rights[number] if number < len(rights) else []:
            problem = answer(client, challenge, problem, number, right)["problem"]
    return client.post(f"{CHALLENGES}/{challenge}/finish").json()


@pytest.mark.usefixtures("lessons")
def test_challenge_is_written_when_first_opened_and_sent_without_answers(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    requests: list[ChallengeRequest] = []

    async def write(request: ChallengeRequest) -> AgentResult[WrittenChallenge]:
        requests.append(request)
        return await fake_agent.write_challenge(request)

    assert client.get(f"{course}/challenge").json()["status"] == "waiting"
    run_worker(settings, storage, write_challenge=write)
    [request] = requests
    assert request.passages and request.lesson_goals and request.unit_titles

    overview = client.get(f"{course}/challenge").json()
    # The flawed problem is left out.
    assert (overview["title"], overview["problem_count"]) == ("Factorials", 4)
    assert [item["steps"] for item in overview["previews"]] == [2, 2, 2]
    assert overview["entry"] is None

    started = client.post(f"{CHALLENGES}/{overview['id']}/start")
    sheet = started.json()
    assert [len(problem["steps"]) for problem in sheet["problems"]] == [1, 1, 1, 1]
    assert "accepted" not in started.text and "120" not in started.text
    assert "Multiply" not in started.text


def test_no_challenge_before_there_are_lessons(client: TestClient, course: str) -> None:
    assert client.get(f"{course}/challenge").json()["status"] == "none"


@pytest.mark.usefixtures("lessons")
def test_steps_open_one_at_a_time_and_hints_cost_points(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    challenge = open_challenge(client, course, settings, storage)["id"]
    address = f"{CHALLENGES}/{challenge}"
    assert client.post(f"{address}/hints", json={"problem": 0}).status_code == 409
    sheet = client.post(f"{address}/start").json()

    first = answer(client, challenge, sheet["problems"][0], 0, True)
    assert first["is_correct"]
    assert [step["is_correct"] for step in first["problem"]["steps"]] == [True, None]
    hinted = client.post(f"{address}/hints", json={"problem": 0}).json()
    assert hinted["steps"][1]["hint"] == "Go on to 4 and 5"
    done = answer(client, challenge, hinted, 0, True)["problem"]
    assert [step["is_correct"] for step in done["steps"]] == [True, True]
    data = {"problem": 0, "response": {"type": "fill_blank", "text": "6"}}
    assert client.post(f"{address}/answers", json=data).status_code == 409
    assert not answer(client, challenge, sheet["problems"][1], 1, False)["is_correct"]

    # 10 and 5 of 80 points.
    result = client.post(f"{address}/finish").json()
    assert (result["score"], result["xp"]) == (19, 38)
    assert client.post(f"{address}/start").status_code == 409
    assert client.get("/api/v1/me/stats").json()["xp"] == 38
    [standing] = client.get(f"{course}/leaderboard").json()["standings"]
    assert standing["xp"] == 38
    [activity] = client.get(f"{course}/feed").json()
    assert (activity["lesson_goal"], activity["challenge_score"]) == ("Factorials", 19)


@pytest.mark.usefixtures("lessons")
def test_time_running_out_ends_the_attempt(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    challenge = open_challenge(client, course, settings, storage)["id"]
    sheet = client.post(f"{CHALLENGES}/{challenge}/start").json()
    answer(client, challenge, sheet["problems"][0], 0, True)
    run_sql(
        settings.database_url,
        "update challenge_entries set started_at = started_at - interval '31 minutes'",
    )

    data = {"problem": 1, "response": respond(sheet["problems"][1]["steps"][0], True)}
    assert (
        client.post(f"{CHALLENGES}/{challenge}/answers", json=data).status_code == 409
    )
    entry = client.get(f"{course}/challenge").json()["entry"]
    assert (entry["finished_at"], entry["score"]) == (entry["deadline"], 12)


@pytest.mark.usefixtures("lessons")
def test_solutions_and_last_week_open_after_closing(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    challenge = open_challenge(client, course, settings, storage)["id"]
    take(client, challenge, [[True, True], [True, False]])
    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    take(client, challenge, [[True, True], [True, True]])
    assert client.get(f"{CHALLENGES}/{challenge}/solutions").status_code == 409

    run_sql(
        settings.database_url,
        "update challenges set opens_at = opens_at - interval '7 days', "
        "closes_at = closes_at - interval '7 days'",
    )
    sign_in_as(client, google, "noa")
    overview = client.get(f"{course}/challenge").json()
    assert overview["status"] == "waiting"
    last_week = overview["last_week"]
    assert (last_week["score"], last_week["place"], last_week["entries"]) == (38, 2, 2)

    solutions = client.get(f"{CHALLENGES}/{challenge}/solutions").json()
    assert (solutions["your_score"], solutions["entries"]) == (38, 2)
    steps = solutions["problems"][1]["steps"]
    assert [step["your_result"] for step in steps] == ["right", "wrong"]
    assert [step["percent_right"] for step in steps] == [100, 50]
    assert steps[1]["correct_response"]["type"] == "multiple_choice"
    assert solutions["problems"][0]["solution"] == "$3! = 6$, $5! = 120$"


@pytest.mark.usefixtures("lessons")
def test_friends_see_results_unless_hidden(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    challenge = open_challenge(client, course, settings, storage)["id"]
    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    take(client, challenge, [[True, True]])

    sign_in_as(client, google, "noa")
    [result] = client.get(f"{course}/challenge").json()["results"]
    assert (result["display_name"], result["score"], result["is_you"]) == (
        "itai",
        25,
        False,
    )

    sign_in_as(client, google, "itai")
    client.put(f"{course}/visibility", json={"visibility": "private"})
    sign_in_as(client, google, "noa")
    assert client.get(f"{course}/challenge").json()["results"] == []


@pytest.mark.usefixtures("lessons")
def test_failed_challenge_can_be_retried_by_the_owner(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    async def write_badly(request: ChallengeRequest) -> AgentResult[WrittenChallenge]:
        result = await fake_agent.write_challenge(request)
        for problem in result.output.problems[1:]:
            problem.flaw = "Unclear"
        return result

    client.get(f"{course}/challenge")
    run_worker(settings, storage, write_challenge=write_badly)
    overview = client.get(f"{course}/challenge").json()
    assert (overview["status"], overview["error"]) == (
        "failed",
        "Too many problems failed their checks.",
    )

    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    assert client.post(f"{course}/challenge/retry").status_code == 403
    sign_in_as(client, google, "noa")
    assert client.post(f"{course}/challenge/retry").status_code == 204
    run_worker(settings, storage)
    assert client.get(f"{course}/challenge").json()["status"] == "ready"
