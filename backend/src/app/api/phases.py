from collections.abc import Sequence
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUserDep, OwnerDep, get_membership, get_owner_membership
from app.db.models import Course, LessonStatus, Phase, PhaseStatus
from app.db.session import SessionDep
from app.domain import lessons, phases

router = APIRouter(tags=["phases"])


class LessonOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    goal: str
    status: LessonStatus


class UnitOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    lessons: list[LessonOutput]


class StepTokensOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    step: Literal["planner", "reshaper", "writer", "reviewer", "rewrite"]
    calls: int
    input_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    output_tokens: int


class ProgressOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lessons: int
    lessons_ready: int
    exercises_held_back: int
    cost_usd: float
    # Totals for each step, in the order it first ran.
    tokens: list[StepTokensOutput]


class PhaseInput(BaseModel):
    material_ids: Annotated[set[UUID], Field(min_length=1)]
    # The published phase that the new one takes the place of, once it is ready.
    replaces: UUID | None = None


class ClaimOutput(BaseModel):
    lesson_goal: str
    question: str
    response: str
    accepted: list[str]


class FeedbackInput(BaseModel):
    feedback: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


class OpenInput(BaseModel):
    is_open: bool


class PhaseOutput(BaseModel):
    id: UUID
    number: int
    status: PhaseStatus
    # Whether learners can play it, once published.
    is_open: bool
    error: str | None
    # What the owner asked to change, and what the AI did about it.
    feedback: str
    changes: str | None
    material_ids: list[UUID]
    # Typed answers that learners say were wrongly rejected.
    claims: list[ClaimOutput]
    # Empty until the worker has planned the lessons.
    units: list[UnitOutput]
    progress: ProgressOutput


async def get_owned_phase(
    phase_id: UUID, db: SessionDep, user: CurrentUserDep
) -> Phase:
    phase = await db.get(Phase, phase_id, options=[selectinload(Phase.materials)])
    if not phase or phase.status == PhaseStatus.ARCHIVED:
        raise HTTPException(404, "Phase not found")
    await get_owner_membership(await get_membership(phase.course_id, db, user))
    return phase


OwnedPhaseDep = Annotated[Phase, Depends(get_owned_phase)]


@router.get("/courses/{course_id}/phases")
async def get_phases(db: SessionDep, owner: OwnerDep) -> list[PhaseOutput]:
    found = await phases.list_phases(db, owner.course_id)
    return [await to_output(db, phase) for phase in found]


@router.post("/courses/{course_id}/phases", status_code=201)
async def start_phase(data: PhaseInput, db: SessionDep, owner: OwnerDep) -> PhaseOutput:
    existing = await list_finished_phases(db, owner.course_id)
    others = [phase for phase in existing if phase.id != data.replaces]
    if data.replaces and len(others) == len(existing):
        raise HTTPException(409, "The phase to replace is no longer in the course")
    materials = await phases.list_ready_materials(
        db, owner.course_id, data.material_ids
    )
    used_elsewhere = {material.id for phase in others for material in phase.materials}
    if len(materials) != len(data.material_ids) or used_elsewhere & data.material_ids:
        raise HTTPException(409, "Some of the files can't be used")

    replaced = next((phase for phase in existing if phase.id == data.replaces), None)
    last_number = max((phase.number for phase in existing), default=0)
    phase = Phase(
        course_id=owner.course_id,
        number=replaced.number if replaced else last_number + 1,
        materials=materials,
    )
    db.add(phase)
    await db.commit()
    return await to_output(db, phase)


@router.post("/phases/{phase_id}/feedback", status_code=201)
async def give_feedback(
    data: FeedbackInput, db: SessionDep, phase: OwnedPhaseDep
) -> PhaseOutput:
    """Have the AI make a new version, which keeps the lessons that were fine."""
    if phase not in await list_finished_phases(db, phase.course_id):
        raise HTTPException(409, "The phase is no longer in the course")
    new_version = Phase(
        course_id=phase.course_id,
        number=phase.number,
        materials=list(phase.materials),
        feedback=data.feedback,
    )
    db.add(new_version)
    await db.commit()
    return await to_output(db, new_version)


async def list_finished_phases(db: AsyncSession, course_id: UUID) -> Sequence[Phase]:
    """The published phases, after checking that no other phase is in the works."""
    # One at a time per course, so that two phases can't be started together.
    await db.get_one(Course, course_id, with_for_update=True)
    existing = await phases.list_phases(db, course_id)
    if any(phase.status != PhaseStatus.PUBLISHED for phase in existing):
        raise HTTPException(409, "Finish or discard the current phase first")
    return existing


@router.post("/phases/{phase_id}/retry")
async def retry_phase(db: SessionDep, phase: OwnedPhaseDep) -> PhaseOutput:
    # Checked before locking too, because the worker can hold its lock for minutes.
    if phase.status == PhaseStatus.FAILED:
        await db.refresh(phase, with_for_update=True)
    if phase.status != PhaseStatus.FAILED:
        raise HTTPException(409, "Only a phase that stopped can be tried again")
    await lessons.retry_phase(db, phase)
    await db.commit()
    return await to_output(db, phase)


@router.put("/phases/{phase_id}/open")
async def set_open(
    data: OpenInput, db: SessionDep, phase: OwnedPhaseDep
) -> PhaseOutput:
    """Open a published phase to learners, or lock it again."""
    if phase.status != PhaseStatus.PUBLISHED:
        raise HTTPException(409, "Only a published phase can be opened")
    phase.is_open = data.is_open
    await db.commit()
    return await to_output(db, phase)


@router.delete("/phases/{phase_id}", status_code=204)
async def discard_phase(db: SessionDep, phase: OwnedPhaseDep) -> None:
    """Take a phase out of the course. Its files stay and can be used again."""
    if not await phases.archive_phase(db, phase):
        raise HTTPException(409, "The AI is planning this phase. Try again in a minute")
    await db.commit()


async def to_output(db: AsyncSession, phase: Phase) -> PhaseOutput:
    return PhaseOutput.model_validate(
        {
            "id": phase.id,
            "number": phase.number,
            "status": phase.status,
            "is_open": phase.is_open,
            "error": phase.error,
            "feedback": phase.feedback,
            "changes": phase.changes,
            "material_ids": [material.id for material in phase.materials],
            "units": await lessons.list_units(db, phase.id),
            "progress": await lessons.get_progress(db, phase.id),
            "claims": [
                {
                    "lesson_goal": lesson.goal,
                    "question": exercise.payload["text"],
                    "response": attempt.response["text"],
                    "accepted": exercise.answer["accepted"],
                }
                for attempt, exercise, lesson in await lessons.list_claims(db, phase.id)
            ],
        }
    )
