from datetime import datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.api.deps import CurrentUserDep, MembershipDep
from app.api.learning import RunOutput
from app.db.models import LessonRun, User
from app.db.session import SessionDep
from app.domain import learning, review

router = APIRouter(tags=["review"])


class IdeaOutput(BaseModel):
    lesson_id: UUID
    goal: str
    # From 1, which needs work, to 5.
    box: int
    # Missing when it was never reviewed, which makes it due now.
    due_at: datetime | None
    is_due: bool


class ReviewOverview(BaseModel):
    # In a review started now, and from how many lessons.
    exercises: int
    due_ideas: int
    # When the next review is due, if none is due today.
    next_due_at: datetime | None
    ideas: list[IdeaOutput]


def find_end_of_today(user: User) -> datetime:
    """Anything due today is due now, so a review can be done at any time of day."""
    zone = ZoneInfo(user.timezone)
    tomorrow = datetime.now(zone).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time(), zone)


@router.get("/courses/{course_id}/review")
async def get_review(
    db: SessionDep, user: CurrentUserDep, membership: MembershipDep
) -> ReviewOverview:
    until = find_end_of_today(user)
    ideas = await review.list_ideas(db, user.id, membership.course_id)
    due = review.sort_due(ideas, until)
    counts = await learning.count_exercises(db, [idea.lesson.id for idea in due])
    later = [idea.due_at for idea in ideas if idea.due_at and not idea.is_due(until)]
    return ReviewOverview(
        exercises=review.count_planned(due, counts),
        due_ideas=len(due),
        next_due_at=None if due else min(later, default=None),
        ideas=[
            IdeaOutput(
                lesson_id=idea.lesson.id,
                goal=idea.lesson.goal,
                box=idea.box,
                due_at=idea.due_at,
                is_due=idea.is_due(until),
            )
            for idea in ideas
        ],
    )


@router.post("/courses/{course_id}/review/runs", status_code=201)
async def start_review(
    db: SessionDep, user: CurrentUserDep, membership: MembershipDep
) -> RunOutput:
    ideas = await review.list_ideas(db, user.id, membership.course_id)
    due = review.sort_due(ideas, find_end_of_today(user))
    exercises = await review.pick_exercises(db, user.id, due)
    if not exercises:
        raise HTTPException(409, "Nothing is due for review")
    missed = await review.find_missed_ids(db, user.id)
    goals = {idea.lesson.id: idea.lesson.goal for idea in due}
    run = LessonRun(
        user_id=user.id,
        course_id=membership.course_id,
        exercise_ids=[exercise.id for exercise in exercises],
    )
    db.add(run)
    await db.commit()
    return RunOutput.model_validate(
        {
            "id": run.id,
            "goal": "Review",
            "concept_card": "",
            "is_review": True,
            "exercises": [
                {
                    "id": exercise.id,
                    "content": {"type": exercise.type, **exercise.payload},
                    "lesson_goal": goals[exercise.lesson_id],
                    "missed_before": exercise.id in missed,
                }
                for exercise in exercises
            ],
        }
    )
