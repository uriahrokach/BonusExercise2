from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.api.deps import CurrentUserDep, MembershipDep, OwnerDep, get_membership
from app.db.models import Challenge, ChallengeEntry, ChallengeStatus, User
from app.db.session import SessionDep
from app.domain import challenges, social
from app.domain.learning import list_published_lessons
from app.exercises import AnyPayload, AnyResponse, build_correct_response

router = APIRouter(tags=["challenges"])

# Shown before starting. The others stay a surprise.
PREVIEWS = 3


class Preview(BaseModel):
    title: str
    steps: int


class EntryOutput(BaseModel):
    started_at: datetime
    deadline: datetime
    finished_at: datetime | None
    score: int
    xp: int


class ResultOutput(BaseModel):
    user_id: UUID
    display_name: str
    is_you: bool
    score: int
    minutes: int


class LastWeek(BaseModel):
    challenge_id: UUID
    title: str
    # Missing if you didn't take it.
    score: int | None
    place: int | None
    entries: int


class ChallengeOverview(BaseModel):
    # none: the course has no lessons yet to make a challenge from.
    status: Literal["none", "waiting", "ready", "failed"]
    id: UUID | None = None
    title: str | None = None
    closes_at: datetime | None = None
    error: str | None = None
    minutes: int = challenges.MINUTES
    hint_cost: int = challenges.HINT_COST
    problem_count: int = 0
    previews: list[Preview] = []
    entry: EntryOutput | None = None
    # Finished entries of the members you may see.
    results: list[ResultOutput] = []
    members: int = 0
    last_week: LastWeek | None = None


class SheetStep(BaseModel):
    content: AnyPayload
    # Only once taken.
    hint: str | None
    # Missing until answered.
    is_correct: bool | None


class SheetProblem(BaseModel):
    title: str
    setup: str
    step_count: int
    # Up to the first unanswered one, since a step may give away the one before it.
    steps: list[SheetStep]


class Sheet(BaseModel):
    challenge_id: UUID
    title: str
    deadline: datetime
    problems: list[SheetProblem]


class ProblemInput(BaseModel):
    problem: int


class StepAnswerInput(BaseModel):
    problem: int
    response: AnyResponse


class AnswerOutput(BaseModel):
    is_correct: bool
    problem: SheetProblem


class SolutionStep(BaseModel):
    content: AnyPayload
    correct_response: AnyResponse
    explanation: str
    hint: str
    your_result: Literal["right", "wrong", "unanswered"]
    # Of those who finished. Missing when nobody did.
    percent_right: int | None


class SolutionProblem(BaseModel):
    title: str
    setup: str
    solution: str
    steps: list[SolutionStep]


class Solutions(BaseModel):
    title: str
    your_score: int | None
    entries: int
    problems: list[SolutionProblem]


@router.get("/courses/{course_id}/challenge")
async def get_challenge(
    db: SessionDep, user: CurrentUserDep, membership: MembershipDep
) -> ChallengeOverview:
    """This week's challenge, which is queued for writing when first opened."""
    now = datetime.now(UTC)
    challenge = await challenges.find_current(db, membership.course_id, now)
    if not challenge:
        if not await list_published_lessons(db, membership.course_id):
            return ChallengeOverview(status="none")
        await challenges.open_challenge(
            db, membership.course_id, ZoneInfo(user.timezone)
        )
        await db.commit()
        challenge = await challenges.find_current(db, membership.course_id, now)
    if not challenge:
        raise HTTPException(500, "The challenge could not be opened")

    users, _ = await social.find_visible_members(db, membership.course_id, user.id)
    overview = ChallengeOverview(
        status=challenge.status.value,
        id=challenge.id,
        error=challenge.error,
        members=len(users),
    )
    previous = await challenges.find_previous(db, challenge)
    if previous:
        await challenges.finish_expired_entries(db, previous, now)
        await db.commit()
        overview.last_week = await describe_last_week(db, previous, users, user)
    if challenge.status != ChallengeStatus.READY:
        return overview

    await challenges.finish_expired_entries(db, challenge, now)
    await db.commit()
    entry = await db.get(ChallengeEntry, (challenge.id, user.id))
    overview.title = challenge.title
    overview.closes_at = challenge.closes_at
    overview.problem_count = len(challenge.problems)
    overview.previews = [
        Preview(title=problem["title"], steps=len(problem["steps"]))
        for problem in challenge.problems[:PREVIEWS]
    ]
    overview.entry = to_entry_output(challenge, entry) if entry else None
    overview.results = await list_result_outputs(db, challenge, users, user)
    return overview


@router.post("/courses/{course_id}/challenge/retry", status_code=204)
async def retry_challenge(db: SessionDep, owner: OwnerDep) -> None:
    challenge = await challenges.find_current(db, owner.course_id, datetime.now(UTC))
    if not challenge or challenge.status != ChallengeStatus.FAILED:
        raise HTTPException(409, "There is no failed challenge to retry")
    challenge.status = ChallengeStatus.WAITING
    challenge.error = None
    await db.commit()


async def get_ready_challenge(
    challenge_id: UUID, db: SessionDep, user: CurrentUserDep
) -> Challenge:
    challenge = await db.get(Challenge, challenge_id)
    if not challenge or challenge.status != ChallengeStatus.READY:
        raise HTTPException(404, "Challenge not found")
    await get_membership(challenge.course_id, db, user)
    return challenge


ChallengeDep = Annotated[Challenge, Depends(get_ready_challenge)]


async def get_open_entry(
    db: SessionDep, user: CurrentUserDep, challenge: ChallengeDep
) -> ChallengeEntry:
    """The user's entry, while they can still answer."""
    entry = await db.get(ChallengeEntry, (challenge.id, user.id), with_for_update=True)
    if not entry:
        raise HTTPException(409, "Start the challenge first")
    challenges.finish_if_time_is_up(challenge, entry, datetime.now(UTC))
    if entry.finished_at:
        await db.commit()
        raise HTTPException(409, "Your time for this challenge is over")
    return entry


OpenEntryDep = Annotated[ChallengeEntry, Depends(get_open_entry)]


@router.post("/challenges/{challenge_id}/start")
async def start_challenge(
    db: SessionDep, user: CurrentUserDep, challenge: ChallengeDep
) -> Sheet:
    """Starts the clock, or continues where the user left off."""
    now = datetime.now(UTC)
    if now >= challenge.closes_at:
        raise HTTPException(409, "This challenge is closed")
    entry = await db.get(ChallengeEntry, (challenge.id, user.id))
    if not entry:
        entry = ChallengeEntry(
            challenge_id=challenge.id, user_id=user.id, started_at=now
        )
        db.add(entry)
    challenges.finish_if_time_is_up(challenge, entry, now)
    await db.commit()
    if entry.finished_at:
        raise HTTPException(409, "You have already taken this challenge")
    return Sheet(
        challenge_id=challenge.id,
        title=challenge.title or "",
        deadline=challenges.find_deadline(challenge, entry),
        problems=[
            build_sheet_problem(challenge, entry, number)
            for number in range(len(challenge.problems))
        ],
    )


@router.post("/challenges/{challenge_id}/answers")
async def answer_step(
    data: StepAnswerInput, db: SessionDep, challenge: ChallengeDep, entry: OpenEntryDep
) -> AnswerOutput:
    """Answers the problem's next step. Each step can be answered only once."""
    step = find_open_step(challenge, entry, data.problem)
    if step["type"] != data.response.type:
        raise HTTPException(422, "The response is for another type of exercise")
    is_correct = data.response.is_correct(step["answer"])
    key = challenges.step_key(
        data.problem, challenges.find_next_step(challenge, entry, data.problem)
    )
    challenges.record_step(entry, key, correct=is_correct)
    await db.commit()
    return AnswerOutput(
        is_correct=is_correct,
        problem=build_sheet_problem(challenge, entry, data.problem),
    )


@router.post("/challenges/{challenge_id}/hints")
async def take_hint(
    data: ProblemInput, db: SessionDep, challenge: ChallengeDep, entry: OpenEntryDep
) -> SheetProblem:
    """Shows the hint of the problem's next step, which costs points if it is right."""
    find_open_step(challenge, entry, data.problem)
    key = challenges.step_key(
        data.problem, challenges.find_next_step(challenge, entry, data.problem)
    )
    challenges.record_step(entry, key, hint=True)
    await db.commit()
    return build_sheet_problem(challenge, entry, data.problem)


@router.post("/challenges/{challenge_id}/finish")
async def finish_challenge(
    db: SessionDep, user: CurrentUserDep, challenge: ChallengeDep
) -> EntryOutput:
    entry = await db.get(ChallengeEntry, (challenge.id, user.id), with_for_update=True)
    if not entry:
        raise HTTPException(409, "Start the challenge first")
    challenges.finish_entry(challenge, entry, datetime.now(UTC))
    await db.commit()
    return to_entry_output(challenge, entry)


@router.get("/challenges/{challenge_id}/solutions")
async def get_solutions(
    db: SessionDep, user: CurrentUserDep, challenge: ChallengeDep
) -> Solutions:
    """Worked solutions and how everyone did, once the challenge has closed."""
    now = datetime.now(UTC)
    if now < challenge.closes_at:
        raise HTTPException(409, "Solutions open when the challenge closes")
    await challenges.finish_expired_entries(db, challenge, now)
    await db.commit()
    entries = list(
        await db.scalars(
            select(ChallengeEntry).where(
                ChallengeEntry.challenge_id == challenge.id,
                ChallengeEntry.finished_at.is_not(None),
            )
        )
    )
    yours = next((entry for entry in entries if entry.user_id == user.id), None)
    return Solutions(
        title=challenge.title or "",
        your_score=yours.score if yours else None,
        entries=len(entries),
        problems=[
            SolutionProblem(
                title=problem["title"],
                setup=problem["setup"],
                solution=problem["solution"],
                steps=[
                    build_solution_step(
                        step, challenges.step_key(number, index), entries, yours
                    )
                    for index, step in enumerate(problem["steps"])
                ],
            )
            for number, problem in enumerate(challenge.problems)
        ],
    )


def find_open_step(challenge: Challenge, entry: ChallengeEntry, problem: int) -> dict:
    if not 0 <= problem < len(challenge.problems):
        raise HTTPException(404, "Problem not found")
    steps = challenge.problems[problem]["steps"]
    number = challenges.find_next_step(challenge, entry, problem)
    if number == len(steps):
        raise HTTPException(409, "Every step of this problem is answered")
    return steps[number]


def build_sheet_problem(
    challenge: Challenge, entry: ChallengeEntry, number: int
) -> SheetProblem:
    problem = challenge.problems[number]
    shown = problem["steps"][: challenges.find_next_step(challenge, entry, number) + 1]
    steps = []
    for index, step in enumerate(shown):
        recorded = entry.steps.get(challenges.step_key(number, index), {})
        steps.append(
            SheetStep.model_validate(
                {
                    "content": {"type": step["type"], **step["payload"]},
                    "hint": step["hint"] if recorded.get("hint") else None,
                    "is_correct": recorded.get("correct"),
                }
            )
        )
    return SheetProblem(
        title=problem["title"],
        setup=problem["setup"],
        step_count=len(problem["steps"]),
        steps=steps,
    )


def build_solution_step(
    step: dict,
    key: str,
    entries: list[ChallengeEntry],
    yours: ChallengeEntry | None,
) -> SolutionStep:
    rights = [entry.steps.get(key, {}).get("correct") is True for entry in entries]
    recorded = yours.steps.get(key, {}) if yours else {}
    your_result = {True: "right", False: "wrong", None: "unanswered"}[
        recorded.get("correct")
    ]
    return SolutionStep.model_validate(
        {
            "content": {"type": step["type"], **step["payload"]},
            "correct_response": build_correct_response(step["type"], step["answer"]),
            "explanation": step["explanation"],
            "hint": step["hint"],
            "your_result": your_result,
            "percent_right": round(100 * sum(rights) / len(rights)) if rights else None,
        }
    )


def to_entry_output(challenge: Challenge, entry: ChallengeEntry) -> EntryOutput:
    return EntryOutput(
        started_at=entry.started_at,
        deadline=challenges.find_deadline(challenge, entry),
        finished_at=entry.finished_at,
        score=entry.score,
        xp=entry.xp,
    )


async def list_result_outputs(
    db: SessionDep, challenge: Challenge, users: list[User], viewer: User
) -> list[ResultOutput]:
    return [
        ResultOutput(
            user_id=item.user.id,
            display_name=item.user.display_name,
            is_you=item.user.id == viewer.id,
            score=item.entry.score,
            minutes=round(challenges.count_minutes(item.entry)),
        )
        for item in await challenges.list_results(db, challenge.id, users)
    ]


async def describe_last_week(
    db: SessionDep, previous: Challenge, users: list[User], viewer: User
) -> LastWeek:
    results = await challenges.list_results(db, previous.id, users)
    place = next(
        (
            number
            for number, item in enumerate(results, start=1)
            if item.user.id == viewer.id
        ),
        None,
    )
    return LastWeek(
        challenge_id=previous.id,
        title=previous.title or "",
        score=results[place - 1].entry.score if place else None,
        place=place,
        entries=len(results),
    )
