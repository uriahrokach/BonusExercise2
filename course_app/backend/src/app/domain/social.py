from dataclasses import dataclass
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Attempt,
    Challenge,
    ChallengeEntry,
    Friendship,
    FriendshipStatus,
    Lesson,
    LessonRun,
    Membership,
    Phase,
    Unit,
    User,
    Visibility,
)

FEED_DAYS = 14
FEED_LENGTH = 30


@dataclass
class Standing:
    user: User
    xp: int


@dataclass
class Activity:
    user: User
    lesson_goal: str
    unit_title: str
    is_perfect: bool
    finished_at: datetime
    # Set for a finished weekly challenge, whose title is then in lesson_goal.
    challenge_score: int | None = None


async def find_friendship(db: AsyncSession, a: UUID, b: UUID) -> Friendship | None:
    return await db.scalar(
        select(Friendship).where(
            or_(
                and_(Friendship.user_id == a, Friendship.other_id == b),
                and_(Friendship.user_id == b, Friendship.other_id == a),
            )
        )
    )


async def list_friendships(db: AsyncSession, user_id: UUID) -> list[Friendship]:
    rows = await db.scalars(
        select(Friendship).where(
            or_(Friendship.user_id == user_id, Friendship.other_id == user_id)
        )
    )
    return list(rows)


def other_side(friendship: Friendship, user_id: UUID) -> UUID:
    return friendship.other_id if friendship.user_id == user_id else friendship.user_id


async def share_a_course(db: AsyncSession, a: UUID, b: UUID) -> bool:
    theirs = select(Membership.course_id).where(Membership.user_id == b)
    return bool(
        await db.scalar(
            select(
                exists().where(
                    Membership.user_id == a, Membership.course_id.in_(theirs)
                )
            )
        )
    )


async def count_recent_requests(db: AsyncSession, user_id: UUID) -> int:
    day_ago = datetime.now().astimezone() - timedelta(days=1)
    count = await db.scalar(
        select(func.count())
        .select_from(Friendship)
        .where(Friendship.user_id == user_id, Friendship.created_at > day_ago)
    )
    return count or 0


async def find_visible_members(
    db: AsyncSession, course_id: UUID, viewer_id: UUID
) -> tuple[list[User], int]:
    """The members whose progress the viewer may see, and how many are hidden."""
    friendships = await list_friendships(db, viewer_id)
    friends = {
        other_side(friendship, viewer_id)
        for friendship in friendships
        if friendship.status == FriendshipStatus.ACCEPTED
    }
    blocked = {
        other_side(friendship, viewer_id)
        for friendship in friendships
        if friendship.status == FriendshipStatus.BLOCKED
    }
    rows = await db.execute(
        select(User, Membership.visibility)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.course_id == course_id)
    )
    visible = []
    hidden = 0
    for user, visibility in rows:
        if user.id == viewer_id or (
            user.id not in blocked
            and (
                visibility == Visibility.COURSE
                or (visibility == Visibility.FRIENDS and user.id in friends)
            )
        ):
            visible.append(user)
        else:
            hidden += 1
    return visible, hidden


def find_week_start(today: date) -> date:
    """The Sunday that starts the week, as weeks start in Israel."""
    return today - timedelta(days=(today.weekday() + 1) % 7)


async def rank_week(
    db: AsyncSession, course_id: UUID, users: list[User], since: datetime
) -> list[Standing]:
    rows = await db.execute(
        select(LessonRun.user_id, func.sum(LessonRun.xp))
        # Outer joins, since a review has a course but no lesson.
        .outerjoin(Lesson, Lesson.id == LessonRun.lesson_id)
        .outerjoin(Unit, Unit.id == Lesson.unit_id)
        .outerjoin(Phase, Phase.id == Unit.phase_id)
        .where(
            or_(Phase.course_id == course_id, LessonRun.course_id == course_id),
            LessonRun.finished_at >= since,
            LessonRun.user_id.in_([user.id for user in users]),
        )
        .group_by(LessonRun.user_id)
    )
    xp = {user_id: total for user_id, total in rows}
    challenge_rows = await db.execute(
        select(ChallengeEntry.user_id, ChallengeEntry.xp)
        .join(Challenge)
        .where(
            Challenge.course_id == course_id,
            ChallengeEntry.finished_at >= since,
            ChallengeEntry.user_id.in_([user.id for user in users]),
        )
    )
    for user_id, entry_xp in challenge_rows:
        xp[user_id] = xp.get(user_id, 0) + entry_xp
    standings = [Standing(user, xp.get(user.id, 0)) for user in users]
    return sorted(standings, key=lambda item: (-item.xp, item.user.display_name))


async def list_activity(
    db: AsyncSession, course_id: UUID, users: list[User]
) -> list[Activity]:
    """Lessons finished for the first time, which are the runs that earned XP."""
    since = datetime.now(ZoneInfo("UTC")) - timedelta(days=FEED_DAYS)
    has_mistake = exists().where(
        Attempt.run_id == LessonRun.id, Attempt.is_correct.is_(False)
    )
    by_id = {user.id: user for user in users}
    rows = await db.execute(
        select(LessonRun, Lesson.goal, Unit.title, ~has_mistake)
        .select_from(LessonRun)
        .join(Lesson, Lesson.id == LessonRun.lesson_id)
        .join(Unit, Unit.id == Lesson.unit_id)
        .join(Phase, Phase.id == Unit.phase_id)
        .where(
            Phase.course_id == course_id,
            LessonRun.xp > 0,
            LessonRun.finished_at >= since,
            LessonRun.user_id.in_(list(by_id)),
        )
        .order_by(LessonRun.finished_at.desc())
        .limit(FEED_LENGTH)
    )
    lessons = [
        Activity(by_id[run.user_id], goal, unit_title, is_perfect, run.finished_at)
        for run, goal, unit_title, is_perfect in rows
        if run.finished_at
    ]
    entries = await db.execute(
        select(ChallengeEntry, Challenge.title)
        .join(Challenge)
        .where(
            Challenge.course_id == course_id,
            ChallengeEntry.finished_at >= since,
            ChallengeEntry.user_id.in_(list(by_id)),
        )
    )
    challenges = [
        Activity(
            by_id[entry.user_id],
            title or "",
            "",
            entry.score == 100,
            entry.finished_at,
            entry.score,
        )
        for entry, title in entries
        if entry.finished_at
    ]
    activity = sorted(lessons + challenges, key=lambda item: item.finished_at)
    return activity[::-1][:FEED_LENGTH]
