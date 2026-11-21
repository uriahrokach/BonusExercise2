import ctypes
import pytest
from fib_module import fib


# --- Standard Cases ---
def test_fib_zero():
    assert fib(0) == 0


def test_fib_one():
    assert fib(1) == 1


def test_fib_ten():
    assert fib(10) == 55


# --- Edge Cases ---
def test_fib_negative():
    # Edge Case 1: Negative input
    # Because C code checks `if (n <= 1) return n;`, it returns the negative number as-is
    assert fib(-5) == -5


def test_fib_float_input():
    # Edge Case 2: Float input
    # Because argtypes = [ctypes.c_int], ctypes rejects floats with ArgumentError
    with pytest.raises(ctypes.ArgumentError):
        fib(5.5)


def test_fib_string_input():
    # Edge Case 3: String input
    with pytest.raises(ctypes.ArgumentError):
        fib("10")


def test_fib_large_python_int_input_overflow():
    # Edge Case 4: Python int larger than 32-bit signed INT_MAX (2,147,483,647)
    # 2**31 (2,147,483,648) wraps around to -2,147,483,648 in ctypes.c_int,
    # which then satisfies `n <= 1` in C and returns -2,147,483,648!
    assert fib(2**31) == -2147483648
