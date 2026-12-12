from typing import Annotated, Literal

from pydantic import AfterValidator, Field

from app.exercises.base import (
    BuiltExercise,
    ExerciseDraft,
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
