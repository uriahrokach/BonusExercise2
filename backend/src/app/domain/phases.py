import logging
from collections.abc import Sequence
from itertools import groupby
from uuid import UUID

from pydantic_ai.exceptions import AgentRunError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.outline import (
    Outline,
    OutlineRequest,
    Passage,
    ProposeOutline,
    SourceMaterial,
)
from app.db.models import Chunk, Course, Material, MaterialStatus, Phase, PhaseStatus
from app.domain.agent_runs import describe_failure, record_run

logger = logging.getLogger(__name__)


async def list_phases(db: AsyncSession, course_id: UUID) -> Sequence[Phase]:
    phases = await db.scalars(
        select(Phase).where(Phase.course_id == course_id).order_by(Phase.number)
    )
    return phases.all()


async def list_new_materials(db: AsyncSession, course_id: UUID) -> Sequence[Material]:
    """Files that were read successfully and aren't part of a phase yet."""
    materials = await db.scalars(
        select(Material).where(
            Material.course_id == course_id,
            Material.status == MaterialStatus.READY,
            Material.phase_id.is_(None),
        )
    )
    return materials.all()


async def start_phase(
    db: AsyncSession, course_id: UUID, note: str, materials: Sequence[Material]
) -> Phase:
    last_number = await db.scalar(
        select(func.max(Phase.number)).where(Phase.course_id == course_id)
    )
    phase = Phase(course_id=course_id, number=(last_number or 0) + 1, note=note)
    db.add(phase)
    await db.flush()
    for material in materials:
        material.phase_id = phase.id
    return phase


async def uses_only_own_passages(
    db: AsyncSession, phase_id: UUID, outline: Outline
) -> bool:
    own_ids = await db.scalars(
        select(Chunk.id).join(Material).where(Material.phase_id == phase_id)
    )
    used_ids = {
        chunk_id
        for unit in outline.units
        for lesson in unit.lessons
        for chunk_id in lesson.source_chunk_ids
    }
    return used_ids <= set(own_ids)


async def process_next_phase(db: AsyncSession, propose_outline: ProposeOutline) -> bool:
    """Outline one waiting phase. Returns False when none are waiting."""
    # Locked until the commit, so a phase is picked up again if the worker dies.
    phase = await db.scalar(
        select(Phase)
        .where(Phase.status == PhaseStatus.DRAFTING)
        .order_by(Phase.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if not phase:
        return False

    try:
        result = await propose_outline(await build_request(db, phase))
    except AgentRunError as error:
        logger.exception("Could not outline phase %s", phase.id)
        phase.status = PhaseStatus.FAILED
        phase.error = describe_failure(error)
    else:
        record_run(db, phase, "outline", result)
        phase.outline = result.output.model_dump(mode="json")
        phase.status = PhaseStatus.REVIEW
    await db.commit()
    return True


async def build_request(db: AsyncSession, phase: Phase) -> OutlineRequest:
    course = await db.get_one(Course, phase.course_id)
    rows = await db.execute(
        select(Material, Chunk)
        .join(Chunk, Chunk.material_id == Material.id)
        .where(Material.phase_id == phase.id)
        .order_by(Material.week, Material.created_at, Material.id, Chunk.position)
    )
    return OutlineRequest(
        course_title=course.title,
        language=course.language,
        note=phase.note,
        materials=[
            SourceMaterial(
                filename=material.filename,
                kind=material.kind,
                week=material.week,
                passages=[
                    Passage(chunk_id=chunk.id, page=chunk.page, text=chunk.text)
                    for _, chunk in pairs
                ],
            )
            for material, pairs in groupby(rows, key=lambda pair: pair[0])
        ],
    )
