import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelAuthenticationError, ModelOverloadedError

import fake_agent
from app.agent.lesson import LessonRequest, WrittenLesson
from app.agent.outline import Outline, OutlineRequest
from app.agent.result import AgentResult
from app.config import Settings
from app.storage import Storage
from helpers import (
    ALGEBRA,
    PDF,
    FakeGoogle,
    join,
    run_worker,
    sign_in_as,
    start_upload,
    upload,
)

PHASES = "/api/v1/phases"


async def refuse(request: OutlineRequest) -> AgentResult[Outline]:
    raise ModelAuthenticationError("fake", "no key")


def start_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> str:
    """Upload one PDF and ask for its lessons. The worker hasn't run yet."""
    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    response = client.post(f"{course}/phases")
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
    assert client.post(f"{course}/phases").status_code == 409

    second = start_phase(client, course, settings, storage)
    materials = client.get(f"{course}/materials").json()
    used = [m["filename"] for m in materials if m["phase_id"] == second.split("/")[-1]]
    assert used == ["week4.pdf"]


def test_only_one_unfinished_phase_at_a_time(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
    failed_phase: str,
) -> None:
    upload(client, course, "more.txt", b"more")
    run_worker(settings, storage)

    assert client.post(f"{course}/phases").status_code == 409


def test_phase_can_only_be_changed_after_it_fails(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = start_phase(client, course, settings, storage)
    for _ in ("drafting", "published"):
        assert client.delete(phase).status_code == 409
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
    assert client.get(f"{course}/materials").json()[0]["phase_id"] is None
    assert client.delete(address).status_code == 204


def test_only_the_owner_can_see_and_change_phases(
    client: TestClient, google: FakeGoogle, course: str, failed_phase: str
) -> None:
    itai = join(client, google, course, "itai")
    client.patch(f"{course}/members/{itai}", json={"role": "editor"})

    for name, status in (("itai", 403), ("dan", 404)):
        sign_in_as(client, google, name)
        assert client.get(f"{course}/phases").status_code == status
        assert client.post(f"{course}/phases").status_code == status
        assert client.post(f"{failed_phase}/retry").status_code == status
        assert client.delete(failed_phase).status_code == status
