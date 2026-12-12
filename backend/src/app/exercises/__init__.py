"""Exercise types. To add one, write its module and add it to each union below."""

from typing import Annotated

from pydantic import Field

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
