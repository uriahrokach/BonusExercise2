import pytest

from app.domain.calculator import calculate, has_result


@pytest.mark.parametrize(
    ("expression", "result"),
    [
        ("factorial(5) / factorial(5 - 2)", "20"),
        ("factorial(51) / factorial(52)", "1/52"),
        ("factorial(1000) / factorial(998)", "999000"),
        ("comb(5, 2) * 0.5**5", "0.3125"),
        ("1 / 3", "0.333"),
        ("-sqrt(16) + 2 * pi / pi", "-2"),
        ("sin(pi)", "0"),
    ],
)
def test_right_results_are_accepted(expression: str, result: str) -> None:
    assert has_result(expression, result)


@pytest.mark.parametrize(
    ("expression", "result"), [("2 * 8", "15"), ("1 / 3", "0.34"), ("1 / 3", "33/100")]
)
def test_wrong_results_are_rejected(expression: str, result: str) -> None:
    assert not has_result(expression, result)


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').getcwd()",
        "(1).__class__",
        "[1][0]",
        "'a' * 3",
        "x + 1",
        "open('a')",
        "1 / 0",
        "9**9**9",
        "factorial(100000)",
        "comb(1.5, 1)",
        "sqrt(-1)",
        "1 +",
        "1+" * 200 + "1",
        "",
    ],
)
def test_anything_but_reasonable_arithmetic_is_refused(expression: str) -> None:
    with pytest.raises(ValueError):
        calculate(expression)
