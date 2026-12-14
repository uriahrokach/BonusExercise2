from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelAuthenticationError, ModelOverloadedError

import fake_agent
from app.agent.lesson import LessonRequest, WrittenLesson
from app.agent.outline import KeptLesson, Outline, OutlineRequest, UnitPlan
from app.agent.result import AgentResult
from app.config import Settings
from app.storage import Storage
from helpers import (
    ALGEBRA,
    PDF,
    FakeGoogle,
    join,
    request_phase,
    run_worker,
    sign_in_as,
    start_upload,
    upload,
)

PHASES = "/api/v1/phases"
FEEDBACK = {"feedback": "Make it harder"}


async def refuse(request: OutlineRequest) -> AgentResult[Outline]:
    raise ModelAuthenticationError("fake", "no key")


def start_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> str:
    """Upload one PDF and ask for its lessons. The worker hasn't run yet."""
    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    response = request_phase(client, course)
    assert response.status_code == 201
    return f"{PHASES}/{response.json()['id']}"


@pytest.fixture
def failed_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> str:
    phase = start_phase(client, course, settings, storage)
    run_worker(settings, storage, propose_outline=refuse)
    return phase


def test_new_material_becomes_published_lessons_without_a_review(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    start_phase(client, course, settings, storage)
    [waiting] = client.get(f"{course}/phases").json()
    assert (waiting["number"], waiting["status"]) == (1, "drafting")
    assert waiting["units"] == []

    run_worker(settings, storage)

    [published] = client.get(f"{course}/phases").json()
    assert published["status"] == "published"
    [unit] = published["units"]
    assert unit["title"] == "week4.pdf"
    assert unit["lessons"] == [
        {"goal": "Page 1", "status": "ready"},
        {"goal": "Page 2", "status": "ready"},
    ]


def test_course_instructions_reach_every_ai_step(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    received = []

    async def propose(request: OutlineRequest) -> AgentResult[Outline]:
        received.append(request.instructions)
        return await fake_agent.propose_outline(request)

    async def write(request: LessonRequest) -> AgentResult[WrittenLesson]:
        received.append(request.instructions)
        return await fake_agent.write_lesson(request)

    client.patch(course, json=ALGEBRA | {"instructions": " Focus on proofs "})
    start_phase(client, course, settings, storage)
    run_worker(settings, storage, propose_outline=propose, write_lesson=write)

    assert received == ["Focus on proofs"] * 3


def test_only_new_readable_files_go_into_a_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    start_phase(client, course, settings, storage)
    run_worker(settings, storage)
    start_upload(client, course, "unfinished.txt", 5)
    upload(client, course, "broken.pdf", b"not a pdf")
    run_worker(settings, storage)
    materials = client.get(f"{course}/materials").json()
    numbers = {item["filename"]: item["phase_number"] for item in materials}
    assert numbers == {"week4.pdf": 1, "unfinished.txt": None, "broken.pdf": None}

    for material in materials:
        data = {"material_ids": [material["id"]]}
        assert client.post(f"{course}/phases", json=data).status_code == 409
    assert client.post(f"{course}/phases", json={"material_ids": []}).status_code == 422


def test_only_one_unfinished_phase_at_a_time(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
    failed_phase: str,
) -> None:
    upload(client, course, "more.txt", b"more")
    run_worker(settings, storage)

    assert request_phase(client, course).status_code == 409


def test_only_a_failed_phase_can_be_retried(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = start_phase(client, course, settings, storage)
    for _ in ("drafting", "published"):
        assert client.post(f"{phase}/retry").status_code == 409
        run_worker(settings, storage)


def test_failed_plan_gives_a_reason_and_can_be_retried(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
    failed_phase: str,
) -> None:
    [failed] = client.get(f"{course}/phases").json()
    assert failed["status"] == "failed"
    assert "API key" in failed["error"]

    retried = client.post(f"{failed_phase}/retry").json()
    assert (retried["status"], retried["error"]) == ("drafting", None)
    run_worker(settings, storage)
    assert client.get(f"{course}/phases").json()[0]["status"] == "published"


def test_only_failed_lessons_are_written_again(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    async def fail_on_page_two(request: LessonRequest) -> AgentResult[WrittenLesson]:
        if request.goal == "Page 2":
            raise ModelOverloadedError("fake", "overloaded")
        return await fake_agent.write_lesson(request)

    phase = start_phase(client, course, settings, storage)
    run_worker(settings, storage, write_lesson=fail_on_page_two)
    [failed] = client.get(f"{course}/phases").json()
    assert failed["status"] == "failed"
    assert failed["error"] == "The AI couldn't finish this."
    assert failed["progress"]["lessons_ready"] == 1

    assert client.post(f"{phase}/retry").json()["status"] == "building"
    run_worker(settings, storage)
    [published] = client.get(f"{course}/phases").json()
    assert (published["status"], published["error"]) == ("published", None)
    # One plan and two lessons. The finished lesson was not paid for again.
    assert published["progress"]["cost_usd"] == 0.5


def test_discarding_a_phase_frees_its_files(
    client: TestClient, course: str, failed_phase: str
) -> None:
    [material] = client.get(f"{course}/materials").json()
    address = f"/api/v1/materials/{material['id']}"
    assert client.delete(address).status_code == 409

    assert client.delete(failed_phase).status_code == 204
    assert client.get(f"{course}/phases").json() == []
    assert client.get(f"{course}/materials").json()[0]["phase_number"] is None
    assert client.delete(address).status_code == 204


def test_replacement_takes_over_when_it_is_ready(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    old = start_phase(client, course, settings, storage)
    run_worker(settings, storage)
    [unit] = client.get(f"{course}/path").json()
    upload(client, course, "more.txt", b"more")
    run_worker(settings, storage)

    new = request_phase(client, course, replaces=old.split("/")[-1]).json()
    assert new["number"] == 1
    assert len(new["material_ids"]) == 2
    # Learners keep the old lessons while the new ones are written.
    assert client.get(f"{course}/path").json() == [unit]

    run_worker(settings, storage)
    [phase] = client.get(f"{course}/phases").json()
    assert (phase["id"], phase["status"]) == (new["id"], "published")
    path = client.get(f"{course}/path").json()
    assert [item["title"] for item in path] == ["week4.pdf", "more.txt"]
    assert unit["id"] not in [item["id"] for item in path]


def test_discarding_a_replacement_keeps_the_old_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    old = start_phase(client, course, settings, storage)
    run_worker(settings, storage)
    path = client.get(f"{course}/path").json()
    new = request_phase(client, course, replaces=old.split("/")[-1]).json()

    assert client.delete(f"{PHASES}/{new['id']}").status_code == 204
    run_worker(settings, storage)

    assert client.get(f"{course}/path").json() == path
    assert client.get(f"{course}/materials").json()[0]["phase_number"] == 1


def test_phase_discarded_while_it_is_written_stays_discarded(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = start_phase(client, course, settings, storage)
    written = []

    async def discard_and_write(request: LessonRequest) -> AgentResult[WrittenLesson]:
        written.append(request.goal)
        assert client.delete(phase).status_code == 204
        return await fake_agent.write_lesson(request)

    run_worker(settings, storage, write_lesson=discard_and_write)

    assert written == ["Page 1"]
    assert client.get(f"{course}/phases").json() == []
    assert client.get(f"{course}/path").json() == []


def test_phase_cannot_be_discarded_while_it_is_planned(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = start_phase(client, course, settings, storage)

    async def discard_and_propose(request: OutlineRequest) -> AgentResult[Outline]:
        assert client.delete(phase).status_code == 409
        return await fake_agent.propose_outline(request)

    run_worker(settings, storage, propose_outline=discard_and_propose)

    assert client.get(f"{course}/phases").json()[0]["status"] == "published"


def test_discarding_a_published_phase_removes_its_lessons(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = start_phase(client, course, settings, storage)
    run_worker(settings, storage)

    assert client.delete(phase).status_code == 204
    assert client.delete(phase).status_code == 404
    assert client.get(f"{course}/path").json() == []

    replacement = {"material_ids": [str(uuid4())], "replaces": phase.split("/")[-1]}
    assert client.post(f"{course}/phases", json=replacement).status_code == 409


def test_only_the_owner_can_see_and_change_phases(
    client: TestClient, google: FakeGoogle, course: str, failed_phase: str
) -> None:
    itai = join(client, google, course, "itai")
    client.patch(f"{course}/members/{itai}", json={"role": "editor"})
    data = {"material_ids": [str(uuid4())]}

    for name, status in (("itai", 403), ("dan", 404)):
        sign_in_as(client, google, name)
        assert client.get(f"{course}/phases").status_code == status
        assert client.post(f"{course}/phases", json=data).status_code == status
        assert client.post(f"{failed_phase}/retry").status_code == status
        assert client.delete(failed_phase).status_code == status
        assert (
            client.post(f"{failed_phase}/feedback", json=FEEDBACK).status_code == status
        )


def test_feedback_rewrites_only_the_lessons_it_concerns(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    old = start_phase(client, course, settings, storage)
    run_worker(settings, storage)
    [old_unit] = client.get(f"{course}/path").json()
    outlines: list[OutlineRequest] = []
    written: list[LessonRequest] = []

    async def propose(request: OutlineRequest) -> AgentResult[Outline]:
        outlines.append(request)
        return await fake_agent.propose_outline(request)

    async def write(request: LessonRequest) -> AgentResult[WrittenLesson]:
        written.append(request)
        return await fake_agent.write_lesson(request)

    response = client.post(f"{old}/feedback", json={"feedback": " Make it harder "})
    assert response.status_code == 201
    new = response.json()
    assert (new["number"], new["feedback"]) == (1, "Make it harder")
    run_worker(settings, storage, propose_outline=propose, write_lesson=write)

    [request] = outlines
    assert request.feedback == "Make it harder"
    assert [lesson.goal for lesson in request.current_lessons] == ["Page 1", "Page 2"]
    assert len(request.current_lessons[0].exercises) == 5
    [lesson] = written
    assert (lesson.goal, lesson.notes) == ("Page 2, better", "Make it harder")
    assert lesson.previous and lesson.previous.goal == "Page 2"

    [phase] = client.get(f"{course}/phases").json()
    assert (phase["id"], phase["status"]) == (new["id"], "published")
    assert phase["changes"] == "Improved the later lessons."
    # Only the new lesson and the plan are paid for.
    assert phase["progress"]["cost_usd"] == 0.3
    [unit] = client.get(f"{course}/path").json()
    assert [item["goal"] for item in unit["lessons"]] == ["Page 1", "Page 2, better"]
    assert unit["lessons"][0]["exercises"] == old_unit["lessons"][0]["exercises"]
    assert unit["lessons"][0]["id"] != old_unit["lessons"][0]["id"]


def test_feedback_that_only_drops_lessons_needs_no_writing(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    old = start_phase(client, course, settings, storage)
    run_worker(settings, storage)

    async def keep_first(request: OutlineRequest) -> AgentResult[Outline]:
        kept = KeptLesson(lesson_id=request.current_lessons[0].id)
        outline = Outline(units=[UnitPlan(title="Short", lessons=[kept])])
        return AgentResult(outline, "fake", 1, None)

    async def never_write(request: LessonRequest) -> AgentResult[WrittenLesson]:
        raise AssertionError("Nothing should be written")

    client.post(f"{old}/feedback", json=FEEDBACK)
    run_worker(settings, storage, propose_outline=keep_first, write_lesson=never_write)

    [phase] = client.get(f"{course}/phases").json()
    assert phase["status"] == "published"
    [unit] = client.get(f"{course}/path").json()
    assert [item["goal"] for item in unit["lessons"]] == ["Page 1"]


def test_feedback_is_only_for_a_published_phase_with_nothing_else_in_the_works(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = start_phase(client, course, settings, storage)
    assert client.post(f"{phase}/feedback", json=FEEDBACK).status_code == 409
    run_worker(settings, storage)

    assert client.post(f"{phase}/feedback", json={"feedback": "  "}).status_code == 422
    assert client.post(f"{phase}/feedback", json=FEEDBACK).status_code == 201
    assert client.post(f"{phase}/feedback", json=FEEDBACK).status_code == 409


def test_owner_opens_and_locks_phases_and_a_replacement_stays_open(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    settings: Settings,
    storage: Storage,
) -> None:
    phase = start_phase(client, course, settings, storage)
    run_worker(settings, storage)
    [unit] = client.get(f"{course}/path").json()
    # The owner can play a phase before learners can.
    assert (unit["phase_is_open"], unit["lessons"][0]["state"]) == (False, "open")

    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    [unit] = client.get(f"{course}/path").json()
    assert {lesson["state"] for lesson in unit["lessons"]} == {"locked"}
    lesson = unit["lessons"][0]["id"]
    assert client.post(f"/api/v1/lessons/{lesson}/runs").status_code == 409
    assert client.get(f"{course}/challenge").json()["status"] == "none"
    opening = client.put(f"{phase}/open", json={"is_open": True})
    assert opening.status_code == 403

    sign_in_as(client, google, "noa")
    assert client.put(f"{phase}/open", json={"is_open": True}).json()["is_open"]
    sign_in_as(client, google, "itai")
    [unit] = client.get(f"{course}/path").json()
    assert unit["phase_is_open"]
    assert client.post(f"/api/v1/lessons/{lesson}/runs").status_code == 201

    sign_in_as(client, google, "noa")
    new = client.post(f"{phase}/feedback", json=FEEDBACK).json()
    response = client.put(f"{PHASES}/{new['id']}/open", json={"is_open": True})
    assert response.status_code == 409
    run_worker(settings, storage)
    [replacement] = client.get(f"{course}/phases").json()
    assert (replacement["id"], replacement["is_open"]) == (new["id"], True)

    client.put(f"{PHASES}/{new['id']}/open", json={"is_open": False})
    sign_in_as(client, google, "itai")
    [unit] = client.get(f"{course}/path").json()
    assert {lesson["state"] for lesson in unit["lessons"]} == {"locked"}
