import random
from abc import abstractmethod
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]


class BuiltExercise(BaseModel):
    """An exercise split into what learners see and what only the server knows."""

    payload: dict
    answer: dict


class Calculation(BaseModel):
    """Arithmetic behind an answer, so that code can check it."""

    expression: Text
    result: Text


class ExerciseDraft(BaseModel):
    """An exercise as the AI writes it, with the correct answer marked."""

    explanation: Annotated[
        Text, Field(description="Why the answer is right, shown after a mistake")
    ]
    sources: Annotated[
        list[int],
        Field(min_length=1, description="Numbers of the passages this is based on"),
    ]

    calculations: Annotated[
        list[Calculation],
        Field(description="Every calculation the answer depends on, or an empty list"),
    ]

    @abstractmethod
    def build(self) -> BuiltExercise: ...


def shuffle(items: list[str]) -> list[str]:
    return random.sample(items, len(items))


def check_distinct(items: list[str]) -> list[str]:
    if len(set(items)) < len(items):
        raise ValueError("must all be different")
    return items
