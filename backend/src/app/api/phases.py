from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.agent.outline import Outline
from app.api.deps import CurrentUserDep, OwnerDep, get_membership, get_owner_membership
from app.db.models import Phase, PhaseStatus
from app.db.session import SessionDep
from app.domain import phases

router = APIRouter(tags=["phases"])

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class PhaseInput(BaseModel):
    note: Note


class OutlineInput(BaseModel):
    note: Note
    outline: Outline


class PhaseOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    number: int
    status: PhaseStatus
    note: str
    # Missing until the worker has written it.
    outline: Outline | None


async def get_own_phase(phase_id: UUID, db: SessionDep, user: CurrentUserDep) -> Phase:
    # Locked so that approving and saving at the same moment can't overlap.
    phase = await db.get(Phase, phase_id, with_for_update=True)
    if not phase:
        raise HTTPException(404, "Phase not found")
    await get_owner_membership(await get_membership(phase.course_id, db, user))
    return phase


OwnPhaseDep = Annotated[Phase, Depends(get_own_phase)]


async def get_phase_in_review(phase: OwnPhaseDep) -> Phase:
    if phase.status != PhaseStatus.REVIEW:
        raise HTTPException(409, "This phase is not waiting for review")
    return phase


ReviewPhaseDep = Annotated[Phase, Depends(get_phase_in_review)]


@router.get("/courses/{course_id}/phases", response_model=list[PhaseOutput])
async def get_phases(db: SessionDep, owner: OwnerDep) -> list[Phase]:
    return list(await phases.list_phases(db, owner.course_id))


@router.post("/courses/{course_id}/phases", status_code=201, response_model=PhaseOutput)
async def start_phase(data: PhaseInput, db: SessionDep, owner: OwnerDep) -> Phase:
    existing = await phases.list_phases(db, owner.course_id)
    if any(phase.status != PhaseStatus.APPROVED for phase in existing):
        raise HTTPException(409, "Approve or discard the current draft first")
    materials = await phases.list_new_materials(db, owner.course_id)
    if not materials:
        raise HTTPException(409, "There is no new material")
    phase = await phases.start_phase(db, owner.course_id, data.note, materials)
    await db.commit()
    return phase


@router.put("/phases/{phase_id}/outline", response_model=PhaseOutput)
async def save_outline(
    data: OutlineInput, db: SessionDep, phase: ReviewPhaseDep
) -> Phase:
    # Otherwise an outline could pull in text from someone else's course.
    if not await phases.uses_only_own_passages(db, phase.id, data.outline):
        raise HTTPException(422, "The outline uses passages from outside this phase")
    phase.outline = data.outline.model_dump(mode="json")
    phase.note = data.note
    await db.commit()
    return phase


@router.post("/phases/{phase_id}/approve", response_model=PhaseOutput)
async def approve_phase(db: SessionDep, phase: ReviewPhaseDep) -> Phase:
    phase.status = PhaseStatus.APPROVED
    await db.commit()
    return phase


@router.delete("/phases/{phase_id}", status_code=204)
async def discard_phase(db: SessionDep, phase: OwnPhaseDep) -> None:
    """Delete a phase. Its files stay and can go into the next one."""
    await db.delete(phase)
    await db.commit()
