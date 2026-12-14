"""Spaced review of finished lessons, built from exercises that are already written.

Mastery is kept per concept tag. Learners see it per lesson, the lowest box and the
earliest due date of its tags, since a lesson's exercises are reviewed together.
"""

import random
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from itertools import groupby
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Attempt, Exercise, Lesson, LessonRun, User
from app.domain import learning
from app.domain.mastery import list_mastery, record_results

MAX_EXERCISES = 8
PER_LESSON = 3
RIGHT_FIRST_TIME_XP = 5
FINISH_XP = 10


@dataclass
class Idea:
    """A finished lesson, as review shows it."""

    lesson: Lesson
    box: int
    # Missing when a tag of it was never reviewed, which makes it due now.
    due_at: datetime | None

    def is_due(self, until: datetime) -> bool:
        return self.due_at is None or self.due_at < until


@dataclass
class Move:
    lesson: Lesson
    box_before: int
    box_after: int
    due_at: datetime


@dataclass
class Result:
    moves: list[Move]
    # Practice of lessons that weren't due, which earns no XP.
    is_practice: bool


async def list_ideas(db: AsyncSession, user_id: UUID, course_id: UUID) -> list[Idea]:
    lessons = await learning.list_published_lessons(db, course_id)
    finished_ids = await learning.find_finished_lesson_ids(db, user_id)
    rows = await list_mastery(db, user_id, course_id)
    ideas = []
    for lesson in lessons:
        if lesson.id not in finished_ids:
            continue
        tags = [rows.get(tag) for tag in lesson.concept_tags]
        known = [row for row in tags if row]
        if known and len(known) == len(tags):
            box = min(row.box for row in known)
            ideas.append(Idea(lesson, box, min(row.due_at for row in known)))
        else:
            ideas.append(Idea(lesson, box=1, due_at=None))
    return ideas


def find_end_of_today(user: User) -> datetime:
    """Anything due today is due now, so a review can be done at any time of day."""
    zone = ZoneInfo(user.timezone)
    tomorrow = datetime.now(zone).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time(), zone)


def sort_due(ideas: list[Idea], until: datetime) -> list[Idea]:
    """The due ideas, most overdue first."""
    due = [idea for idea in ideas if idea.is_due(until)]
    return sorted(due, key=lambda idea: idea.due_at or datetime.min.replace(tzinfo=UTC))


def sort_weakest(ideas: list[Idea]) -> list[Idea]:
    """For practice when nothing is due: lowest boxes first, then soonest due."""
    far = datetime.max.replace(tzinfo=UTC)
    return sorted(ideas, key=lambda idea: (idea.box, idea.due_at or far))


def count_planned(due: list[Idea], counts: dict[UUID, int]) -> int:
    """How many exercises a review of these ideas has."""
    total = sum(min(PER_LESSON, counts.get(idea.lesson.id, 0)) for idea in due)
    return min(MAX_EXERCISES, total)


async def pick_exercises(
    db: AsyncSession, user_id: UUID, due: list[Idea]
) -> list[Exercise]:
    """A few exercises of each due lesson, those missed before first."""
    missed = await find_missed_ids(db, user_id)
    picked: list[Exercise] = []
    for idea in due:
        exercises = list(await learning.list_exercises(db, idea.lesson.id))
        random.shuffle(exercises)
        exercises.sort(key=lambda exercise: exercise.id not in missed)
        picked += exercises[: min(PER_LESSON, MAX_EXERCISES - len(picked))]
    return picked


async def find_missed_ids(db: AsyncSession, user_id: UUID) -> set[UUID]:
    rows = await db.scalars(
        select(Attempt.exercise_id)
        .join(LessonRun)
        .where(LessonRun.user_id == user_id, Attempt.is_correct.is_(False))
    )
    return set(rows)


async def finish_review(
    db: AsyncSession, run: LessonRun, until: datetime
) -> Result | None:
    """Award its XP and move each lesson's tags up or back to the first box.

    Lessons due before until were due. In practice of lessons that weren't, only a
    mistake moves a lesson, so practising early can't skip the wait.
    """
    # One at a time per user, so a review can't earn its XP twice.
    await db.execute(select(User.id).where(User.id == run.user_id).with_for_update())
    await db.refresh(run)
    if run.finished_at or run.course_id is None:
        return None
    now = datetime.now(UTC)
    firsts = await learning.list_first_attempts(db, run.id)
    right = {attempt.exercise_id: attempt.is_correct for attempt in firsts}
    run.finished_at = now

    exercises = await db.scalars(
        select(Exercise).where(Exercise.id.in_(run.exercise_ids or []))
    )
    by_lesson = groupby(
        sorted(exercises, key=lambda item: str(item.lesson_id)),
        key=lambda item: item.lesson_id,
    )
    lesson_results = {
        lesson_id: all(right.get(item.id, False) for item in group)
        for lesson_id, group in by_lesson
    }
    before = {
        idea.lesson.id: idea
        for idea in await list_ideas(db, run.user_id, run.course_id)
    }
    # In course order, as the Review tab lists them.
    reviewed = [idea for idea in before.values() if idea.lesson.id in lesson_results]
    is_practice = not any(idea.is_due(until) for idea in reviewed)
    if not is_practice:
        run.xp = RIGHT_FIRST_TIME_XP * sum(right.values()) + FINISH_XP
    await record_results(
        db,
        run.user_id,
        run.course_id,
        {
            tag: lesson_results[idea.lesson.id]
            for idea in reviewed
            if not (is_practice and lesson_results[idea.lesson.id])
            for tag in idea.lesson.concept_tags
        },
        now,
    )
    await db.flush()
    after = {
        idea.lesson.id: idea
        for idea in await list_ideas(db, run.user_id, run.course_id)
    }
    moves = [
        Move(
            idea.lesson,
            idea.box,
            after[idea.lesson.id].box,
            after[idea.lesson.id].due_at or now,
        )
        for idea in reviewed
    ]
    return Result(moves, is_practice)
