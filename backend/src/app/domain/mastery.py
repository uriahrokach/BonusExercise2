"""Leitner boxes: a concept tag answered right moves up a box and waits longer before
its next review, and a mistake sends it back to the first box."""

from collections.abc import Mapping
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Mastery

# Days to wait after reaching each box.
WAIT_DAYS = [1, 3, 7, 14, 30]


def find_next_box(box: int | None, all_right: bool) -> int:
    """box is None for a tag never reviewed, whose lesson was just finished."""
    if not all_right:
        return 1
    return 2 if box is None else min(box + 1, len(WAIT_DAYS))


async def list_mastery(
    db: AsyncSession, user_id: UUID, course_id: UUID
) -> dict[str, Mastery]:
    rows = await db.scalars(
        select(Mastery).where(
            Mastery.user_id == user_id, Mastery.course_id == course_id
        )
    )
    return {row.concept_tag: row for row in rows}


async def record_results(
    db: AsyncSession,
    user_id: UUID,
    course_id: UUID,
    results: Mapping[str, bool],
    now: datetime,
    due_now: bool = False,
) -> None:
    """results says for each tag whether all its exercises were right the first time.

    With due_now, the tags can be reviewed at once instead of after their wait.
    """
    rows = await list_mastery(db, user_id, course_id)
    for tag, all_right in results.items():
        row = rows.get(tag)
        box = find_next_box(row.box if row else None, all_right)
        due_at = now if due_now else now + timedelta(days=WAIT_DAYS[box - 1])
        if row:
            row.box = box
            row.due_at = due_at
        else:
            db.add(
                Mastery(
                    user_id=user_id,
                    course_id=course_id,
                    concept_tag=tag,
                    box=box,
                    due_at=due_at,
                )
            )
