import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Course, Invite, Membership, Role

INVITE_LIFETIME = timedelta(days=7)


async def replace_invite(db: AsyncSession, course_id: UUID) -> Invite:
    """Create the course's invite link. Any earlier link stops working."""
    values = {
        "token": secrets.token_urlsafe(16),
        "expires_at": datetime.now(UTC) + INVITE_LIFETIME,
    }
    statement = (
        insert(Invite)
        .values(course_id=course_id, **values)
        .on_conflict_do_update(index_elements=[Invite.course_id], set_=values)
        .returning(Invite)
    )
    return (await db.scalars(statement)).one()


async def find_invite(db: AsyncSession, course_id: UUID) -> Invite | None:
    return await db.scalar(
        select(Invite).where(
            Invite.course_id == course_id, Invite.expires_at > datetime.now(UTC)
        )
    )


async def cancel_invite(db: AsyncSession, course_id: UUID) -> None:
    await db.execute(delete(Invite).where(Invite.course_id == course_id))


async def find_invited_course(db: AsyncSession, token: str) -> Course | None:
    return await db.scalar(
        select(Course)
        .join(Invite, Invite.course_id == Course.id)
        .where(Invite.token == token, Invite.expires_at > datetime.now(UTC))
    )


async def join_course(db: AsyncSession, course_id: UUID, user_id: UUID) -> None:
    # Opening the link again must not change an existing member's role.
    await db.execute(
        insert(Membership)
        .values(course_id=course_id, user_id=user_id, role=Role.LEARNER)
        .on_conflict_do_nothing()
    )
