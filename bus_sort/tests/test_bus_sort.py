"""pytest suite for the Python binding around the C bus-line sorting code.

Expected results in the hand-checked tests are written out by hand, and the
randomized test uses Python's ``sorted()`` as an oracle. None of that lives in
the library itself.
"""

import ctypes
import random
from collections import Counter

import bus_sort_module
import pytest
from bus_sort_module import (
    Bus,
    BusLine,
    LibraryLoadError,
    is_equal,
    is_sorted_by_distance,
    is_sorted_by_duration,
    is_sorted_by_frequency,
    is_sorted_by_name,
    sort_by_distance,
    sort_by_duration,
    sort_by_frequency,
    sort_by_name,
)

# Tuples are (name, distance, duration, frequency).
EXAMPLE = [
    ("l30", 500, 60, 5),
    ("a12", 100, 90, 20),
    ("z9", 900, 15, 1),
    ("b7", 300, 40, 50),
]

# (sort function, field index, name checker, expected names, worked out by hand)
SORTS = [
    (sort_by_name, 0, is_sorted_by_name, ["a12", "b7", "l30", "z9"]),
    (sort_by_distance, 1, is_sorted_by_distance, ["a12", "b7", "l30", "z9"]),
    (sort_by_duration, 2, is_sorted_by_duration, ["z9", "b7", "l30", "a12"]),
    (sort_by_frequency, 3, is_sorted_by_frequency, ["z9", "l30", "a12", "b7"]),
]
SORT_IDS = ["name", "distance", "duration", "frequency"]


def names(buses):
    return [b.name for b in buses]


def as_tuple(bus):
    return (bus.name, bus.distance, bus.duration, bus.frequency)


# 1. Hand-checked example ---------------------------------------------------


@pytest.mark.parametrize("sort_fn,_i,_chk,expected", SORTS, ids=SORT_IDS)
def test_hand_checked_example(sort_fn, _i, _chk, expected):
    assert names(sort_fn(EXAMPLE)) == expected


def test_result_is_bus_objects_with_all_fields():
    result = sort_by_distance(EXAMPLE)
    assert all(isinstance(b, Bus) for b in result)
    assert as_tuple(result[0]) == ("a12", 100, 90, 20)


def test_accepts_bus_objects_as_input():
    buses = [Bus(name=n, distance=d, duration=t, frequency=f) for n, d, t, f in EXAMPLE]
    assert names(sort_by_name(buses)) == ["a12", "b7", "l30", "z9"]


# 2. Already sorted / reversed / single / empty ------------------------------


@pytest.mark.parametrize("sort_fn,_i,_chk,expected", SORTS, ids=SORT_IDS)
def test_already_sorted_is_unchanged(sort_fn, _i, _chk, expected):
    once = sort_fn(EXAMPLE)
    assert sort_fn(once) == once


@pytest.mark.parametrize("sort_fn,_i,_chk,expected", SORTS, ids=SORT_IDS)
def test_reverse_sorted_input(sort_fn, _i, _chk, expected):
    reversed_input = list(reversed(sort_fn(EXAMPLE)))
    assert names(sort_fn(reversed_input)) == expected


@pytest.mark.parametrize("sort_fn,_i,_chk,_e", SORTS, ids=SORT_IDS)
def test_single_element(sort_fn, _i, _chk, _e):
    assert [as_tuple(b) for b in sort_fn([("x1", 1, 10, 1)])] == [("x1", 1, 10, 1)]


@pytest.mark.parametrize("sort_fn,_i,_chk,_e", SORTS, ids=SORT_IDS)
def test_empty_input_returns_empty_list(sort_fn, _i, _chk, _e):
    assert sort_fn([]) == []


def test_two_elements_both_orders():
    assert names(sort_by_distance([("a", 2, 10, 1), ("b", 1, 10, 1)])) == ["b", "a"]
    assert names(sort_by_distance([("b", 1, 10, 1), ("a", 2, 10, 1)])) == ["b", "a"]


# 3. Ties --------------------------------------------------------------------


@pytest.mark.parametrize("sort_fn,idx,_chk,_e", SORTS[1:], ids=SORT_IDS[1:])
def test_ties_in_sort_field(sort_fn, idx, _chk, _e):
    # All three numeric fields are 20 for every line (valid for each field);
    # only the names differ, so every line ties in the sort field.
    data = [("c", 20, 20, 20), ("a", 20, 20, 20), ("b", 20, 20, 20)]
    result = sort_fn(data)
    assert [as_tuple(b)[idx] for b in result] == [20, 20, 20]
    assert Counter(as_tuple(b) for b in result) == Counter(data)


@pytest.mark.parametrize("sort_fn,idx,_chk,_e", SORTS[1:], ids=SORT_IDS[1:])
def test_partial_ties_sorted_by_key(sort_fn, idx, _chk, _e):
    base = [
        ("a", 5, 20, 5),
        ("b", 1, 10, 1),
        ("c", 5, 20, 5),
        ("d", 3, 15, 3),
        ("e", 1, 10, 1),
        ("f", 5, 20, 5),
    ]
    keys = [as_tuple(b)[idx] for b in sort_fn(base)]
    assert keys == sorted(t[idx] for t in base)


def test_duplicate_names_in_name_sort():
    data = [("b", 1, 10, 1), ("a", 2, 20, 2), ("b", 3, 30, 3), ("a", 4, 40, 4)]
    result = sort_by_name(data)
    assert names(result) == ["a", "a", "b", "b"]
    assert Counter(as_tuple(b) for b in result) == Counter(data)


def test_name_sort_is_lexicographic_not_numeric():
    assert names(
        sort_by_name([("10", 1, 10, 1), ("9", 1, 10, 1), ("1", 1, 10, 1)])
    ) == ["1", "10", "9"]


# 4. Invalid input -----------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        ("A1", 1, 10, 1),  # uppercase
        ("a-1", 1, 10, 1),  # punctuation
        ("a b", 1, 10, 1),  # space
        ("ab\n", 1, 10, 1),  # trailing newline
        ("שלום", 1, 10, 1),  # non-ASCII
        ("", 1, 10, 1),  # empty name
        ("a" * 21, 1, 10, 1),  # one char too long
    ],
    ids=["upper", "punct", "space", "newline", "non-ascii", "empty", "too-long"],
)
def test_invalid_name_raises_value_error(bad):
    with pytest.raises(ValueError, match="name"):
        sort_by_name([bad])


def test_name_of_exactly_20_chars_is_valid():
    assert names(sort_by_name([("a" * 20, 1, 10, 1)])) == ["a" * 20]


@pytest.mark.parametrize(
    "bad,field",
    [
        (("a", -1, 10, 1), "distance"),
        (("a", 1001, 10, 1), "distance"),
        (("a", 1, 9, 1), "duration"),
        (("a", 1, 101, 1), "duration"),
        (("a", 1, 10, 0), "frequency"),
        (("a", 1, 10, 51), "frequency"),
    ],
)
def test_out_of_range_raises_value_error(bad, field):
    with pytest.raises(ValueError, match=field):
        sort_by_distance([bad])


@pytest.mark.parametrize(
    "good",
    [
        ("a", 0, 10, 1),
        ("a", 1000, 100, 50),
    ],
)
def test_range_boundaries_are_valid(good):
    assert len(sort_by_distance([good])) == 1


@pytest.mark.parametrize(
    "bad",
    [
        ("a", 1.0, 10, 1),
        ("a", "1", 10, 1),
        ("a", True, 10, 1),
        ("a", None, 10, 1),
        (1, 1, 10, 1),
        (None, 1, 10, 1),
    ],
    ids=["float", "str-int", "bool", "none", "int-name", "none-name"],
)
def test_wrong_field_types_raise_value_error(bad):
    with pytest.raises(ValueError):
        sort_by_distance([bad])


@pytest.mark.parametrize(
    "bad",
    [
        ("a", 1, 10),
        ("a", 1, 10, 1, 1),
        5,
        "abcd",
        None,
        {"name": "a"},
    ],
    ids=["3-fields", "5-fields", "int", "str", "none", "dict"],
)
def test_wrong_item_shape_raises_type_error(bad):
    with pytest.raises(TypeError):
        sort_by_distance([bad])


def test_error_message_names_the_offending_line():
    with pytest.raises(ValueError, match="line 2"):
        sort_by_distance([("a", 1, 10, 1), ("b", 2, 10, 1), ("c", 9999, 10, 1)])


def test_invalid_input_never_reaches_c(monkeypatch):
    def boom():
        raise AssertionError("C library was touched for invalid input")

    monkeypatch.setattr(bus_sort_module, "_get_lib", boom)
    with pytest.raises(ValueError):
        sort_by_name([("a", 1, 10, 1)] * 50 + [("BAD", 1, 10, 1)])


# 5. No mutation, permutation --------------------------------------------------


@pytest.mark.parametrize("sort_fn,_i,_chk,_e", SORTS, ids=SORT_IDS)
def test_input_list_is_not_mutated(sort_fn, _i, _chk, _e):
    data = list(EXAMPLE)
    snapshot = list(EXAMPLE)
    result = sort_fn(data)
    assert data == snapshot
    assert result is not data


@pytest.mark.parametrize("sort_fn,_i,_chk,_e", SORTS, ids=SORT_IDS)
def test_result_is_a_permutation_of_input(sort_fn, _i, _chk, _e):
    result = sort_fn(EXAMPLE)
    assert Counter(as_tuple(b) for b in result) == Counter(EXAMPLE)


def test_accepts_a_generator_as_input():
    assert names(sort_by_name(t for t in EXAMPLE)) == ["a12", "b7", "l30", "z9"]


# C test helpers ---------------------------------------------------------------


@pytest.mark.parametrize("sort_fn,_i,checker,_e", SORTS, ids=SORT_IDS)
def test_is_sorted_helpers(sort_fn, _i, checker, _e):
    assert checker(sort_fn(EXAMPLE))
    assert not checker(list(reversed(sort_fn(EXAMPLE))))
    assert checker([]) and checker([EXAMPLE[0]])


def test_is_equal_helper():
    assert is_equal(sort_by_name(EXAMPLE), EXAMPLE)
    assert not is_equal(EXAMPLE[:3], EXAMPLE)
    assert not is_equal([("q1", 1, 10, 1)] * 4, EXAMPLE)
    assert is_equal([], [])


# 6. Randomized comparison against Python's sorted() ---------------------------


def random_lines(rng, n):
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    return [
        (
            "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 20))),
            rng.randint(0, 1000),
            rng.randint(10, 100),
            rng.randint(1, 50),
        )
        for _ in range(n)
    ]


@pytest.mark.parametrize("seed", range(20))
@pytest.mark.parametrize("sort_fn,idx,_chk,_e", SORTS, ids=SORT_IDS)
def test_random_matches_python_sorted(seed, sort_fn, idx, _chk, _e):
    rng = random.Random(seed)
    data = random_lines(rng, rng.randint(0, 120))
    result = [as_tuple(b) for b in sort_fn(data)]
    # Quick sort is not stable, so compare the sort key and the multiset.
    assert [t[idx] for t in result] == sorted(t[idx] for t in data)
    assert Counter(result) == Counter(data)


@pytest.mark.parametrize("sort_fn,idx,_chk,_e", SORTS[1:], ids=SORT_IDS[1:])
def test_random_with_many_ties_terminates_and_sorts(sort_fn, idx, _chk, _e):
    rng = random.Random(1234)
    data = [
        (
            f"n{i}",
            rng.choice([1, 2, 3]) * 100 if idx == 1 else rng.choice([10, 20]),
            rng.choice([10, 20]),
            rng.choice([1, 2]),
        )
        for i in range(300)
    ]
    result = [as_tuple(b) for b in sort_fn(data)]
    assert [t[idx] for t in result] == sorted(t[idx] for t in data)


# 7. Repeated calls ------------------------------------------------------------


def test_repeated_calls_give_identical_results():
    first = sort_by_distance(EXAMPLE)
    for _ in range(500):
        assert sort_by_distance(EXAMPLE) == first


def test_interleaved_sorts_do_not_share_state():
    for _ in range(100):
        assert names(sort_by_name(EXAMPLE)) == ["a12", "b7", "l30", "z9"]
        assert names(sort_by_frequency(EXAMPLE)) == ["z9", "l30", "a12", "b7"]
        assert names(sort_by_duration(EXAMPLE)) == ["z9", "b7", "l30", "a12"]


def test_many_calls_on_larger_inputs():
    rng = random.Random(99)
    for _ in range(200):
        data = random_lines(rng, 50)
        result = sort_by_distance(data)
        assert is_sorted_by_distance(result)
        assert len(result) == len(data)


# Review fixes: validation bypass, limits, layout, library loading --------------


@pytest.mark.parametrize(
    "kwargs,field",
    [
        ({"name": "a" * 21, "distance": 1, "duration": 10, "frequency": 1}, "name"),
        ({"name": "é", "distance": 1, "duration": 10, "frequency": 1}, "name"),
        ({"name": "a\0b", "distance": 1, "duration": 10, "frequency": 1}, "name"),
        ({"name": "a", "distance": 2**40, "duration": 10, "frequency": 1}, "distance"),
        ({"name": "a", "distance": 1, "duration": -5, "frequency": 1}, "duration"),
    ],
    ids=["21-chars", "non-ascii", "embedded-nul", "int-overflow", "negative"],
)
def test_unvalidated_bus_objects_are_rejected(kwargs, field):
    # model_construct skips pydantic validation; the module must catch it.
    bypass = Bus.model_construct(**kwargs)
    with pytest.raises(ValueError, match=field):
        sort_by_name([bypass])


def test_model_copy_update_bypass_is_rejected():
    good = Bus(name="a", distance=1, duration=10, frequency=1)
    bad = good.model_copy(update={"name": "a" * 21})
    with pytest.raises(ValueError, match="name"):
        sort_by_distance([good, bad])


def test_too_many_lines_rejected(monkeypatch):
    monkeypatch.setattr(bus_sort_module, "MAX_LINES", 5)
    assert len(sort_by_name([("a", 1, 10, 1)] * 5)) == 5
    with pytest.raises(ValueError, match="too many lines"):
        sort_by_name([("a", 1, 10, 1)] * 6)


def test_size_limit_does_not_consume_an_endless_iterable(monkeypatch):
    import itertools

    monkeypatch.setattr(bus_sort_module, "MAX_LINES", 100)
    with pytest.raises(ValueError, match="too many lines"):
        sort_by_name(itertools.repeat(("a", 1, 10, 1)))


def test_struct_layout_matches_the_c_struct():
    assert ctypes.sizeof(BusLine) == 36
    assert BusLine.name.offset == 0 and BusLine.name.size == 21
    assert (
        BusLine.distance.offset,
        BusLine.duration.offset,
        BusLine.frequency.offset,
    ) == (24, 28, 32)


def test_layout_check_raises_import_error_when_wrong(monkeypatch):
    monkeypatch.setattr(
        bus_sort_module,
        "_EXPECTED_LAYOUT",
        {"size": 40, "distance": 24, "duration": 28, "frequency": 32},
    )
    with pytest.raises(ImportError, match="layout"):
        bus_sort_module._check_layout()


def test_bounds_end_is_inclusive_last_element():
    array = bus_sort_module.to_c_array(EXAMPLE)
    start, end = bus_sort_module._bounds(array)
    assert ctypes.addressof(end.contents) - ctypes.addressof(start.contents) == (
        len(EXAMPLE) - 1
    ) * ctypes.sizeof(BusLine)


def test_bounds_of_empty_array_is_an_error():
    with pytest.raises(ValueError):
        bus_sort_module._bounds(bus_sort_module.to_c_array([]))


@pytest.fixture
def fresh_loader(monkeypatch):
    """Make the next call load the library again, and restore afterwards."""
    monkeypatch.setattr(bus_sort_module, "_lib", None)
    yield monkeypatch


def test_missing_library_gives_a_clear_error(fresh_loader, tmp_path):
    fresh_loader.setenv("BUS_SORT_LIB", str(tmp_path / "nope.so"))
    with pytest.raises(LibraryLoadError, match="make"):
        sort_by_name(EXAMPLE)


def test_corrupt_library_gives_a_clear_error(fresh_loader, tmp_path):
    bad = tmp_path / "corrupt.so"
    bad.write_bytes(b"this is not an ELF file")
    fresh_loader.setenv("BUS_SORT_LIB", str(bad))
    with pytest.raises(LibraryLoadError):
        sort_by_name(EXAMPLE)


def test_library_missing_a_symbol_gives_a_clear_error(fresh_loader):
    # libc is a valid shared library, but has none of our functions.
    import ctypes.util

    fresh_loader.setenv("BUS_SORT_LIB", ctypes.util.find_library("c") or "libc.so.6")
    with pytest.raises(LibraryLoadError, match="rebuild|stale|missing"):
        sort_by_name(EXAMPLE)


def test_library_path_is_independent_of_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(bus_sort_module, "_lib", None)
    assert names(sort_by_name(EXAMPLE)) == ["a12", "b7", "l30", "z9"]
