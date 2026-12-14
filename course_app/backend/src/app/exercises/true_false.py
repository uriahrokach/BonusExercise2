from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.exercises.base import (
    BuiltExercise,
    ExerciseDraft,
    ExerciseResponse,
    Text,
    check_distinct,
    shuffle,
)


class TrueFalse(ExerciseDraft):
    """Decide whether a statement is true, then choose the reason."""

    type: Literal["true_false"]
    statement: Text
    is_true: bool
    correct_reason: Text
    wrong_reasons: Annotated[list[Text], Field(min_length=1, max_length=3)]

    @model_validator(mode="after")
    def check_reasons(self) -> Self:
        check_distinct([self.correct_reason, *self.wrong_reasons])
        return self

    def build(self) -> BuiltExercise:
        reasons = shuffle([self.correct_reason, *self.wrong_reasons])
        return BuiltExercise(
            payload={"statement": self.statement, "reasons": reasons},
            answer={
                "is_true": self.is_true,
                "reason": reasons.index(self.correct_reason),
            },
        )


class TrueFalsePayload(BaseModel):
    type: Literal["true_false"]
    statement: str
    reasons: list[str]


class TrueFalseResponse(ExerciseResponse):
    type: Literal["true_false"] = "true_false"
    is_true: bool
    reason: int

    @classmethod
    def from_answer(cls, answer: dict) -> Self:
        return cls(**answer)
