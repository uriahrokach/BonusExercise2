from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import Course, Membership, Role, User


async def create_course(
    db: AsyncSession, owner: User, title: str, language: str, instructions: str
) -> Membership:
    membership = Membership(
        course=Course(title=title, language=language, instructions=instructions),
        user=owner,
        role=Role.OWNER,
    )
    db.add(membership)
    await db.flush()
    return membership


async def list_memberships(db: AsyncSession, user_id: UUID) -> Sequence[Membership]:
    """The user's courses, most recently joined first."""
    memberships = await db.scalars(
        select(Membership)
        .where(Membership.user_id == user_id)
        .options(joinedload(Membership.course))
        .order_by(Membership.joined_at.desc())
    )
    return memberships.all()


async def find_membership(
    db: AsyncSession, course_id: UUID, user_id: UUID
) -> Membership | None:
    return await db.scalar(
        select(Membership)
        .where(Membership.course_id == course_id, Membership.user_id == user_id)
        .options(joinedload(Membership.course), joinedload(Membership.user))
    )


async def list_members(db: AsyncSession, course_id: UUID) -> Sequence[Membership]:
    members = await db.scalars(
        select(Membership)
        .where(Membership.course_id == course_id)
        .options(joinedload(Membership.user))
        .order_by(Membership.joined_at)
    )
    return members.all()
