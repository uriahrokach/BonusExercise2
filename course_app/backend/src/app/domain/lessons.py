import logging
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from pydantic_ai.exceptions import AgentRunError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from app.agent.lesson import LessonRequest, WriteLesson, WrittenLesson
from app.agent.outline import CurrentLesson, KeptLesson, Outline, Passage
from app.db.models import (
    AgentRun,
    Attempt,
    Chunk,
    Claim,
    Course,
    Exercise,
    Lesson,
    LessonStatus,
    Phase,
    PhaseStatus,
    Unit,
)
from app.domain.agent_runs import describe_failure, record_run
from app.domain.learning import list_exercises

# With fewer good exercises, a lesson is too short to be worth publishing.
MIN_EXERCISES = 4
TOO_FEW_EXERCISES = "Too many exercises in a lesson failed their checks."

logger = logging.getLogger(__name__)


@dataclass
class StepTokens:
    """The tokens of all calls of one step, such as every writer call in a phase."""

    step: str
    calls: int = 0
    input_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0


@dataclass
class Progress:
    lessons: int
    lessons_ready: int
    exercises_held_back: int
    cost_usd: float
    tokens: list[StepTokens]


async def start_building(db: AsyncSession, phase: Phase, outline: Outline) -> None:
    """Turn an outline into lessons that wait to be written."""
    for unit_position, unit_plan in enumerate(outline.units):
        unit = Unit(phase_id=phase.id, position=unit_position, title=unit_plan.title)
        db.add(unit)
        await db.flush()
        for position, plan in enumerate(unit_plan.lessons):
            if isinstance(plan, KeptLesson):
                await copy_lesson(db, plan.lesson_id, unit, position)
            else:
                db.add(Lesson(unit_id=unit.id, position=position, **plan.model_dump()))
    phase.changes = outline.changes
    phase.status = PhaseStatus.BUILDING
    # There is nothing to write when the feedback only moved or removed lessons.
    await finish_phase_if_done(db, phase)


async def copy_lesson(
    db: AsyncSession, lesson_id: UUID, unit: Unit, position: int
) -> None:
    """Copied, because the published phase it comes from never changes."""
    lesson = await db.get_one(Lesson, lesson_id)
    copy = Lesson(
        unit_id=unit.id,
        position=position,
        goal=lesson.goal,
        concept_tags=lesson.concept_tags,
        source_chunk_ids=lesson.source_chunk_ids,
        status=LessonStatus.READY,
        concept_card=lesson.concept_card,
        previous_id=lesson.id,
    )
    db.add(copy)
    await db.flush()
    exercises = await db.scalars(
        select(Exercise).where(Exercise.lesson_id == lesson.id)
    )
    db.add_all(
        Exercise(
            lesson_id=copy.id,
            position=exercise.position,
            type=exercise.type,
            payload=exercise.payload,
            answer=exercise.answer,
            explanation=exercise.explanation,
            source_chunk_ids=exercise.source_chunk_ids,
            problem=exercise.problem,
        )
        for exercise in exercises
    )


async def retry_phase(db: AsyncSession, phase: Phase) -> None:
    """Queue only the work that failed, so finished lessons aren't paid for twice."""
    phase.error = None
    unit_ids = select(Unit.id).where(Unit.phase_id == phase.id)
    retried = await db.execute(
        update(Lesson)
        .where(Lesson.unit_id.in_(unit_ids), Lesson.status == LessonStatus.FAILED)
        .values(status=LessonStatus.WAITING)
        .returning(Lesson.id)
    )
    phase.status = PhaseStatus.BUILDING if retried.all() else PhaseStatus.DRAFTING


async def list_units(db: AsyncSession, phase_id: UUID) -> Sequence[Unit]:
    units = await db.scalars(
        select(Unit)
        .where(Unit.phase_id == phase_id)
        .options(selectinload(Unit.lessons))
        .order_by(Unit.position)
    )
    return units.all()


async def list_claims(
    db: AsyncSession, phase_id: UUID
) -> list[tuple[Attempt, Exercise, Lesson]]:
    rows = await db.execute(
        select(Attempt, Exercise, Lesson)
        .join(Claim, Claim.attempt_id == Attempt.id)
        .join(Exercise, Exercise.id == Attempt.exercise_id)
        .join(Lesson, Lesson.id == Exercise.lesson_id)
        .join(Unit)
        .where(Unit.phase_id == phase_id)
        .order_by(Unit.position, Lesson.position, Exercise.position, Claim.created_at)
    )
    return [(attempt, exercise, lesson) for attempt, exercise, lesson in rows]


async def get_progress(db: AsyncSession, phase_id: UUID) -> Progress:
    statuses = (
        await db.scalars(
            select(Lesson.status).join(Unit).where(Unit.phase_id == phase_id)
        )
    ).all()
    held_back = await db.scalar(
        select(func.count())
        .select_from(Exercise)
        .join(Lesson)
        .join(Unit)
        .where(Unit.phase_id == phase_id, Exercise.problem.is_not(None))
    )
    runs = (
        await db.scalars(
            select(AgentRun)
            .where(AgentRun.phase_id == phase_id)
            .order_by(AgentRun.created_at)
        )
    ).all()
    known_costs = [run.cost_usd for run in runs if run.cost_usd is not None]
    return Progress(
        lessons=len(statuses),
        lessons_ready=statuses.count(LessonStatus.READY),
        exercises_held_back=held_back or 0,
        cost_usd=float(sum(known_costs)),
        tokens=add_tokens([call for run in runs for call in run.calls]),
    )


def add_tokens(calls: list[dict]) -> list[StepTokens]:
    steps: dict[str, StepTokens] = {}
    for call in calls:
        total = steps.setdefault(call["step"], StepTokens(call["step"]))
        total.calls += 1
        total.input_tokens += call["input_tokens"]
        total.cache_read_tokens += call["cache_read_tokens"]
        total.cache_write_tokens += call["cache_write_tokens"]
        total.output_tokens += call["output_tokens"]
    return list(steps.values())


async def process_next_lesson(db: AsyncSession, write_lesson: WriteLesson) -> bool:
    """Write one waiting lesson. Returns False when none are waiting."""
    # Locked until the commit, so a lesson is picked up again if the worker dies.
    lesson = await db.scalar(
        select(Lesson)
        .join(Lesson.unit)
        .join(Unit.phase)
        .options(contains_eager(Lesson.unit).contains_eager(Unit.phase))
        .where(
            Lesson.status == LessonStatus.WAITING,
            Phase.status == PhaseStatus.BUILDING,
        )
        .order_by(Phase.created_at, Unit.position, Lesson.position)
        .limit(1)
        .with_for_update(skip_locked=True, of=Lesson)
    )
    if not lesson:
        return False

    phase = lesson.unit.phase
    error = None
    try:
        result = await write_lesson(await build_request(db, lesson))
    except AgentRunError as failure:
        logger.exception("Could not write lesson %s", lesson.id)
        error = describe_failure(failure)
    else:
        record_run(db, phase.course_id, phase.id, "lesson", result)
        if count_good_exercises(result.output) < MIN_EXERCISES:
            error = TOO_FEW_EXERCISES
        else:
            save_lesson(db, lesson, result.output)
    if error:
        lesson.status = LessonStatus.FAILED

    # Locked so that two workers can't both miss that theirs was the last lesson.
    await db.refresh(phase, with_for_update=True)
    # The owner may have discarded it in the meantime.
    if phase.status == PhaseStatus.BUILDING:
        phase.error = error or phase.error
        await finish_phase_if_done(db, phase)
    await db.commit()
    return True


async def list_current_lessons(db: AsyncSession, phase: Phase) -> list[CurrentLesson]:
    """The published lessons that this phase will replace."""
    lessons = await db.scalars(
        select(Lesson)
        .join(Lesson.unit)
        .join(Unit.phase)
        .where(
            Phase.course_id == phase.course_id,
            Phase.number == phase.number,
            Phase.status == PhaseStatus.PUBLISHED,
        )
        .options(contains_eager(Lesson.unit))
        .order_by(Unit.position, Lesson.position)
    )
    return [await describe_lesson(db, lesson) for lesson in lessons.all()]


async def describe_lesson(db: AsyncSession, lesson: Lesson) -> CurrentLesson:
    return CurrentLesson(
        id=lesson.id,
        unit_title=lesson.unit.title,
        goal=lesson.goal,
        concept_card=lesson.concept_card or "",
        exercises=[
            {
                "type": exercise.type,
                "content": exercise.payload,
                "answer": exercise.answer,
                "explanation": exercise.explanation,
            }
            for exercise in await list_exercises(db, lesson.id)
        ],
    )


async def build_request(db: AsyncSession, lesson: Lesson) -> LessonRequest:
    phase = lesson.unit.phase
    previous = await db.scalar(
        select(Lesson)
        .where(Lesson.id == lesson.previous_id)
        .options(selectinload(Lesson.unit))
    )
    course = await db.get_one(Course, phase.course_id)
    chunks = await db.scalars(
        select(Chunk).where(Chunk.id.in_(lesson.source_chunk_ids))
    )
    by_id = {chunk.id: chunk for chunk in chunks}
    return LessonRequest(
        course_title=course.title,
        language=course.language,
        instructions=course.instructions,
        unit_title=lesson.unit.title,
        goal=lesson.goal,
        passages=[
            Passage(
                chunk_id=chunk_id, page=by_id[chunk_id].page, text=by_id[chunk_id].text
            )
            for chunk_id in lesson.source_chunk_ids
        ],
        notes=lesson.notes,
        previous=await describe_lesson(db, previous) if previous else None,
    )


def count_good_exercises(lesson: WrittenLesson) -> int:
    return sum(exercise.problem is None for exercise in lesson.exercises)


def save_lesson(db: AsyncSession, lesson: Lesson, written: WrittenLesson) -> None:
    lesson.concept_card = written.concept_card
    lesson.status = LessonStatus.READY
    for position, exercise in enumerate(written.exercises):
        built = exercise.draft.build()
        db.add(
            Exercise(
                lesson_id=lesson.id,
                position=position,
                type=exercise.draft.type,
                payload=built.payload,
                answer=built.answer,
                explanation=exercise.draft.explanation,
                source_chunk_ids=exercise.source_chunk_ids,
                problem=exercise.problem,
            )
        )


async def finish_phase_if_done(db: AsyncSession, phase: Phase) -> None:
    await db.flush()
    statuses = (
        await db.scalars(
            select(Lesson.status).join(Unit).where(Unit.phase_id == phase.id)
        )
    ).all()
    if LessonStatus.WAITING in statuses:
        return
    if LessonStatus.FAILED in statuses:
        phase.status = PhaseStatus.FAILED
        return
    # The phase this one replaces, if any. Learners had it until now, and the new
    # one stays as open as it was.
    replaced_is_open = await db.scalar(
        select(Phase.is_open).where(
            Phase.course_id == phase.course_id,
            Phase.number == phase.number,
            Phase.status == PhaseStatus.PUBLISHED,
        )
    )
    phase.is_open = bool(replaced_is_open)
    await db.execute(
        update(Phase)
        .where(
            Phase.course_id == phase.course_id,
            Phase.number == phase.number,
            Phase.status == PhaseStatus.PUBLISHED,
        )
        .values(status=PhaseStatus.ARCHIVED)
    )
    phase.status = PhaseStatus.PUBLISHED
