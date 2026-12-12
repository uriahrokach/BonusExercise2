from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field

from app.exercises.base import (
    BuiltExercise,
    ExerciseDraft,
    ExerciseResponse,
    Text,
    check_distinct,
    shuffle,
)


class OrderSteps(ExerciseDraft):
    """Put the steps of a proof, derivation or algorithm in order."""

    type: Literal["order_steps"]
    instruction: Text
    steps: Annotated[
        list[Text],
        AfterValidator(check_distinct),
        Field(
            min_length=3,
            max_length=7,
            description="In the correct order, which must be the only possible one",
        ),
    ]

    def build(self) -> BuiltExercise:
        shuffled = shuffle(self.steps)
        # Otherwise the exercise could start out already solved.
        while shuffled == self.steps:
            shuffled = shuffle(self.steps)
        return BuiltExercise(
            payload={"instruction": self.instruction, "steps": shuffled},
            answer={"order": [shuffled.index(step) for step in self.steps]},
        )


class OrderStepsPayload(BaseModel):
    type: Literal["order_steps"]
    instruction: str
    steps: list[str]


class OrderStepsResponse(ExerciseResponse):
    type: Literal["order_steps"] = "order_steps"
    # Positions of the steps as shown, in the order the learner put them.
    order: list[int]

    @classmethod
    def from_answer(cls, answer: dict) -> Self:
        return cls(**answer)
