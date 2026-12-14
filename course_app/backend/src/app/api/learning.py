from datetime import datetime
from itertools import groupby
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUserDep, MembershipDep, get_membership
from app.db.models import Attempt, Claim, Exercise, Lesson, LessonRun, Role, Unit
from app.db.session import SessionDep
from app.domain import learning, review
from app.exercises import AnyPayload, AnyResponse

router = APIRouter(tags=["learning"])


class PathLesson(BaseModel):
    id: UUID
    goal: str
    state: Literal["done", "open", "locked"]
    exercises: int


class PathUnit(BaseModel):
    id: UUID
    title: str
    phase_number: int
    # Locked phases are shown, so learners know what's coming, but can't be played.
    phase_is_open: bool
    lessons: list[PathLesson]


class RunExercise(BaseModel):
    id: UUID
    # Has no answer key. It is validated, so nothing extra can slip through.
    content: AnyPayload
    # Set in a review: the lesson it is from, and whether the user got it wrong before.
    lesson_goal: str | None = None
    missed_before: bool = False


class RunOutput(BaseModel):
    id: UUID
    goal: str
    concept_card: str
    exercises: list[RunExercise]
    # A review has no concept card and mixes exercises of several lessons.
    is_review: bool = False


class AnswerInput(BaseModel):
    exercise_id: UUID
    response: AnyResponse


class Source(BaseModel):
    filename: str
    page: int | None
    text: str


class AnswerResult(BaseModel):
    attempt_id: UUID
    is_correct: bool
    # Correct, but the right spelling is in correct_response.
    is_misspelled: bool
    correct_response: AnyResponse
    explanation: str
    sources: list[Source]


class Move(BaseModel):
    """Where a reviewed lesson's mastery went, from box 1 to 5."""

    lesson_goal: str
    box_before: int
    box_after: int
    due_at: datetime


class RunResult(BaseModel):
    # Only the first time a lesson is finished earns XP. A review always does.
    xp: int
    right_first_time: int
    exercises: int
    moves: list[Move] = []
    # A review of lessons that weren't due yet, which earns no XP.
    is_practice: bool = False


@router.get("/courses/{course_id}/path")
async def get_path(db: SessionDep, membership: MembershipDep) -> list[PathUnit]:
    lessons = await learning.list_published_lessons(db, membership.course_id)
    finished_ids = await learning.find_finished_lesson_ids(db, membership.user_id)
    open_ids = learning.find_open_lesson_ids(
        lessons, finished_ids, sees_locked=membership.role != Role.LEARNER
    )
    counts = await learning.count_exercises(db, [lesson.id for lesson in lessons])

    def get_state(lesson: Lesson) -> Literal["done", "open", "locked"]:
        if lesson.id in finished_ids:
            return "done"
        return "open" if lesson.id in open_ids else "locked"

    return [
        PathUnit(
            id=unit.id,
            title=unit.title,
            phase_number=unit.phase.number,
            phase_is_open=unit.phase.is_open,
            lessons=[
                PathLesson(
                    id=lesson.id,
                    goal=lesson.goal,
                    state=get_state(lesson),
                    exercises=counts[lesson.id],
                )
                for lesson in group
            ],
        )
        for unit, group in groupby(lessons, key=lambda lesson: lesson.unit)
    ]


@router.post("/lessons/{lesson_id}/runs", status_code=201)
async def start_run(lesson_id: UUID, db: SessionDep, user: CurrentUserDep) -> RunOutput:
    lesson = await learning.find_published_lesson(db, lesson_id)
    if not lesson:
        raise HTTPException(404, "Lesson not found")
    course_id = lesson.unit.phase.course_id
    membership = await get_membership(course_id, db, user)

    finished_ids = await learning.find_finished_lesson_ids(db, user.id)
    lessons = await learning.list_published_lessons(db, course_id)
    open_ids = learning.find_open_lesson_ids(
        lessons, finished_ids, sees_locked=membership.role != Role.LEARNER
    )
    if lesson.id not in open_ids and lesson.id not in finished_ids:
        raise HTTPException(409, "This lesson isn't open yet")

    run = LessonRun(user_id=user.id, lesson_id=lesson.id)
    db.add(run)
    exercises = await learning.list_exercises(db, lesson.id)
    await db.commit()
    return RunOutput.model_validate(
        {
            "id": run.id,
            "goal": lesson.goal,
            "concept_card": lesson.concept_card,
            "exercises": [
                {"id": item.id, "content": {"type": item.type, **item.payload}}
                for item in exercises
            ],
        }
    )


async def get_own_run(run_id: UUID, db: SessionDep, user: CurrentUserDep) -> LessonRun:
    run = await db.scalar(
        select(LessonRun)
        .where(LessonRun.id == run_id, LessonRun.user_id == user.id)
        .options(
            joinedload(LessonRun.lesson).joinedload(Lesson.unit).joinedload(Unit.phase)
        )
    )
    if not run:
        raise HTTPException(404, "Run not found")
    # They may have left the course since they started.
    await get_membership(find_course_id(run), db, user)
    return run


def find_course_id(run: LessonRun) -> UUID:
    if run.lesson:
        return run.lesson.unit.phase.course_id
    if not run.course_id:
        raise ValueError("A review run must have a course")
    return run.course_id


def is_in_run(exercise: Exercise, run: LessonRun) -> bool:
    if run.exercise_ids is not None:
        return exercise.id in run.exercise_ids
    return exercise.lesson_id == run.lesson_id


OwnRunDep = Annotated[LessonRun, Depends(get_own_run)]


@router.post("/runs/{run_id}/answers")
async def submit_answer(
    data: AnswerInput, db: SessionDep, run: OwnRunDep
) -> AnswerResult:
    if run.finished_at:
        raise HTTPException(409, "This lesson is already finished")
    exercise = await db.get(Exercise, data.exercise_id)
    if not exercise or not is_in_run(exercise, run) or exercise.problem:
        raise HTTPException(404, "Exercise not found")
    if exercise.type != data.response.type:
        raise HTTPException(422, "The response is for another type of exercise")

    is_correct = data.response.is_correct(exercise.answer)
    attempt = Attempt(
        run_id=run.id,
        exercise_id=exercise.id,
        response=data.response.model_dump(),
        is_correct=is_correct,
    )
    db.add(attempt)
    await db.commit()
    sources = await learning.list_sources(db, exercise.source_chunk_ids)
    return AnswerResult(
        attempt_id=attempt.id,
        is_correct=is_correct,
        is_misspelled=is_correct and data.response.is_misspelled(exercise.answer),
        correct_response=data.response.from_answer(exercise.answer),
        explanation=exercise.explanation,
        sources=[
            Source(filename=material.filename, page=chunk.page, text=chunk.text)
            for chunk, material in sources
        ],
    )


@router.post("/runs/{run_id}/answers/{attempt_id}/claim", status_code=204)
async def claim_answer(attempt_id: UUID, db: SessionDep, run: OwnRunDep) -> None:
    """Count a rejected typed answer as right, and show it to the owner."""
    if run.finished_at:
        raise HTTPException(409, "This lesson is already finished")
    attempt = await db.get(Attempt, attempt_id, options=[joinedload(Attempt.exercise)])
    if not attempt or attempt.run_id != run.id:
        raise HTTPException(404, "Answer not found")
    latest = await db.scalar(
        select(Attempt)
        .where(Attempt.run_id == run.id, Attempt.exercise_id == attempt.exercise_id)
        .order_by(Attempt.created_at.desc())
        .limit(1)
    )
    # Typed answers are the only ones the check can wrongly reject.
    if attempt.is_correct or attempt.exercise.type != "fill_blank" or latest != attempt:
        raise HTTPException(409, "Only the last rejected typed answer can be claimed")
    db.add(Claim(attempt=attempt))
    # The answer counts from now on, though not as right the first time.
    db.add(
        Attempt(
            run_id=run.id,
            exercise_id=attempt.exercise_id,
            response=attempt.response,
            is_correct=True,
        )
    )
    await db.commit()


@router.post("/runs/{run_id}/finish")
async def finish_run(db: SessionDep, user: CurrentUserDep, run: OwnRunDep) -> RunResult:
    if await learning.has_unsolved_exercises(db, run):
        raise HTTPException(409, "Some exercises are not solved yet")
    if run.lesson_id:
        await learning.finish_run(db, run)
        result = None
    else:
        result = await review.finish_review(db, run, review.find_end_of_today(user))
    firsts = await learning.list_first_attempts(db, run.id)
    await db.commit()
    return RunResult(
        xp=run.xp,
        right_first_time=sum(attempt.is_correct for attempt in firsts),
        exercises=len(firsts),
        moves=[
            Move(
                lesson_goal=move.lesson.goal,
                box_before=move.box_before,
                box_after=move.box_after,
                due_at=move.due_at,
            )
            for move in (result.moves if result else [])
        ],
        is_practice=result.is_practice if result else False,
    )
