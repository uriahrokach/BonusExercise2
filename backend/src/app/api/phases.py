from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.outline import Outline
from app.api.deps import CurrentUserDep, OwnerDep, get_membership, get_owner_membership
from app.db.models import Phase, PhaseStatus
from app.db.session import SessionDep
from app.domain import lessons, phases

# In any other status, the AI is working on the phase or learners are using it.
CHANGEABLE = (PhaseStatus.REVIEW, PhaseStatus.FAILED)

router = APIRouter(tags=["phases"])

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class PhaseInput(BaseModel):
    note: Note


class OutlineInput(BaseModel):
    note: Note
    outline: Outline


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
    note: str
    # Missing until the worker has written it.
    outline: Outline | None
    error: str | None
    progress: ProgressOutput


async def get_changeable_phase(
    phase_id: UUID, db: SessionDep, user: CurrentUserDep
) -> Phase:
    phase = await db.get(Phase, phase_id)
    if not phase:
        raise HTTPException(404, "Phase not found")
    await get_owner_membership(await get_membership(phase.course_id, db, user))
    # Checked before locking too, because the worker can hold its lock for minutes.
    if phase.status in CHANGEABLE:
        await db.refresh(phase, with_for_update=True)
    if phase.status not in CHANGEABLE:
        raise HTTPException(409, "This phase can't be changed now")
    return phase


ChangeablePhaseDep = Annotated[Phase, Depends(get_changeable_phase)]


async def get_phase_in_review(phase: ChangeablePhaseDep) -> Phase:
    if phase.status != PhaseStatus.REVIEW:
        raise HTTPException(409, "This phase is not waiting for review")
    return phase


ReviewPhaseDep = Annotated[Phase, Depends(get_phase_in_review)]


@router.get("/courses/{course_id}/phases")
async def get_phases(db: SessionDep, owner: OwnerDep) -> list[PhaseOutput]:
    found = await phases.list_phases(db, owner.course_id)
    return [await to_output(db, phase) for phase in found]


@router.post("/courses/{course_id}/phases", status_code=201)
async def start_phase(data: PhaseInput, db: SessionDep, owner: OwnerDep) -> PhaseOutput:
    existing = await phases.list_phases(db, owner.course_id)
    if any(phase.status != PhaseStatus.PUBLISHED for phase in existing):
        raise HTTPException(409, "Finish or discard the current phase first")
    materials = await phases.list_new_materials(db, owner.course_id)
    if not materials:
        raise HTTPException(409, "There is no new material")
    phase = await phases.start_phase(db, owner.course_id, data.note, materials)
    await db.commit()
    return await to_output(db, phase)


@router.put("/phases/{phase_id}/outline")
async def save_outline(
    data: OutlineInput, db: SessionDep, phase: ReviewPhaseDep
) -> PhaseOutput:
    # Otherwise an outline could pull in text from someone else's course.
    if not await phases.uses_only_own_passages(db, phase.id, data.outline):
        raise HTTPException(422, "The outline uses passages from outside this phase")
    phase.outline = data.outline.model_dump(mode="json")
    phase.note = data.note
    await db.commit()
    return await to_output(db, phase)


@router.post("/phases/{phase_id}/approve")
async def approve_phase(db: SessionDep, phase: ReviewPhaseDep) -> PhaseOutput:
    await lessons.start_building(db, phase)
    await db.commit()
    return await to_output(db, phase)


@router.post("/phases/{phase_id}/retry")
async def retry_phase(db: SessionDep, phase: ChangeablePhaseDep) -> PhaseOutput:
    if phase.status != PhaseStatus.FAILED:
        raise HTTPException(409, "This phase has not failed")
    await lessons.retry_phase(db, phase)
    await db.commit()
    return await to_output(db, phase)


@router.delete("/phases/{phase_id}", status_code=204)
async def discard_phase(db: SessionDep, phase: ChangeablePhaseDep) -> None:
    """Delete a phase. Its files stay and can go into the next one."""
    await db.delete(phase)
    await db.commit()


async def to_output(db: AsyncSession, phase: Phase) -> PhaseOutput:
    return PhaseOutput.model_validate(
        {
            "id": phase.id,
            "number": phase.number,
            "status": phase.status,
            "note": phase.note,
            "outline": phase.outline,
            "error": phase.error,
            "progress": await lessons.get_progress(db, phase.id),
        }
    )
