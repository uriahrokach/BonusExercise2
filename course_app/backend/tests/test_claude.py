"""The AI steps, with scripted answers in place of the real model."""

import asyncio
from uuid import uuid4

import pytest
from pydantic import BaseModel, ValidationError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.agent.challenge import ChallengeRequest, WrittenChallenge
from app.agent.claude import (
    MAX_LESSONS,
    ChallengeDraft,
    ChangedIdea,
    KeptIdea,
    LessonDraft,
    LessonIdea,
    OutlineIdea,
    Problem,
    ProblemDraft,
    ProblemReplacement,
    ProblemReplacements,
    Replacement,
    Replacements,
    ReshapedOutline,
    ReshapedUnit,
    Review,
    StepDraft,
    UnitIdea,
    build_challenge_step,
    build_lesson_step,
    build_outline_step,
)
from app.agent.lesson import LessonRequest, WrittenLesson
from app.agent.outline import (
    CurrentLesson,
    KeptLesson,
    LessonPlan,
    OutlineRequest,
    Passage,
    SourceMaterial,
)
from app.db.models import MaterialKind
from app.exercises import AnyExercise
from app.exercises.base import Calculation
from fake_agent import EXERCISES

PASSAGES = [Passage(chunk_id=uuid4(), page=n, text=f"text {n}") for n in (1, 2)]
DRAFT = LessonDraft(concept_card="Card", exercises=(EXERCISES * 2)[:6])


def script(*answers: BaseModel) -> tuple[FunctionModel, list[str]]:
    """A model that gives these answers in turn, and the prompts it receives."""
    remaining = list(answers)
    prompts: list[str] = []

    def answer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        prompts.append(str(messages[-1]))
        return ModelResponse(parts=[TextPart(remaining.pop(0).model_dump_json())])

    return FunctionModel(answer), prompts


LESSON_REQUEST = LessonRequest(
    course_title="הסתברות",
    language="he",
    instructions="More proofs",
    unit_title="Week 1",
    goal="Count orders",
    passages=PASSAGES,
)


def write(*answers: BaseModel) -> tuple[WrittenLesson, list[str]]:
    model, prompts = script(*answers)
    return asyncio.run(build_lesson_step(model)(LESSON_REQUEST)).output, prompts


def test_lesson_without_problems_is_kept_as_written() -> None:
    lesson, prompts = write(DRAFT, Review(problems=[]))

    assert [exercise.draft for exercise in lesson.exercises] == DRAFT.exercises
    assert all(exercise.problem is None for exercise in lesson.exercises)
    assert lesson.exercises[0].source_chunk_ids == [PASSAGES[0].chunk_id]
    for text in ("הסתברות", "Hebrew", "More proofs", "Count orders", "text 2"):
        assert text in prompts[0]


def test_only_exercises_with_problems_are_rewritten_and_checked_again() -> None:
    fixed = EXERCISES[0].model_copy(update={"question": "Fixed?"})
    lesson, prompts = write(
        DRAFT,
        Review(problems=[Problem(number=2, problem="Two right answers")]),
        Replacements(replacements=[Replacement(number=2, exercise=fixed)]),
        Review(problems=[]),
    )

    assert lesson.exercises[1].draft == fixed
    assert lesson.exercises[1].problem is None
    assert "Exercise 2: Two right answers" in prompts[2]
    assert "Exercise 2:" in prompts[3]
    assert "Exercise 1:" not in prompts[3]


def test_tokens_are_counted_for_each_call() -> None:
    model, _ = script(
        DRAFT,
        Review(problems=[Problem(number=2, problem="Two right answers")]),
        Replacements(replacements=[Replacement(number=2, exercise=EXERCISES[0])]),
        Review(problems=[]),
    )
    result = asyncio.run(build_lesson_step(model)(LESSON_REQUEST))

    steps = [call.step for call in result.calls]
    assert steps == ["writer", "reviewer", "rewrite", "reviewer"]
    assert all(call.input_tokens and call.output_tokens for call in result.calls)


def test_exercise_is_held_back_after_two_failed_rewrites() -> None:
    bad = Review(problems=[Problem(number=3, problem="Wrong")])
    again = Replacements(replacements=[Replacement(number=3, exercise=EXERCISES[0])])
    lesson, prompts = write(DRAFT, bad, again, bad, again, bad)

    assert len(prompts) == 6
    assert [item.problem for item in lesson.exercises].count("Wrong") == 1
    assert lesson.exercises[2].problem == "Wrong"


def test_exercise_citing_a_missing_passage_is_rewritten() -> None:
    uncited = EXERCISES[0].model_copy(update={"sources": [9]})
    draft = DRAFT.model_copy(update={"exercises": [uncited, *DRAFT.exercises[1:]]})
    lesson, _ = write(
        draft,
        Review(problems=[]),
        Replacements(replacements=[Replacement(number=1, exercise=EXERCISES[0])]),
        Review(problems=[]),
    )

    assert lesson.exercises[0].source_chunk_ids == [PASSAGES[0].chunk_id]


@pytest.mark.parametrize("expression", ["2 * 8", "open('a')"])
def test_exercise_with_a_wrong_calculation_is_rewritten(expression: str) -> None:
    """Even when the reviewer misses it."""
    wrong = EXERCISES[0].model_copy(
        update={"calculations": [Calculation(expression=expression, result="15")]}
    )
    right = EXERCISES[0].model_copy(
        update={"calculations": [Calculation(expression="3 * 5", result="15")]}
    )
    draft = DRAFT.model_copy(update={"exercises": [wrong, *DRAFT.exercises[1:]]})
    lesson, prompts = write(
        draft,
        Review(problems=[]),
        Replacements(replacements=[Replacement(number=1, exercise=right)]),
        Review(problems=[]),
    )

    assert "Exercise 1: " in prompts[2]
    assert lesson.exercises[0].draft == right
    assert lesson.exercises[0].problem is None


@pytest.mark.parametrize("count", [0, MAX_LESSONS + 1])
def test_unit_has_a_limited_number_of_lessons(count: int) -> None:
    lesson = LessonIdea(goal="Goal", concept_tags=["tag"], passages=[1])

    with pytest.raises(ValidationError):
        UnitIdea(title="Unit", lessons=[lesson] * count)


def test_outline_with_unknown_passages_is_sent_back() -> None:
    def idea(passage: int) -> OutlineIdea:
        lesson = LessonIdea(goal="Goal", concept_tags=["tag"], passages=[passage])
        return OutlineIdea(units=[UnitIdea(title="Unit", lessons=[lesson])])

    model, prompts = script(idea(3), idea(2))
    request = OutlineRequest(
        course_title="Course",
        language="en",
        instructions="",
        materials=[
            SourceMaterial(
                filename=f"{passage.page}.pdf",
                kind=MaterialKind.LECTURE,
                week=1,
                passages=[passage],
            )
            for passage in PASSAGES
        ],
    )
    outline = asyncio.run(build_outline_step(model)(request)).output

    [lesson] = outline.units[0].lessons
    assert isinstance(lesson, LessonPlan)
    assert lesson.source_chunk_ids == [PASSAGES[1].chunk_id]
    assert "no passages numbered [3]" in prompts[1]


CURRENT = [
    CurrentLesson(
        id=uuid4(),
        unit_title="Week 1",
        goal=f"Lesson {n}",
        concept_card="Card",
        exercises=[{"type": "fill_blank", "content": {"text": f"secret {n}"}}],
    )
    for n in (1, 2)
]


def test_feedback_keeps_and_improves_current_lessons() -> None:
    def reshaped(keep: int) -> ReshapedOutline:
        changed = ChangedIdea(
            goal="Harder",
            concept_tags=["tag"],
            passages=[2],
            improves=2,
            notes="Harder",
        )
        lessons = [KeptIdea(keep=keep), changed]
        return ReshapedOutline(
            units=[ReshapedUnit(title="Unit", lessons=lessons)], changes="Harder now"
        )

    model, prompts = script(reshaped(3), reshaped(1))
    request = OutlineRequest(
        course_title="Course",
        language="en",
        instructions="",
        materials=[
            SourceMaterial(
                filename="1.pdf", kind=MaterialKind.LECTURE, week=1, passages=PASSAGES
            )
        ],
        feedback="Make lesson 2 harder",
        current_lessons=CURRENT,
    )
    outline = asyncio.run(build_outline_step(model)(request)).output

    assert "Make lesson 2 harder" in prompts[0]
    assert "secret 2" in prompts[0]
    assert "no lessons numbered [3]" in prompts[1]
    assert outline.changes == "Harder now"
    kept, changed = outline.units[0].lessons
    assert kept == KeptLesson(lesson_id=CURRENT[0].id)
    assert isinstance(changed, LessonPlan)
    assert (changed.previous_id, changed.notes) == (CURRENT[1].id, "Harder")
    assert changed.source_chunk_ids == [PASSAGES[1].chunk_id]


def test_writer_sees_the_lesson_it_improves_and_the_reviewer_does_not() -> None:
    model, prompts = script(DRAFT, Review(problems=[]))
    request = LessonRequest(
        course_title="Course",
        language="en",
        instructions="",
        unit_title="Week 1",
        goal="Harder",
        passages=PASSAGES,
        notes="Use bigger numbers",
        previous=CURRENT[1],
    )
    asyncio.run(build_lesson_step(model)(request))

    writer, reviewer = prompts
    assert "Use bigger numbers" in writer and "secret 2" in writer
    assert "Use bigger numbers" not in reviewer and "secret 2" not in reviewer


def problem_draft(title: str, first_step: AnyExercise = EXERCISES[3]) -> ProblemDraft:
    return ProblemDraft(
        title=title,
        setup="Books on a shelf",
        steps=[
            StepDraft(hint="Count", exercise=first_step),
            StepDraft(hint="Go on", exercise=EXERCISES[0]),
        ],
        solution="$3! = 6$",
    )


CHALLENGE_DRAFT = ChallengeDraft(
    title="Orders", problems=[problem_draft(f"Problem {n}") for n in range(1, 5)]
)
CHALLENGE_REQUEST = ChallengeRequest(
    course_title="הסתברות",
    language="he",
    instructions="",
    unit_titles=["Week 1", "Week 2"],
    lesson_goals=["Count orders"],
    passages=PASSAGES,
)


def write_challenge(*answers: BaseModel) -> tuple[WrittenChallenge, list[str]]:
    model, prompts = script(*answers)
    step = build_challenge_step(model)
    return asyncio.run(step(CHALLENGE_REQUEST)).output, prompts


def test_challenge_problems_with_flaws_are_rewritten_once() -> None:
    wrong = EXERCISES[3].model_copy(
        update={"calculations": [Calculation(expression="3 * 2", result="5")]}
    )
    draft = CHALLENGE_DRAFT.model_copy(
        update={
            "problems": [problem_draft("Wrong", wrong), *CHALLENGE_DRAFT.problems[1:]]
        }
    )
    fixed = problem_draft("Fixed")
    challenge, prompts = write_challenge(
        draft,
        Review(problems=[Problem(number=3, problem="Step 2: two right answers")]),
        ProblemReplacements(
            replacements=[
                ProblemReplacement(number=1, problem=fixed),
                ProblemReplacement(number=3, problem=problem_draft("Again")),
            ]
        ),
        Review(problems=[Problem(number=3, problem="Still unclear")]),
    )

    for text in ("Week 1; Week 2", "- Count orders", "text 2"):
        assert text in prompts[0]
    assert "Problem 1: Step 1: 3 * 2 is not 5." in prompts[2]
    assert "Problem 3: Step 2: two right answers" in prompts[2]
    assert [problem.title for problem in challenge.problems][:3] == [
        "Fixed",
        "Problem 2",
        "Again",
    ]
    assert [problem.flaw for problem in challenge.problems] == [
        None,
        None,
        "Still unclear",
        None,
    ]
    assert challenge.problems[0].source_chunk_ids == [PASSAGES[0].chunk_id]
    assert challenge.problems[0].steps[0].hint == "Count"
