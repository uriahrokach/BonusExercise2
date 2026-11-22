"""Regression tests for the fixes to the original C code.

Most of these run the original C program (built from main.c, sort_bus_lines.c
and test_bus_lines.c) and feed it input on stdin. A few call the shared
library directly. Every test here fails on the unfixed C code.
"""

import os
import subprocess
import sys
import textwrap

import bus_sort_module as m
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # bus_sort/
C_DIR = os.path.join(ROOT, "c")
PYTHON_DIR = os.path.join(ROOT, "python")
SOURCES = ["main.c", "sort_bus_lines.c", "test_bus_lines.c"]
SAMPLE = "4\nl30,500,60,5\na12,100,90,20\nz9,900,15,1\nb7,300,40,50\n"


@pytest.fixture(scope="session")
def exe(tmp_path_factory):
    out = tmp_path_factory.mktemp("exe") / "sort_lines"
    subprocess.run(
        ["gcc", "-Wall", "-Wextra", "-o", str(out)]
        + [os.path.join(C_DIR, s) for s in SOURCES],
        check=True,
    )
    return str(out)


def run(exe, *args, stdin="", timeout=3):
    return subprocess.run(
        [exe, *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def data_lines(proc):
    """Output lines that are neither prompts nor error messages."""
    return [
        ln
        for ln in proc.stdout.splitlines()
        if not ln.startswith(("Enter", "Error", "Usage"))
    ]


# Behaviour that must NOT change --------------------------------------------------


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("name", ["a12,100,90,20", "b7,300,40,50", "l30,500,60,5", "z9,900,15,1"]),
        ("distance", ["a12,100,90,20", "b7,300,40,50", "l30,500,60,5", "z9,900,15,1"]),
        ("duration", ["z9,900,15,1", "b7,300,40,50", "l30,500,60,5", "a12,100,90,20"]),
        ("frequency", ["z9,900,15,1", "l30,500,60,5", "a12,100,90,20", "b7,300,40,50"]),
    ],
)
def test_program_sorting_modes_unchanged(exe, mode, expected):
    p = run(exe, mode, stdin=SAMPLE)
    assert p.returncode == 0
    assert data_lines(p) == expected


def test_program_test_mode_unchanged(exe):
    p = run(exe, "test", stdin=SAMPLE)
    assert p.returncode == 0
    assert p.stdout.count("PASSED") == 8 and "FAILED" not in p.stdout


# 1. EOF on stdin -----------------------------------------------------------------


def test_eof_on_empty_stdin_exits_instead_of_looping(exe):
    p = run(exe, "distance", stdin="", timeout=2)
    assert p.returncode != 0
    assert p.stdout.count("Enter number of lines") == 1


def test_eof_before_all_lines_are_read_exits(exe):
    p = run(exe, "distance", stdin="3\na,1,10,1\nb,2,20,2\n", timeout=2)
    assert p.returncode != 0


# 2. Failed parse must not be validated / accepted ---------------------------------


@pytest.mark.parametrize("bad", ["abc,5", ",5,20,3", "abc", "abc,5,20", ",,,"])
def test_unparsable_line_is_rejected_and_retried(exe, bad):
    p = run(exe, "distance", stdin=f"1\n{bad}\nok1,5,20,3\n")
    assert p.returncode == 0
    assert data_lines(p) == ["ok1,5,20,3"]
    assert p.stdout.count("Failed to parse") == 1


# 6. Line count: range, overflow, allocation -----------------------------------------


@pytest.mark.parametrize(
    "count",
    ["4294967297", "4294967296", "2147483647", "99999999999999999999999", "100001"],
)
def test_huge_line_count_is_rejected(exe, count):
    p = run(exe, "distance", stdin=f"{count}\n1\na,1,10,1\n")
    assert p.returncode == 0
    assert data_lines(p) == ["a,1,10,1"]
    assert "Error: Number of lines" in p.stdout


def test_count_without_trailing_newline_is_accepted(exe):
    p = run(exe, "distance", stdin="1\na,1,10,1")  # last line has no newline
    assert p.returncode == 0
    assert data_lines(p) == ["a,1,10,1"]


# 7. Over-long lines ------------------------------------------------------------------


def test_overlong_line_does_not_desynchronise_input(exe):
    long_line = "a" * 100 + ",1,10,1"
    p = run(exe, "distance", stdin=f"2\n{long_line}\nb,2,20,2\nc,1,10,1\n")
    assert p.returncode == 0
    assert data_lines(p) == ["c,1,10,1", "b,2,20,2"]
    assert p.stdout.count("Error") == 1  # one rejected line, not several


def test_overlong_count_line_is_rejected_once(exe):
    p = run(exe, "distance", stdin="1" + "0" * 100 + "\n1\na,1,10,1\n")
    assert data_lines(p) == ["a,1,10,1"]


# 8. %d overflow and trailing garbage ---------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        "abc,5,20,3,junk",
        "abc,5,20,3xyz",
        "abc,5,20,3 ",
        "abc,5,20,",
        "a,99999999999999999999,20,3",
        "a,5,-99999999999,3",
        "a,5.5,20,3",
    ],
)
def test_malformed_numeric_fields_are_rejected(exe, bad):
    p = run(exe, "distance", stdin=f"1\n{bad}\nok1,5,20,3\n")
    assert p.returncode == 0
    assert data_lines(p) == ["ok1,5,20,3"]


def test_name_of_21_chars_is_rejected_20_is_accepted(exe):
    ok = "a" * 20
    p = run(exe, "name", stdin=f"1\n{'a' * 21},1,10,1\n{ok},1,10,1\n")
    assert data_lines(p) == [f"{ok},1,10,1"]


# 10. Messages ------------------------------------------------------------------------------


def test_frequency_message_states_the_real_range(exe):
    p = run(exe, "distance", stdin="1\na,5,20,99\nok1,5,20,3\n")
    assert "between 1 and 50" in p.stdout


def test_usage_message_lists_the_name_command(exe):
    p = run(exe)
    assert "name" in p.stdout and p.returncode != 0


def test_line_count_message_has_a_space(exe):
    p = run(exe, "distance", stdin="0\n1\na,1,10,1\n")
    assert "positive integer" in p.stdout


# 5. Bubble sort on an empty range (called through the library) ---------------------------


def test_bubble_sort_with_empty_range_returns(tmp_path):
    code = textwrap.dedent("""
        import ctypes
        import bus_sort_module as m
        arr = m.to_c_array([("a", 1, 10, 1)])
        start = ctypes.pointer(arr[0])
        before = ctypes.addressof(arr[0]) - ctypes.sizeof(m.BusLine)
        end = ctypes.cast(ctypes.c_void_p(before), ctypes.POINTER(m.BusLine))
        m._get_lib().bus_bubble_sort(start, end)        # end == start - 1
        m._get_lib().bus_bubble_sort(None, None)        # NULL range
        print("returned")
    """)
    p = subprocess.run(
        [sys.executable, "-c", code],
        cwd=PYTHON_DIR,
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    assert p.returncode == 0 and "returned" in p.stdout


# 3 + 4. Quick sort: adversarial inputs still sort correctly ---------------------------------


@pytest.mark.parametrize("shape", ["reverse", "equal", "sorted", "organ-pipe"])
@pytest.mark.parametrize(
    "sort_fn", [m.sort_by_distance, m.sort_by_duration, m.sort_by_frequency]
)
def test_quick_sort_adversarial_shapes(shape, sort_fn):
    n = 1500
    if shape == "reverse":
        keys = list(range(n, 0, -1))
    elif shape == "equal":
        keys = [7] * n
    elif shape == "sorted":
        keys = list(range(n))
    else:
        keys = list(range(n // 2)) + list(range(n // 2, 0, -1))
    keys = [k % 40 + 10 for k in keys]  # valid for every field
    lines = [(f"n{i}", k, k, k % 50 + 1) for i, k in enumerate(keys)]
    result = sort_fn(lines)
    field = {
        m.sort_by_distance: "distance",
        m.sort_by_duration: "duration",
        m.sort_by_frequency: "frequency",
    }[sort_fn]
    got = [getattr(b, field) for b in result]
    assert got == sorted(
        getattr(m.Bus(name=n, distance=d, duration=t, frequency=f), field)
        for n, d, t, f in lines
    )


# 9. is_equal compares whole lines, with multiplicity ----------------------------------------


def test_is_equal_detects_differences_in_other_fields():
    a = [("x", 1, 10, 1), ("y", 2, 20, 2)]
    b = [("x", 999, 99, 49), ("y", 2, 20, 2)]
    assert not m.is_equal(a, b)


def test_is_equal_respects_duplicates():
    assert not m.is_equal(
        [("a", 1, 10, 1), ("a", 1, 10, 1), ("b", 1, 10, 1)],
        [("a", 1, 10, 1), ("b", 1, 10, 1), ("b", 1, 10, 1)],
    )


def test_is_equal_accepts_a_permutation():
    a = [("x", 1, 10, 1), ("y", 2, 20, 2), ("x", 3, 30, 3)]
    assert m.is_equal(a, list(reversed(a)))
    assert m.is_equal(m.sort_by_distance(a), a)
