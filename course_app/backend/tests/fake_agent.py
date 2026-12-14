"""Stands in for the AI, which costs money and answers differently every time."""

from decimal import Decimal

from app.agent.challenge import (
    ChallengeRequest,
    WrittenChallenge,
    WrittenProblem,
    WrittenStep,
)
from app.agent.lesson import LessonRequest, WrittenExercise, WrittenLesson
from app.agent.outline import (
    KeptLesson,
    LessonPlan,
    Outline,
    OutlineRequest,
    UnitPlan,
)
from app.agent.result import AgentResult, CallTokens
from app.exercises import AnyExercise
from app.exercises.fill_blank import FillBlank
from app.exercises.match_pairs import MatchPairs, Pair
from app.exercises.multiple_choice import MultipleChoice
from app.exercises.order_steps import OrderSteps
from app.exercises.true_false import TrueFalse

WHY = "כי $n! = n (n-1)!$"
EXERCISES: list[AnyExercise] = [
    MultipleChoice(
        type="multiple_choice",
        question="5!?",
        correct_options=["120"],
        wrong_options=["60", "25"],
        explanation=WHY,
        sources=[1],
        calculations=[],
    ),
    TrueFalse(
        type="true_false",
        statement="0! = 1",
        is_true=True,
        correct_reason="One empty order",
        wrong_reasons=["By mistake", "It is 0"],
        explanation=WHY,
        sources=[1],
        calculations=[],
    ),
    MatchPairs(
        type="match_pairs",
        instruction="Match",
        pairs=[Pair(left=f"{n}!", right=str(n * 2)) for n in range(1, 5)],
        explanation=WHY,
        sources=[1],
        calculations=[],
    ),
    FillBlank(
        type="fill_blank",
        text="3! = ___",
        accepted_answers=["6", "six"],
        explanation=WHY,
        sources=[1],
        calculations=[],
    ),
    OrderSteps(
        type="order_steps",
        instruction="Order",
        steps=["a", "b", "c"],
        explanation=WHY,
        sources=[1],
        calculations=[],
    ),
]


async def propose_outline(request: OutlineRequest) -> AgentResult[Outline]:
    """One unit per file, with one lesson per passage."""
    if request.feedback:
        return reshape(request)
    units = [
        UnitPlan(
            title=material.filename,
            lessons=[
                LessonPlan(
                    goal=f"Page {passage.page}",
                    concept_tags=[f"page-{passage.page}"],
                    source_chunk_ids=[passage.chunk_id],
                )
                for passage in material.passages
            ],
        )
        for material in request.materials
    ]
    return AgentResult(Outline(units=units), "fake", 1, Decimal("0.10"), [PLANNER_CALL])


def reshape(request: OutlineRequest) -> AgentResult[Outline]:
    """Keeps the first lesson and improves the others."""
    first, *others = request.current_lessons
    chunk_id = request.materials[0].passages[0].chunk_id
    improved = [
        LessonPlan(
            goal=f"{lesson.goal}, better",
            concept_tags=["tag"],
            source_chunk_ids=[chunk_id],
            notes=request.feedback,
            previous_id=lesson.id,
        )
        for lesson in others
    ]
    unit = UnitPlan(
        title="Reshaped", lessons=[KeptLesson(lesson_id=first.id), *improved]
    )
    outline = Outline(units=[unit], changes="Improved the later lessons.")
    return AgentResult(outline, "fake", 1, Decimal("0.10"))


PLANNER_CALL = CallTokens("planner", 5000, 0, 0, 800)
WRITER_CALL = CallTokens("writer", 4000, 3000, 0, 2500)
REVIEWER_CALL = CallTokens("reviewer", 3000, 0, 0, 300)


async def write_lesson(request: LessonRequest) -> AgentResult[WrittenLesson]:
    """One exercise of every type, and one more that failed its checks."""
    ids = [passage.chunk_id for passage in request.passages]
    exercises = [
        WrittenExercise(draft=draft, source_chunk_ids=ids, problem=None)
        for draft in EXERCISES
    ]
    exercises.append(exercises[0].model_copy(update={"problem": "Unclear"}))
    lesson = WrittenLesson(concept_card="$n!$", exercises=exercises)
    return AgentResult(lesson, "fake", 1, Decimal("0.20"), [WRITER_CALL, REVIEWER_CALL])


CHALLENGE_CALL = CallTokens("writer", 20000, 0, 0, 6000)


async def write_challenge(request: ChallengeRequest) -> AgentResult[WrittenChallenge]:
    """Four problems of two steps, a typed one and a chosen one, and a flawed fifth."""
    ids = [passage.chunk_id for passage in request.passages]
    steps = [
        WrittenStep(draft=EXERCISES[3], hint="Multiply 3 by 2 by 1"),
        WrittenStep(draft=EXERCISES[0], hint="Go on to 4 and 5"),
    ]
    problems = [
        WrittenProblem(
            title=f"Problem {number}",
            setup="Count orders of $n$ books.",
            steps=steps,
            solution="$3! = 6$, $5! = 120$",
            source_chunk_ids=ids,
            flaw=None,
        )
        for number in range(1, 5)
    ]
    problems.append(problems[0].model_copy(update={"flaw": "Wrong answer"}))
    challenge = WrittenChallenge(title="Factorials", problems=problems)
    return AgentResult(challenge, "fake", 1, Decimal("0.40"), [CHALLENGE_CALL])
