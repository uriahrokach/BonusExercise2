from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from itertools import groupby
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.db.models import (
    Attempt,
    ChallengeEntry,
    Chunk,
    Exercise,
    Lesson,
    LessonRun,
    Material,
    Phase,
    PhaseStatus,
    Unit,
    User,
)
from app.domain.mastery import record_results

FIRST_TRY_XP = 10
LATER_TRY_XP = 5
PERFECT_LESSON_XP = 20


@dataclass
class Stats:
    xp: int
    # Days in a row with a finished lesson.
    streak: int


async def list_published_lessons(db: AsyncSession, course_id: UUID) -> Sequence[Lesson]:
    """The course's lessons in the order they are learned."""
    lessons = await db.scalars(
        select(Lesson)
        .join(Lesson.unit)
        .join(Unit.phase)
        .where(Phase.course_id == course_id, Phase.status == PhaseStatus.PUBLISHED)
        .options(contains_eager(Lesson.unit).contains_eager(Unit.phase))
        .order_by(Phase.number, Unit.position, Lesson.position)
    )
    return lessons.all()


async def list_open_lessons(db: AsyncSession, course_id: UUID) -> list[Lesson]:
    """The lessons of phases that are open to learners."""
    lessons = await list_published_lessons(db, course_id)
    return [lesson for lesson in lessons if lesson.unit.phase.is_open]


async def find_finished_lesson_ids(db: AsyncSession, user_id: UUID) -> set[UUID]:
    """The lessons the user finished, and all later versions of them."""
    finished = (
        select(LessonRun.lesson_id)
        .where(
            LessonRun.user_id == user_id,
            LessonRun.lesson_id.is_not(None),
            LessonRun.finished_at.is_not(None),
        )
        .cte("finished", recursive=True)
    )
    finished = finished.union(
        select(Lesson.id).where(Lesson.previous_id == finished.c.lesson_id)
    )
    return set(await db.scalars(select(finished.c.lesson_id)))


def find_open_lesson_ids(
    lessons: Sequence[Lesson], finished_ids: Collection[UUID], sees_locked: bool
) -> set[UUID]:
    """The first unfinished lesson of each phase the user may play.

    Phases can be started in any order, but within one the lessons go in order.
    """
    open_ids = set()
    for phase, group in groupby(lessons, key=lambda lesson: lesson.unit.phase):
        if not (phase.is_open or sees_locked):
            continue
        next_lesson = next(
            (item for item in group if item.id not in finished_ids), None
        )
        if next_lesson:
            open_ids.add(next_lesson.id)
    return open_ids


async def count_exercises(
    db: AsyncSession, lesson_ids: Collection[UUID]
) -> dict[UUID, int]:
    rows = await db.execute(
        select(Exercise.lesson_id, func.count())
        .where(Exercise.lesson_id.in_(lesson_ids), Exercise.problem.is_(None))
        .group_by(Exercise.lesson_id)
    )
    return {lesson_id: count for lesson_id, count in rows}


async def find_published_lesson(db: AsyncSession, lesson_id: UUID) -> Lesson | None:
    return await db.scalar(
        select(Lesson)
        .join(Lesson.unit)
        .join(Unit.phase)
        .where(Lesson.id == lesson_id, Phase.status == PhaseStatus.PUBLISHED)
        .options(contains_eager(Lesson.unit).contains_eager(Unit.phase))
    )


async def list_exercises(db: AsyncSession, lesson_id: UUID) -> Sequence[Exercise]:
    """The exercises learners get, which are those that passed their checks."""
    exercises = await db.scalars(
        select(Exercise)
        .where(Exercise.lesson_id == lesson_id, Exercise.problem.is_(None))
        .order_by(Exercise.position)
    )
    return exercises.all()


async def list_sources(
    db: AsyncSession, chunk_ids: Collection[UUID]
) -> list[tuple[Chunk, Material]]:
    rows = await db.execute(
        select(Chunk, Material)
        .join(Material, Chunk.material_id == Material.id)
        .where(Chunk.id.in_(chunk_ids))
        .order_by(Material.week, Chunk.position)
    )
    return [(chunk, material) for chunk, material in rows]


async def list_first_attempts(db: AsyncSession, run_id: UUID) -> Sequence[Attempt]:
    attempts = await db.scalars(
        select(Attempt)
        .where(Attempt.run_id == run_id)
        .ext(distinct_on(Attempt.exercise_id))
        .order_by(Attempt.exercise_id, Attempt.created_at)
    )
    return attempts.all()


async def has_unsolved_exercises(db: AsyncSession, run: LessonRun) -> bool:
    solved_ids = select(Attempt.exercise_id).where(
        Attempt.run_id == run.id, Attempt.is_correct
    )
    in_run = (
        Exercise.id.in_(run.exercise_ids)
        if run.exercise_ids is not None
        else Exercise.lesson_id == run.lesson_id
    )
    unsolved = await db.scalar(
        select(Exercise.id)
        .where(in_run, Exercise.problem.is_(None), Exercise.id.not_in(solved_ids))
        .limit(1)
    )
    return unsolved is not None


async def finish_run(db: AsyncSession, run: LessonRun) -> None:
    # One at a time per user, so a lesson can't earn its XP twice.
    await db.execute(select(User.id).where(User.id == run.user_id).with_for_update())
    await db.refresh(run)
    if run.finished_at:
        return
    now = datetime.now(UTC)
    finished_ids = await find_finished_lesson_ids(db, run.user_id)
    if run.lesson_id and run.lesson_id not in finished_ids:
        attempts = await list_first_attempts(db, run.id)
        firsts = [attempt.is_correct for attempt in attempts]
        run.xp = count_xp(firsts)
        lesson = await find_published_lesson(db, run.lesson_id)
        if lesson:
            await record_results(
                db,
                run.user_id,
                lesson.unit.phase.course_id,
                dict.fromkeys(lesson.concept_tags, all(firsts)),
                now,
                # Reviews cost no AI calls, so a lesson can be reviewed straight away.
                due_now=True,
            )
    run.finished_at = now


def count_xp(first_tries: list[bool]) -> int:
    xp = sum(FIRST_TRY_XP if correct else LATER_TRY_XP for correct in first_tries)
    return xp + PERFECT_LESSON_XP if all(first_tries) else xp


async def get_stats(db: AsyncSession, user: User) -> Stats:
    rows = await db.execute(
        select(LessonRun.finished_at, LessonRun.xp).where(LessonRun.user_id == user.id)
    )
    zone = ZoneInfo(user.timezone)
    challenge_xp = await db.scalar(
        select(func.sum(ChallengeEntry.xp)).where(ChallengeEntry.user_id == user.id)
    )
    xp = challenge_xp or 0
    days = set()
    for finished_at, run_xp in rows:
        xp += run_xp
        if finished_at:
            days.add(finished_at.astimezone(zone).date())
    return Stats(xp=xp, streak=count_streak(days, datetime.now(zone).date()))


def count_streak(days: Collection[date], today: date) -> int:
    """Days in a row, up to today or, before today's lesson, up to yesterday."""
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak
