"""Exercise types. To add one, write its module and add it to each union below."""

from typing import Annotated, get_args

from pydantic import Field

from app.exercises.base import ExerciseResponse
from app.exercises.fill_blank import FillBlank, FillBlankPayload, FillBlankResponse
from app.exercises.match_pairs import MatchPairs, MatchPairsPayload, MatchPairsResponse
from app.exercises.multiple_choice import (
    MultipleChoice,
    MultipleChoicePayload,
    MultipleChoiceResponse,
)
from app.exercises.order_steps import OrderSteps, OrderStepsPayload, OrderStepsResponse
from app.exercises.true_false import TrueFalse, TrueFalsePayload, TrueFalseResponse

AnyExercise = MultipleChoice | TrueFalse | MatchPairs | FillBlank | OrderSteps

AnyPayload = Annotated[
    MultipleChoicePayload
    | TrueFalsePayload
    | MatchPairsPayload
    | FillBlankPayload
    | OrderStepsPayload,
    Field(discriminator="type"),
]

AnyResponse = Annotated[
    MultipleChoiceResponse
    | TrueFalseResponse
    | MatchPairsResponse
    | FillBlankResponse
    | OrderStepsResponse,
    Field(discriminator="type"),
]


def build_correct_response(exercise_type: str, answer: dict) -> ExerciseResponse:
    """The right response to an exercise of this type, from its answer key."""
    # AnyResponse is Annotated, so its first argument is the union of the types.
    union = get_args(AnyResponse)[0]
    for response_class in get_args(union):
        if response_class.model_fields["type"].default == exercise_type:
            return response_class.from_answer(answer)
    raise ValueError(f"Unknown exercise type {exercise_type}")
