import pytest
from pydantic import ValidationError

from app.exercises.fill_blank import FillBlank
from app.exercises.match_pairs import MatchPairs
from app.exercises.multiple_choice import MultipleChoice
from app.exercises.order_steps import OrderSteps
from app.exercises.true_false import TrueFalse
from fake_agent import EXERCISES, WHY


def test_answers_point_at_the_right_items_after_shuffling() -> None:
    for draft in EXERCISES * 20:
        payload, answer = (built := draft.build()).payload, built.answer
        match draft:
            case MultipleChoice():
                chosen = [payload["options"][index] for index in answer["correct"]]
                assert chosen == draft.correct_options
            case TrueFalse():
                assert payload["reasons"][answer["reason"]] == draft.correct_reason
                assert "is_true" not in payload
            case MatchPairs():
                matched = [payload["right"][index] for index in answer["matches"]]
                assert matched == [pair.right for pair in draft.pairs]
            case FillBlank():
                assert payload == {"text": draft.text}
            case OrderSteps():
                assert payload["steps"] != draft.steps
                ordered = [payload["steps"][index] for index in answer["order"]]
                assert ordered == draft.steps


def test_ambiguous_exercises_are_rejected() -> None:
    with pytest.raises(ValidationError, match="different"):
        MultipleChoice(
            type="multiple_choice",
            question="?",
            correct_options=["1"],
            wrong_options=["1"],
            explanation=WHY,
            sources=[1],
            calculations=[],
        )
    with pytest.raises(ValidationError, match="exactly once"):
        FillBlank(
            type="fill_blank",
            text="___ + ___ = 2",
            accepted_answers=["1"],
            explanation=WHY,
            sources=[1],
            calculations=[],
        )
    with pytest.raises(ValidationError, match="different"):
        OrderSteps(
            type="order_steps",
            instruction="?",
            steps=["a", "a", "b"],
            explanation=WHY,
            sources=[1],
            calculations=[],
        )
