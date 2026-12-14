"""The weekly challenge step of the pipeline: what goes in, what comes out."""

from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.agent.outline import Passage
from app.agent.result import AgentResult
from app.exercises import AnyExercise


class ChallengeRequest(BaseModel):
    course_title: str
    language: str
    instructions: str
    unit_titles: list[str]
    # What the lessons of those units taught.
    lesson_goals: list[str]
    passages: list[Passage]


class WrittenStep(BaseModel):
    draft: AnyExercise
    hint: str


class WrittenProblem(BaseModel):
    title: str
    setup: str
    steps: list[WrittenStep]
    solution: str
    source_chunk_ids: list[UUID]
    # Why the problem failed its checks. Learners never get one that did.
    flaw: str | None


class WrittenChallenge(BaseModel):
    title: str
    problems: list[WrittenProblem]


WriteChallenge = Callable[
    [ChallengeRequest], Coroutine[Any, Any, AgentResult[WrittenChallenge]]
]
