import asyncio
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import fake_agent
from app.agent.lesson import LessonRequest, WrittenLesson
from app.agent.result import AgentResult
from app.config import Settings
from app.db.models import Exercise, Lesson, Unit
from app.storage import Storage
from helpers import PDF, request_phase, run_worker, upload


@pytest.fixture
def phase(client: TestClient, course: str, settings: Settings, storage: Storage) -> str:
    """The ID of a phase whose two lessons are still to be written."""
    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    return request_phase(client, course).json()["id"]


def load_exercises(database_url: str, phase_id: str) -> list[Exercise]:
    async def load() -> list[Exercise]:
        engine = create_async_engine(database_url)
        async with AsyncSession(engine) as db:
            found = await db.scalars(
                select(Exercise)
                .join(Lesson)
                .join(Unit)
                .where(Unit.phase_id == phase_id)
                .order_by(Unit.position, Lesson.position, Exercise.position)
            )
            exercises = list(found)
        await engine.dispose()
        return exercises

    return asyncio.run(load())


def test_lessons_are_saved_with_their_sources_and_cost(
    client: TestClient, course: str, settings: Settings, storage: Storage, phase: str
) -> None:
    run_worker(settings, storage)

    [published] = client.get(f"{course}/phases").json()
    assert published["status"] == "published"
    assert published["progress"] == {
        "lessons": 2,
        "lessons_ready": 2,
        "exercises_held_back": 2,
        "cost_usd": 0.5,
        "tokens": [
            {
                "step": "planner",
                "calls": 1,
                "input_tokens": 5000,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 800,
            },
            {
                "step": "writer",
                "calls": 2,
                "input_tokens": 8000,
                "cache_read_tokens": 6000,
                "cache_write_tokens": 0,
                "output_tokens": 5000,
            },
            {
                "step": "reviewer",
                "calls": 2,
                "input_tokens": 6000,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "output_tokens": 600,
            },
        ],
    }
    exercises = load_exercises(settings.database_url, phase)
    assert len(exercises) == 12
    assert all(exercise.source_chunk_ids for exercise in exercises)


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
