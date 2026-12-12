"""The outline step of the pipeline: what goes in, what comes out."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.agent.result import AgentResult
from app.db.models import MaterialKind

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class Passage(BaseModel):
    chunk_id: UUID
    page: int | None
    text: str


class SourceMaterial(BaseModel):
    filename: str
    kind: MaterialKind
    week: int
    passages: list[Passage]


class OutlineRequest(BaseModel):
    course_title: str
    language: str
    # The owner's wishes, such as "the exam focuses on proofs".
    instructions: str
    materials: list[SourceMaterial]


class LessonPlan(BaseModel):
    goal: ShortText
    concept_tags: list[ShortText]
    # The passages the lesson will be generated from.
    source_chunk_ids: Annotated[list[UUID], Field(min_length=1)]


class UnitPlan(BaseModel):
    title: ShortText
    lessons: Annotated[list[LessonPlan], Field(min_length=1)]


class Outline(BaseModel):
    units: Annotated[list[UnitPlan], Field(min_length=1)]


ProposeOutline = Callable[[OutlineRequest], Coroutine[Any, Any, AgentResult[Outline]]]
