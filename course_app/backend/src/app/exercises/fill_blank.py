import math
import re
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, Field

from app.domain.calculator import calculate
from app.exercises.base import BuiltExercise, ExerciseDraft, ExerciseResponse, Text

BLANK = "___"
# Hebrew vowel marks and cantillation, which learners rarely type.
NIQQUD = "[\u0591-\u05c7]"
# A shorter answer could become a different word with one letter changed.
MIN_TYPO_LENGTH = 5

# Applied in order, to text without spaces.
REWRITES = [
    (r"\$|\\left|\\right|\\[,;!]", ""),
    (r"−", "-"),
    (r"\\cdot|\\times|[·×]", "*"),
    (r"\\pi|π", "pi"),
    (r"\\sqrt|√", "sqrt"),
    (r"(?<=sqrt)(\d+)", r"(\1)"),
    (r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))"),
    (r"\\[dt]?frac(\d)(\d)", r"(\1/\2)"),
    (r"\{", "("),
    (r"\}", ")"),
    (r"\^", "**"),
    # The comma in 5,040.
    (r"(?<=\d),(?=\d{3}(?!\d))", ""),
    (r"(\d+|\([^()]*\))!", r"factorial(\1)"),
    (r"(\d)\\?%", r"\1/100"),
    # The hidden multiplication in 2pi.
    (r"(?<=\d)(?=pi|sqrt)", "*"),
]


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


class FillBlankPayload(BaseModel):
    type: Literal["fill_blank"]
    text: str


class FillBlankResponse(ExerciseResponse):
    type: Literal["fill_blank"] = "fill_blank"
    text: Annotated[str, Field(max_length=200)]

    @classmethod
    def from_answer(cls, answer: dict) -> Self:
        return cls(text=answer["accepted"][0])

    def is_correct(self, answer: dict) -> bool:
        return any(
            is_same(self.text, accepted) or is_close(self.text, accepted)
            for accepted in answer["accepted"]
        )

    def is_misspelled(self, answer: dict) -> bool:
        return not any(is_same(self.text, accepted) for accepted in answer["accepted"])


def is_same(response: str, accepted: str) -> bool:
    if is_words(accepted) and to_words(response) == to_words(accepted):
        return True
    response, accepted = to_expression(response), to_expression(accepted)
    if response == accepted:
        return True
    try:
        given, expected = calculate(response), calculate(accepted)
    except ValueError:
        return False
    return (
        math.isclose(given, expected, abs_tol=1e-9)
        or is_rounded(response, expected)
        or is_rounded(accepted, given)
    )


def is_words(text: str) -> bool:
    """Words, not a number or a formula, where any digit would change the answer."""
    return not re.search(r"[\d\\$=+*/^]", text)


def to_words(text: str) -> str:
    """Words without what doesn't change their meaning, such as "the" in Hebrew."""
    text = re.sub(NIQQUD, "", text.casefold())
    words = re.sub(r"[^\w]+", " ", text).split()
    return " ".join(
        word[1:] if word.startswith("ה") and len(word) > 2 else word for word in words
    )


def is_close(response: str, accepted: str) -> bool:
    """Off by one letter, which is a typo in a long enough answer."""
    if not is_words(accepted) or not is_words(response):
        return False
    given, expected = to_words(response), to_words(accepted)
    return len(expected) >= MIN_TYPO_LENGTH and count_edits(given, expected) <= 1


def count_edits(first: str, second: str) -> int:
    """How many letters to add, remove or change to turn one text into the other."""
    previous = list(range(len(second) + 1))
    for i, letter in enumerate(first, start=1):
        current = [i]
        for j, other in enumerate(second, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (letter != other),
                )
            )
        previous = current
    return previous[-1]


def is_rounded(decimal: str, exact: float) -> bool:
    """Whether a decimal such as 0.33 is a fair way to write a longer number."""
    if not re.fullmatch(r"-?\d*\.\d+", decimal):
        return False
    last_place = 10 ** -len(decimal.split(".")[1])
    # The second limit refuses 0.3 for 1/3.
    return abs(float(decimal) - exact) <= min(last_place, abs(exact) * 0.02)


def to_expression(text: str) -> str:
    """Rewrite an answer, typed or in LaTeX, the way the calculator reads it."""
    text = "".join(text.casefold().split())
    for pattern, replacement in REWRITES:
        text = re.sub(pattern, replacement, text)
    return text
