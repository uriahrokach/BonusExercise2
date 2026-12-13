"""Weekly challenges. One is written for a course the first time someone opens it
in a week, so that courses nobody visits cost nothing.

A ready challenge's problems are dicts with title, setup, solution, source_chunk_ids
and steps. Each step has type, payload, answer, explanation and hint.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic_ai.exceptions import AgentRunError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.challenge import ChallengeRequest, WriteChallenge, WrittenProblem
from app.agent.outline import Passage
from app.db.models import (
    Challenge,
    ChallengeEntry,
    ChallengeStatus,
    Chunk,
    Course,
    Lesson,
    User,
)
from app.domain.agent_runs import describe_failure, record_run
from app.domain.learning import list_published_lessons
from app.domain.social import find_week_start

MINUTES = 30
STEP_POINTS = 10
HINT_COST = 5
# Double the XP of a lesson's worth of points.
XP_PER_POINT = 2
UNITS_COVERED = 2
# With fewer good problems, a challenge is too short to be worth taking.
MIN_PROBLEMS = 3
TOO_FEW_PROBLEMS = "Too many problems failed their checks."

logger = logging.getLogger(__name__)


@dataclass
class Result:
    user: User
    entry: ChallengeEntry


def step_key(problem: int, step: int) -> str:
    return f"{problem}.{step}"


async def find_current(
    db: AsyncSession, course_id: UUID, now: datetime
) -> Challenge | None:
    return await db.scalar(
        select(Challenge).where(
            Challenge.course_id == course_id,
            Challenge.opens_at <= now,
            Challenge.closes_at > now,
        )
    )


async def find_previous(db: AsyncSession, challenge: Challenge) -> Challenge | None:
    return await db.scalar(
        select(Challenge)
        .where(
            Challenge.course_id == challenge.course_id,
            Challenge.closes_at <= challenge.opens_at,
            Challenge.status == ChallengeStatus.READY,
        )
        .order_by(Challenge.closes_at.desc())
        .limit(1)
    )


async def open_challenge(db: AsyncSession, course_id: UUID, zone: ZoneInfo) -> None:
    """Queue this week's challenge, from Sunday to Saturday in the given time zone."""
    week_start = find_week_start(datetime.now(zone).date())
    opens_at = datetime.combine(week_start, time(), zone)
    await db.execute(
        insert(Challenge)
        .values(
            course_id=course_id, opens_at=opens_at, closes_at=opens_at + timedelta(7)
        )
        # Someone else opened it at the same moment.
        .on_conflict_do_nothing()
    )


async def process_next_challenge(
    db: AsyncSession, write_challenge: WriteChallenge
) -> bool:
    """Write one waiting challenge. Returns False when none are waiting."""
    # Locked until the commit, so a challenge is picked up again if the worker dies.
    challenge = await db.scalar(
        select(Challenge)
        .where(Challenge.status == ChallengeStatus.WAITING)
        .order_by(Challenge.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if not challenge:
        return False

    try:
        result = await write_challenge(await build_request(db, challenge.course_id))
    except AgentRunError as failure:
        logger.exception("Could not write challenge %s", challenge.id)
        challenge.status = ChallengeStatus.FAILED
        challenge.error = describe_failure(failure)
    else:
        record_run(db, challenge.course_id, None, "challenge", result)
        good = [item for item in result.output.problems if item.flaw is None]
        if len(good) < MIN_PROBLEMS:
            challenge.status = ChallengeStatus.FAILED
            challenge.error = TOO_FEW_PROBLEMS
        else:
            challenge.title = result.output.title
            challenge.problems = [build_problem(item) for item in good]
            challenge.status = ChallengeStatus.READY
    await db.commit()
    return True


async def build_request(db: AsyncSession, course_id: UUID) -> ChallengeRequest:
    """About the last units of the course, which are the ones learned this week."""
    lessons = await list_published_lessons(db, course_id)
    units = list(dict.fromkeys(lesson.unit for lesson in lessons))[-UNITS_COVERED:]
    covered: list[Lesson] = [lesson for lesson in lessons if lesson.unit in units]
    chunk_ids = list(
        dict.fromkeys(
            chunk_id for lesson in covered for chunk_id in lesson.source_chunk_ids
        )
    )
    chunks = await db.scalars(select(Chunk).where(Chunk.id.in_(chunk_ids)))
    by_id = {chunk.id: chunk for chunk in chunks}
    course = await db.get_one(Course, course_id)
    return ChallengeRequest(
        course_title=course.title,
        language=course.language,
        instructions=course.instructions,
        unit_titles=[unit.title for unit in units],
        lesson_goals=[lesson.goal for lesson in covered],
        passages=[
            Passage(chunk_id=chunk.id, page=chunk.page, text=chunk.text)
            for chunk_id in chunk_ids
            if (chunk := by_id.get(chunk_id))
        ],
    )


def build_problem(problem: WrittenProblem) -> dict:
    steps = []
    for step in problem.steps:
        built = step.draft.build()
        steps.append(
            {
                "type": step.draft.type,
                "payload": built.payload,
                "answer": built.answer,
                "explanation": step.draft.explanation,
                "hint": step.hint,
            }
        )
    return {
        "title": problem.title,
        "setup": problem.setup,
        "solution": problem.solution,
        "source_chunk_ids": [str(chunk_id) for chunk_id in problem.source_chunk_ids],
        "steps": steps,
    }


def find_deadline(challenge: Challenge, entry: ChallengeEntry) -> datetime:
    return min(entry.started_at + timedelta(minutes=MINUTES), challenge.closes_at)


def find_next_step(challenge: Challenge, entry: ChallengeEntry, problem: int) -> int:
    """The first step of the problem not answered yet, or the step count if none."""
    steps = challenge.problems[problem]["steps"]
    return next(
        (
            number
            for number in range(len(steps))
            if "correct" not in entry.steps.get(step_key(problem, number), {})
        ),
        len(steps),
    )


def record_step(entry: ChallengeEntry, key: str, **values: bool) -> None:
    # Assigned anew, since changes inside a JSONB value aren't noticed.
    entry.steps = entry.steps | {key: entry.steps.get(key, {}) | values}


def finish_entry(challenge: Challenge, entry: ChallengeEntry, now: datetime) -> None:
    if entry.finished_at:
        return
    entry.finished_at = min(now, find_deadline(challenge, entry))
    entry.score = count_score(challenge, entry)
    entry.xp = entry.score * XP_PER_POINT


def finish_if_time_is_up(
    challenge: Challenge, entry: ChallengeEntry, now: datetime
) -> None:
    if now >= find_deadline(challenge, entry):
        finish_entry(challenge, entry, now)


def count_score(challenge: Challenge, entry: ChallengeEntry) -> int:
    """Out of 100, from the points of the steps answered right."""
    step_count = sum(len(problem["steps"]) for problem in challenge.problems)
    points = sum(
        STEP_POINTS - (HINT_COST if step.get("hint") else 0)
        for step in entry.steps.values()
        if step.get("correct")
    )
    return round(100 * points / (STEP_POINTS * step_count))


async def list_results(
    db: AsyncSession, challenge_id: UUID, users: list[User]
) -> list[Result]:
    """Finished entries of these users, best first, then fastest."""
    by_id = {user.id: user for user in users}
    entries = await db.scalars(
        select(ChallengeEntry).where(
            ChallengeEntry.challenge_id == challenge_id,
            ChallengeEntry.user_id.in_(list(by_id)),
            ChallengeEntry.finished_at.is_not(None),
        )
    )
    results = [Result(by_id[entry.user_id], entry) for entry in entries]
    return sorted(
        results, key=lambda item: (-item.entry.score, count_minutes(item.entry))
    )


def count_minutes(entry: ChallengeEntry) -> float:
    if not entry.finished_at:
        return MINUTES
    return (entry.finished_at - entry.started_at).total_seconds() / 60


async def finish_expired_entries(
    db: AsyncSession, challenge: Challenge, now: datetime
) -> None:
    """Those who left before their time was up get their score when it is."""
    entries = await db.scalars(
        select(ChallengeEntry).where(
            ChallengeEntry.challenge_id == challenge.id,
            ChallengeEntry.finished_at.is_(None),
        )
    )
    for entry in entries:
        finish_if_time_is_up(challenge, entry, now)
