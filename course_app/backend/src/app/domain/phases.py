import logging
from collections.abc import Collection, Sequence
from itertools import groupby
from uuid import UUID

from pydantic_ai.exceptions import AgentRunError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agent.outline import (
    OutlineRequest,
    Passage,
    ProposeOutline,
    SourceMaterial,
)
from app.db.models import (
    Chunk,
    Course,
    Material,
    MaterialStatus,
    Phase,
    PhaseStatus,
    phase_materials,
)
from app.domain.agent_runs import describe_failure, record_run
from app.domain.lessons import list_current_lessons, start_building

logger = logging.getLogger(__name__)


async def list_phases(db: AsyncSession, course_id: UUID) -> Sequence[Phase]:
    """The phases of the course now, including one that is still being built."""
    phases = await db.scalars(
        select(Phase)
        .where(Phase.course_id == course_id, Phase.status != PhaseStatus.ARCHIVED)
        .options(selectinload(Phase.materials))
        .order_by(Phase.number, Phase.created_at)
    )
    return phases.all()


async def list_ready_materials(
    db: AsyncSession, course_id: UUID, material_ids: Collection[UUID]
) -> list[Material]:
    materials = await db.scalars(
        select(Material).where(
            Material.course_id == course_id,
            Material.status == MaterialStatus.READY,
            Material.id.in_(material_ids),
        )
    )
    return list(materials)


async def archive_phase(db: AsyncSession, phase: Phase) -> bool:
    """Take a phase out of the course. Returns False while the AI is planning it."""
    # The worker holds this lock for as long as the planning takes.
    unlocked = await db.scalar(
        select(Phase).where(Phase.id == phase.id).with_for_update(skip_locked=True)
    )
    if not unlocked:
        return False
    phase.status = PhaseStatus.ARCHIVED
    return True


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
        record_run(db, phase.course_id, phase.id, "outline", result)
        await start_building(db, phase, result.output)
    await db.commit()
    return True


async def build_request(db: AsyncSession, phase: Phase) -> OutlineRequest:
    course = await db.get_one(Course, phase.course_id)
    used_ids = select(phase_materials.c.material_id).where(
        phase_materials.c.phase_id == phase.id
    )
    rows = await db.execute(
        select(Material, Chunk)
        .join(Chunk, Chunk.material_id == Material.id)
        .where(Material.id.in_(used_ids))
        .order_by(Material.week, Material.created_at, Material.id, Chunk.position)
    )
    return OutlineRequest(
        course_title=course.title,
        language=course.language,
        instructions=course.instructions,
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
        feedback=phase.feedback,
        current_lessons=await list_current_lessons(db, phase) if phase.feedback else [],
    )
