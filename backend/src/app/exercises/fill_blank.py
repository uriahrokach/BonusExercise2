from typing import Annotated, Literal

from pydantic import AfterValidator, Field

from app.exercises.base import BuiltExercise, ExerciseDraft, Text

BLANK = "___"


def check_one_blank(text: str) -> str:
    if text.count(BLANK) != 1:
        raise ValueError(f"must contain {BLANK} exactly once")
    return text


class FillBlank(ExerciseDraft):
    """Type the missing word, number or formula."""

    type: Literal["fill_blank"]
    text: Annotated[
        Text,
        AfterValidator(check_one_blank),
        Field(description=f"A sentence or formula with {BLANK} for the missing part"),
    ]
    accepted_answers: Annotated[
        list[Text],
        Field(
            min_length=1,
            max_length=8,
            description="Every way a student may reasonably type the answer",
        ),
    ]

    def build(self) -> BuiltExercise:
        return BuiltExercise(
            payload={"text": self.text}, answer={"accepted": self.accepted_answers}
        )
