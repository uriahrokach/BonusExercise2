"""The lesson step of the pipeline: what goes in, what comes out."""

from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.agent.outline import CurrentLesson, Passage
from app.agent.result import AgentResult
from app.exercises import AnyExercise


class LessonRequest(BaseModel):
    course_title: str
    language: str
    instructions: str
    unit_title: str
    goal: str
    passages: list[Passage]
    # Set when the lesson is written because of the owner's feedback.
    notes: str = ""
    previous: CurrentLesson | None = None


class WrittenExercise(BaseModel):
    draft: AnyExercise
    source_chunk_ids: list[UUID]
    # Why the exercise failed its checks. Learners never get one that did.
    problem: str | None


class WrittenLesson(BaseModel):
    concept_card: str
    exercises: list[WrittenExercise]


WriteLesson = Callable[[LessonRequest], Coroutine[Any, Any, AgentResult[WrittenLesson]]]
