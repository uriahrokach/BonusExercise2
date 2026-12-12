import asyncio
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelAuthenticationError, ModelOverloadedError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import fake_agent
from app.agent.lesson import LessonRequest, WrittenLesson
from app.agent.outline import Outline, OutlineRequest
from app.agent.result import AgentResult
from app.config import Settings
from app.db.models import Exercise, Lesson, Unit
from app.storage import Storage
from helpers import PDF, run_worker, upload


@pytest.fixture
def phase(client: TestClient, course: str, settings: Settings, storage: Storage) -> str:
    """A phase with a two-lesson outline, just approved by Noa."""
    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    phase_id = client.post(f"{course}/phases", json={"note": ""}).json()["id"]
    run_worker(settings, storage)
    address = f"/api/v1/phases/{phase_id}"
    assert client.post(f"{address}/approve").status_code == 200
    return address


def load_exercises(database_url: str, phase: str) -> list[Exercise]:
    async def load() -> list[Exercise]:
        engine = create_async_engine(database_url)
        async with AsyncSession(engine) as db:
            found = await db.scalars(
                select(Exercise)
                .join(Lesson)
                .join(Unit)
                .where(Unit.phase_id == phase.rsplit("/", 1)[1])
                .order_by(Unit.position, Lesson.position, Exercise.position)
            )
            exercises = list(found)
        await engine.dispose()
        return exercises

    return asyncio.run(load())


def test_approved_phase_is_written_and_published(
    client: TestClient, course: str, settings: Settings, storage: Storage, phase: str
) -> None:
    [building] = client.get(f"{course}/phases").json()
    assert building["status"] == "building"
    assert building["progress"]["lessons"] == 2
    assert building["progress"]["lessons_ready"] == 0

    run_worker(settings, storage)

    [published] = client.get(f"{course}/phases").json()
    assert published["status"] == "published"
    assert published["progress"] == {
        "lessons": 2,
        "lessons_ready": 2,
        "exercises_held_back": 2,
        "cost_usd": 0.5,
    }
    exercises = load_exercises(settings.database_url, phase)
    assert len(exercises) == 12
    assert all(exercise.source_chunk_ids for exercise in exercises)


def test_published_phase_cannot_be_changed(
    client: TestClient, settings: Settings, storage: Storage, phase: str
) -> None:
    run_worker(settings, storage)

    assert client.delete(phase).status_code == 409
    assert client.post(f"{phase}/approve").status_code == 409
    assert client.post(f"{phase}/retry").status_code == 409


def test_only_failed_lessons_are_written_again(
    client: TestClient, course: str, settings: Settings, storage: Storage, phase: str
) -> None:
    async def fail_on_page_two(request: LessonRequest) -> AgentResult[WrittenLesson]:
        if request.goal == "Page 2":
            raise ModelOverloadedError("fake", "overloaded")
        return await fake_agent.write_lesson(request)

    run_worker(settings, storage, write_lesson=fail_on_page_two)
    [failed] = client.get(f"{course}/phases").json()
    assert failed["status"] == "failed"
    assert failed["error"] == "The AI couldn't finish this."
    assert failed["progress"]["lessons_ready"] == 1

    assert client.post(f"{phase}/retry").json()["status"] == "building"
    run_worker(settings, storage)
    [published] = client.get(f"{course}/phases").json()
    assert (published["status"], published["error"]) == ("published", None)
    # One outline and two lessons. The finished lesson was not paid for again.
    assert published["progress"]["cost_usd"] == 0.5


def test_lesson_with_too_few_good_exercises_fails_but_its_cost_counts(
    client: TestClient, course: str, settings: Settings, storage: Storage, phase: str
) -> None:
    async def write_poorly(request: LessonRequest) -> AgentResult[WrittenLesson]:
        result = await fake_agent.write_lesson(request)
        result.output.exercises = result.output.exercises[1:]
        return AgentResult(result.output, "fake", 1, Decimal("0.20"))

    run_worker(settings, storage, write_lesson=write_poorly)

    [failed] = client.get(f"{course}/phases").json()
    assert failed["status"] == "failed"
    assert "failed their checks" in failed["error"]
    assert failed["progress"]["cost_usd"] == 0.5
    assert load_exercises(settings.database_url, phase) == []


def test_outline_without_a_working_key_fails_with_a_reason_and_can_be_retried(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    async def refuse(request: OutlineRequest) -> AgentResult[Outline]:
        raise ModelAuthenticationError("fake", "no key")

    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    phase_id = client.post(f"{course}/phases", json={"note": ""}).json()["id"]
    run_worker(settings, storage, propose_outline=refuse)
    [failed] = client.get(f"{course}/phases").json()
    assert failed["status"] == "failed"
    assert "API key" in failed["error"]

    retried = client.post(f"/api/v1/phases/{phase_id}/retry").json()
    assert (retried["status"], retried["error"]) == ("drafting", None)
    run_worker(settings, storage)
    assert client.get(f"{course}/phases").json()[0]["status"] == "review"
