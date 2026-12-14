import asyncio
import logging
from collections.abc import Callable, Collection, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Chunk,
    Material,
    MaterialStatus,
    Phase,
    PhaseStatus,
    phase_materials,
)
from app.domain.chunking import split_text
from app.domain.extraction import Section, extract_sections
from app.storage import Storage

UNREADABLE = "Couldn't read this file. It may be damaged or password-protected."
NO_TEXT = "No text found. Scanned pages and photos aren't supported yet."

logger = logging.getLogger(__name__)


async def list_materials(db: AsyncSession, course_id: UUID) -> Sequence[Material]:
    materials = await db.scalars(
        select(Material)
        .where(Material.course_id == course_id)
        .order_by(Material.week, Material.created_at)
    )
    return materials.all()


async def find_phase_numbers(
    db: AsyncSession, material_ids: Collection[UUID]
) -> dict[UUID, int]:
    """The phase each file is used in. Files that aren't in use are left out."""
    rows = await db.execute(
        select(phase_materials.c.material_id, Phase.number)
        .join(Phase, Phase.id == phase_materials.c.phase_id)
        .where(
            phase_materials.c.material_id.in_(material_ids),
            Phase.status != PhaseStatus.ARCHIVED,
        )
    )
    return {material_id: number for material_id, number in rows}


async def process_next_material(
    db: AsyncSession, storage: Storage, embed: Callable[[str], list[float]]
) -> bool:
    """Extract and embed one waiting material. Returns False when none are waiting."""
    # The row stays locked until the commit. If the worker dies, the lock goes with
    # it and the material is picked up again.
    material = await db.scalar(
        select(Material)
        .where(Material.status == MaterialStatus.PROCESSING)
        .order_by(Material.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if not material:
        return False

    content = await asyncio.to_thread(storage.read, material.storage_key)
    try:
        sections = await asyncio.to_thread(extract_sections, material.filename, content)
    # The parsers raise many different errors for a damaged file.
    except Exception:
        logger.exception("Could not extract material %s", material.id)
        mark_failed(material, UNREADABLE)
    else:
        chunks = await asyncio.to_thread(build_chunks, material.id, sections, embed)
        if chunks:
            db.add_all(chunks)
            material.status = MaterialStatus.READY
        else:
            mark_failed(material, NO_TEXT)
    await db.commit()
    return True


def build_chunks(
    material_id: UUID, sections: list[Section], embed: Callable[[str], list[float]]
) -> list[Chunk]:
    passages = [
        (section.page, text)
        for section in sections
        for text in split_text(section.text)
    ]
    return [
        Chunk(
            material_id=material_id,
            position=position,
            page=page,
            text=text,
            embedding=embed(text),
        )
        for position, (page, text) in enumerate(passages)
    ]


def mark_failed(material: Material, error: str) -> None:
    material.status = MaterialStatus.FAILED
    material.error = error
