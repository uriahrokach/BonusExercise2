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


class Pair(BaseModel):
    left: Text
    right: Text


class MatchPairs(ExerciseDraft):
    """Connect each item on the left to its partner on the right."""

    type: Literal["match_pairs"]
    instruction: Text
    pairs: Annotated[list[Pair], Field(min_length=3, max_length=6)]

    @model_validator(mode="after")
    def check_pairs(self) -> Self:
        check_distinct([pair.left for pair in self.pairs])
        check_distinct([pair.right for pair in self.pairs])
        return self

    def build(self) -> BuiltExercise:
        right = shuffle([pair.right for pair in self.pairs])
        return BuiltExercise(
            payload={
                "instruction": self.instruction,
                "left": [pair.left for pair in self.pairs],
                "right": right,
            },
            # For each item on the left, the position of its partner.
            answer={"matches": [right.index(pair.right) for pair in self.pairs]},
        )


class MatchPairsPayload(BaseModel):
    type: Literal["match_pairs"]
    instruction: str
    left: list[str]
    right: list[str]


class MatchPairsResponse(ExerciseResponse):
    type: Literal["match_pairs"] = "match_pairs"
    # For each item on the left, the position of its partner.
    matches: list[int]

    @classmethod
    def from_answer(cls, answer: dict) -> Self:
        return cls(**answer)
