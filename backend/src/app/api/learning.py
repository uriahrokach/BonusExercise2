from itertools import groupby
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUserDep, MembershipDep, get_membership
from app.db.models import Attempt, Exercise, Lesson, LessonRun, Unit
from app.db.session import SessionDep
from app.domain import learning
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
    lessons: list[PathLesson]


class RunExercise(BaseModel):
    id: UUID
    # Has no answer key. It is validated, so nothing extra can slip through.
    content: AnyPayload


class RunOutput(BaseModel):
    id: UUID
    goal: str
    concept_card: str
    exercises: list[RunExercise]


class AnswerInput(BaseModel):
    exercise_id: UUID
    response: AnyResponse


class Source(BaseModel):
    filename: str
    page: int | None
    text: str


class AnswerResult(BaseModel):
    is_correct: bool
    correct_response: AnyResponse
    explanation: str
    sources: list[Source]


class RunResult(BaseModel):
    # Only the first time a lesson is finished earns XP.
    xp: int
    right_first_time: int
    exercises: int


@router.get("/courses/{course_id}/path")
async def get_path(db: SessionDep, membership: MembershipDep) -> list[PathUnit]:
    lessons = await learning.list_published_lessons(db, membership.course_id)
    finished_ids = await learning.find_finished_lesson_ids(db, membership.user_id)
    next_lesson = learning.find_next_lesson(lessons, finished_ids)
    counts = await learning.count_exercises(db, [lesson.id for lesson in lessons])

    def get_state(lesson: Lesson) -> Literal["done", "open", "locked"]:
        if lesson.id in finished_ids:
            return "done"
        return "open" if lesson is next_lesson else "locked"

    return [
        PathUnit(
            id=unit.id,
            title=unit.title,
            phase_number=unit.phase.number,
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
    await get_membership(course_id, db, user)

    finished_ids = await learning.find_finished_lesson_ids(db, user.id)
    lessons = await learning.list_published_lessons(db, course_id)
    is_next = lesson is learning.find_next_lesson(lessons, finished_ids)
    if not is_next and lesson.id not in finished_ids:
        raise HTTPException(409, "Finish the lessons before this one first")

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
    await get_membership(run.lesson.unit.phase.course_id, db, user)
    return run


OwnRunDep = Annotated[LessonRun, Depends(get_own_run)]


@router.post("/runs/{run_id}/answers")
async def submit_answer(
    data: AnswerInput, db: SessionDep, run: OwnRunDep
) -> AnswerResult:
    if run.finished_at:
        raise HTTPException(409, "This lesson is already finished")
    exercise = await db.get(Exercise, data.exercise_id)
    if not exercise or exercise.lesson_id != run.lesson_id or exercise.problem:
        raise HTTPException(404, "Exercise not found")
    if exercise.type != data.response.type:
        raise HTTPException(422, "The response is for another type of exercise")

    is_correct = data.response.is_correct(exercise.answer)
    db.add(
        Attempt(
            run_id=run.id,
            exercise_id=exercise.id,
            response=data.response.model_dump(),
            is_correct=is_correct,
        )
    )
    await db.commit()
    sources = await learning.list_sources(db, exercise.source_chunk_ids)
    return AnswerResult(
        is_correct=is_correct,
        correct_response=data.response.from_answer(exercise.answer),
        explanation=exercise.explanation,
        sources=[
            Source(filename=material.filename, page=chunk.page, text=chunk.text)
            for chunk, material in sources
        ],
    )


@router.post("/runs/{run_id}/finish")
async def finish_run(db: SessionDep, run: OwnRunDep) -> RunResult:
    if await learning.has_unsolved_exercises(db, run):
        raise HTTPException(409, "Some exercises are not solved yet")
    await learning.finish_run(db, run)
    firsts = await learning.list_first_attempts(db, run.id)
    await db.commit()
    return RunResult(
        xp=run.xp,
        right_first_time=sum(attempt.is_correct for attempt in firsts),
        exercises=len(firsts),
    )
