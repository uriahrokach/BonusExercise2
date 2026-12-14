from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field, model_validator

from app.exercises.base import (
    BuiltExercise,
    ExerciseDraft,
    ExerciseResponse,
    Text,
    check_distinct,
    shuffle,
)


class MultipleChoice(ExerciseDraft):
    """Choose every correct option."""

    type: Literal["multiple_choice"]
    question: Text
    correct_options: Annotated[list[Text], Field(min_length=1, max_length=3)]
    wrong_options: Annotated[list[Text], Field(min_length=1, max_length=4)]

    @model_validator(mode="after")
    def check_options(self) -> Self:
        check_distinct(self.correct_options + self.wrong_options)
        return self

    def build(self) -> BuiltExercise:
        options = shuffle(self.correct_options + self.wrong_options)
        correct = sorted(options.index(option) for option in self.correct_options)
        return BuiltExercise(
            payload={"question": self.question, "options": options},
            answer={"correct": correct},
        )


class MultipleChoicePayload(BaseModel):
    type: Literal["multiple_choice"]
    question: str
    options: list[str]


class MultipleChoiceResponse(ExerciseResponse):
    type: Literal["multiple_choice"] = "multiple_choice"
    # Positions of the chosen options. The order of choosing doesn't matter.
    chosen: Annotated[list[int], AfterValidator(sorted)]

    @classmethod
    def from_answer(cls, answer: dict) -> Self:
        return cls(chosen=answer["correct"])
