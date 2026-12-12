from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUserDep, OwnerDep, get_membership, get_owner_membership
from app.db.models import LessonStatus, Phase, PhaseStatus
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


class ProgressOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lessons: int
    lessons_ready: int
    exercises_held_back: int
    cost_usd: float


class PhaseOutput(BaseModel):
    id: UUID
    number: int
    status: PhaseStatus
    error: str | None
    # Empty until the worker has planned the lessons.
    units: list[UnitOutput]
    progress: ProgressOutput


async def get_failed_phase(
    phase_id: UUID, db: SessionDep, user: CurrentUserDep
) -> Phase:
    """A phase that stopped. Others are being worked on or are already published."""
    phase = await db.get(Phase, phase_id)
    if not phase:
        raise HTTPException(404, "Phase not found")
    await get_owner_membership(await get_membership(phase.course_id, db, user))
    # Checked before locking too, because the worker can hold its lock for minutes.
    if phase.status == PhaseStatus.FAILED:
        await db.refresh(phase, with_for_update=True)
    if phase.status != PhaseStatus.FAILED:
        raise HTTPException(409, "This phase can't be changed now")
    return phase


FailedPhaseDep = Annotated[Phase, Depends(get_failed_phase)]


@router.get("/courses/{course_id}/phases")
async def get_phases(db: SessionDep, owner: OwnerDep) -> list[PhaseOutput]:
    found = await phases.list_phases(db, owner.course_id)
    return [await to_output(db, phase) for phase in found]


@router.post("/courses/{course_id}/phases", status_code=201)
async def start_phase(db: SessionDep, owner: OwnerDep) -> PhaseOutput:
    existing = await phases.list_phases(db, owner.course_id)
    if any(phase.status != PhaseStatus.PUBLISHED for phase in existing):
        raise HTTPException(409, "Finish or discard the current phase first")
    materials = await phases.list_new_materials(db, owner.course_id)
    if not materials:
        raise HTTPException(409, "There is no new material")
    phase = await phases.start_phase(db, owner.course_id, materials)
    await db.commit()
    return await to_output(db, phase)


@router.post("/phases/{phase_id}/retry")
async def retry_phase(db: SessionDep, phase: FailedPhaseDep) -> PhaseOutput:
    await lessons.retry_phase(db, phase)
    await db.commit()
    return await to_output(db, phase)


@router.delete("/phases/{phase_id}", status_code=204)
async def discard_phase(db: SessionDep, phase: FailedPhaseDep) -> None:
    """Delete a phase. Its files stay and can go into the next one."""
    await db.delete(phase)
    await db.commit()


async def to_output(db: AsyncSession, phase: Phase) -> PhaseOutput:
    return PhaseOutput.model_validate(
        {
            "id": phase.id,
            "number": phase.number,
            "status": phase.status,
            "error": phase.error,
            "units": await lessons.list_units(db, phase.id),
            "progress": await lessons.get_progress(db, phase.id),
        }
    )
