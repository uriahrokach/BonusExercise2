import ast
import math
import operator
from collections.abc import Callable

MAX_LENGTH = 200
# Keeps counting functions fast. Larger numbers don't appear in course exercises.
MAX_COUNT = 1000

OPERATORS: dict[type[ast.AST], Callable[..., float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: math.pow,
    ast.USub: operator.neg,
}
FUNCTIONS: dict[str, Callable[..., float]] = {
    "sqrt": math.sqrt,
    "exp": math.exp,
    "log": math.log,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
}
COUNTING_FUNCTIONS: dict[str, Callable[..., int]] = {
    "factorial": math.factorial,
    "comb": math.comb,
    "perm": math.perm,
}
CONSTANTS = {"pi": math.pi, "e": math.e}


def calculate(expression: str) -> float:
    """Evaluate arithmetic. Raises ValueError for anything else.

    The text comes from an AI that read uploaded files, so it must never run as code.
    """
    if len(expression) > MAX_LENGTH:
        raise ValueError("The expression is too long")
    try:
        return float(evaluate(ast.parse(expression.strip(), mode="eval").body))
    except (SyntaxError, TypeError, ArithmeticError) as error:
        raise ValueError(f"Can't calculate {expression}") from error


def evaluate(node: ast.expr) -> float:
    match node:
        case ast.Constant(value=int() | float() as number):
            return number
        case ast.Name(id=name) if name in CONSTANTS:
            return CONSTANTS[name]
        case ast.UnaryOp(op=op, operand=operand) if type(op) in OPERATORS:
            return OPERATORS[type(op)](evaluate(operand))
        case ast.BinOp(left=left, op=op, right=right) if type(op) in OPERATORS:
            return OPERATORS[type(op)](evaluate(left), evaluate(right))
        case ast.Call(func=ast.Name(id=name), args=args, keywords=[]):
            return call_function(name, [evaluate(arg) for arg in args])
    raise ValueError(f"Not allowed in a calculation: {ast.unparse(node)}")


def call_function(name: str, values: list[float]) -> float:
    if name in FUNCTIONS:
        return FUNCTIONS[name](*values)
    if name not in COUNTING_FUNCTIONS:
        raise ValueError(f"Unknown function: {name}")
    if any(value > MAX_COUNT for value in values):
        raise ValueError(f"{name} works only up to {MAX_COUNT}")
    return COUNTING_FUNCTIONS[name](*values)


def has_result(expression: str, result: str) -> bool:
    # A result written as a decimal may be rounded. Anything else must be exact.
    tolerance = 0.005 if "." in result else 1e-9
    return math.isclose(
        calculate(expression), calculate(result), rel_tol=tolerance, abs_tol=1e-9
    )
