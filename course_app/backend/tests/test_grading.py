import pytest

from app.exercises.base import ExerciseResponse
from app.exercises.fill_blank import FillBlankResponse
from app.exercises.match_pairs import MatchPairsResponse
from app.exercises.multiple_choice import MultipleChoiceResponse
from app.exercises.order_steps import OrderStepsResponse
from app.exercises.true_false import TrueFalseResponse
from fake_agent import EXERCISES


def is_right(text: str, *accepted: str) -> bool:
    return FillBlankResponse(text=text).is_correct({"accepted": list(accepted)})


# For each exercise type, its response class and a change that makes a response wrong.
RESPONSES: dict[str, tuple[type[ExerciseResponse], dict]] = {
    "multiple_choice": (MultipleChoiceResponse, {"chosen": [0, 1]}),
    "true_false": (TrueFalseResponse, {"is_true": False}),
    "match_pairs": (MatchPairsResponse, {"matches": [0, 0, 0, 0]}),
    "fill_blank": (FillBlankResponse, {"text": "7"}),
    "order_steps": (OrderStepsResponse, {"order": [0, 1]}),
}


def test_right_response_is_correct_until_it_is_changed() -> None:
    for draft in EXERCISES:
        answer = draft.build().answer
        response_class, change = RESPONSES[draft.type]
        right = response_class.from_answer(answer)
        assert right.is_correct(answer)
        assert not right.model_copy(update=change).is_correct(answer)


@pytest.mark.parametrize(
    ("text", "accepted"),
    [
        ("מרחב המדגם", "מרחב מדגם"),
        ("  מֶרְחָב מדגם. ", "מרחב מדגם"),
        ("Sample-Space", "sample space"),
        ("k עצרת", "k עצרת"),
    ],
)
def test_words_may_differ_in_form(text: str, accepted: str) -> None:
    response = FillBlankResponse(text=text)
    assert response.is_correct({"accepted": [accepted]})
    assert not response.is_misspelled({"accepted": [accepted]})


@pytest.mark.parametrize(
    ("text", "accepted", "is_correct"),
    [
        ("מרחב מדגמ", "מרחב מדגם", True),
        ("sampel space", "sample space", False),
        ("sample spaces", "sample space", True),
        ("זוג", "זוגי", False),
        ("126", "120", False),
        ("x^3", "x^2", False),
    ],
)
def test_one_typo_is_forgiven_in_long_words(
    text: str, accepted: str, is_correct: bool
) -> None:
    response = FillBlankResponse(text=text)
    assert response.is_correct({"accepted": [accepted]}) == is_correct
    if is_correct:
        assert response.is_misspelled({"accepted": [accepted]})


def test_options_can_be_chosen_in_any_order() -> None:
    response = MultipleChoiceResponse(chosen=[2, 0])
    assert response.is_correct({"correct": [0, 2]})


@pytest.mark.parametrize(
    ("text", "accepted"),
    [
        (" 120 ", "5!"),
        ("5!", "120"),
        ("5040", "$7!$"),
        ("5,040", "5040"),
        ("3/60", "\\frac{1}{20}"),
        ("0.05", "$\\frac{1}{20}$"),
        ("5%", "1/20"),
        ("0.33", "1/3"),
        ("0.0167", "1/60"),
        ("1/3", "0.333"),
        ("−2", "-2"),
        ("2π/3", "\\frac{2\\pi}{3}"),
        ("√2", "\\sqrt{2}"),
        ("7!/4!", "210"),
        ("חצי", "חצי"),
        ("N - K", "n-k"),
    ],
)
def test_equal_ways_to_write_an_answer_are_accepted(text: str, accepted: str) -> None:
    assert is_right(text, "another", accepted)


@pytest.mark.parametrize(
    ("text", "accepted"),
    [
        ("", "120"),
        ("121", "120"),
        ("120.5", "120"),
        ("0.3", "1/3"),
        ("0.34", "1/3"),
        ("0.02", "1/60"),
        ("-2", "2"),
        ("שליש", "חצי"),
        ("__import__('os')", "1"),
    ],
)
def test_wrong_answers_are_rejected(text: str, accepted: str) -> None:
    assert not is_right(text, accepted)
