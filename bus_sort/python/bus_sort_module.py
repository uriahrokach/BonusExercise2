"""Python wrapper layer (ctypes) around the C bus-line sorting code.

The sorting itself is done by the original C functions ``bus_bubble_sort`` and
``bus_quick_sort`` in the shared library (``libbus_sort.so`` on Linux). This
module only replaces the I/O flow of the C ``main()``: instead of prompting on
stdin and printing, it takes a list of bus lines, validates it, hands a C array
to the C code, and returns the sorted result as Python objects.

The compiled library is kept in ``lib/``; rebuild it with ``make`` (see the
Makefile in the bus_sort folder).

Environment variables (both are trusted configuration, never user input):
    BUS_SORT_LIB        explicit path of the shared library to load.
    BUS_SORT_MAX_LINES  maximum number of lines accepted per call.
"""

import ctypes
import enum
import os
import sys
from collections.abc import Iterable, Sequence

from pydantic import BaseModel, ConfigDict, Field, ValidationError

# --- Constants mirroring sort_bus_lines.h and main.c -------------------------

NAME_LEN = 21  # NAME_LEN in sort_bus_lines.h (20 chars + terminating NUL)
MAX_NAME_CHARS = NAME_LEN - 1
MIN_DISTANCE, MAX_DISTANCE = 0, 1000
MIN_DURATION, MAX_DURATION = 10, 100
MIN_FREQUENCY, MAX_FREQUENCY = 1, 50

TEST_SUCCESS = 1  # TEST_SUCCESS in test_bus_lines.h (TEST_FAILURE is 0)

# The C sorts are quadratic on sorted / all-equal input and recurse deeply, so
# an unbounded input could hang the process or overflow the C stack.
MAX_LINES = int(os.environ.get("BUS_SORT_MAX_LINES", "10000"))

_LIB_SUFFIX = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
_LIB_NAME = "libbus_sort" + _LIB_SUFFIX
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # bus_sort/
_LIB_PATH = os.path.join(_ROOT, "lib", _LIB_NAME)
_BUILD_HINT = "run `make` in the bus_sort folder"


class LibraryLoadError(RuntimeError):
    """The C shared library is missing, unreadable, or does not match."""


class SortType(enum.IntEnum):
    """Mirror of the C ``SortType`` enum (same values, same order)."""

    DISTANCE = 0
    DURATION = 1
    FREQUENCY = 2


# --- C struct ----------------------------------------------------------------


class BusLine(ctypes.Structure):
    """Exact mirror of the C ``BusLine`` struct in sort_bus_lines.h."""

    _fields_ = [
        ("name", ctypes.c_char * NAME_LEN),
        ("distance", ctypes.c_int),
        ("duration", ctypes.c_int),
        ("frequency", ctypes.c_int),
    ]


# 21-byte name, 3 bytes of padding, then three 4-byte ints.
_EXPECTED_LAYOUT = {"size": 36, "distance": 24, "duration": 28, "frequency": 32}


def _check_layout() -> None:
    """Fail loudly if the ctypes struct differs from the expected C layout.

    An explicit ``raise`` (not ``assert``) so it also works under ``python -O``.
    """
    actual = {
        "size": ctypes.sizeof(BusLine),
        "distance": BusLine.distance.offset,
        "duration": BusLine.duration.offset,
        "frequency": BusLine.frequency.offset,
    }
    if actual != _EXPECTED_LAYOUT:
        raise ImportError(
            f"BusLine layout {actual} differs from the C struct "
            f"{_EXPECTED_LAYOUT}; refusing to pass it to C"
        )


_check_layout()


# --- Python-side record, validated with pydantic ------------------------------


class Bus(BaseModel):
    """A validated bus line. The rules mirror ``check_bus_line_validity``."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    name: str = Field(min_length=1, max_length=MAX_NAME_CHARS, pattern=r"^[a-z0-9]+$")
    distance: int = Field(ge=MIN_DISTANCE, le=MAX_DISTANCE)
    duration: int = Field(ge=MIN_DURATION, le=MAX_DURATION)
    frequency: int = Field(ge=MIN_FREQUENCY, le=MAX_FREQUENCY)


BusInput = Bus | Sequence  # a Bus, or a (name, distance, duration, frequency)


# --- Loading the shared library (lazy) ------------------------------------------

_lib = None


def _library_path() -> str:
    return os.environ.get("BUS_SORT_LIB") or _LIB_PATH


def _load_library() -> ctypes.CDLL:
    path = _library_path()
    try:
        lib = ctypes.CDLL(path)
        _bind(lib)
    except OSError as err:
        raise LibraryLoadError(f"cannot load {path} ({err}); {_BUILD_HINT}") from err
    except AttributeError as err:
        raise LibraryLoadError(
            f"{path} is missing an expected function ({err}); it may be "
            f"stale, so rebuild it: {_BUILD_HINT}"
        ) from err
    return lib


def _bind(lib: ctypes.CDLL) -> None:
    """Declare argtypes / restype for every C function we call."""
    lib.bus_bubble_sort.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
    lib.bus_bubble_sort.restype = None

    lib.bus_quick_sort.argtypes = [
        ctypes.POINTER(BusLine),
        ctypes.POINTER(BusLine),
        ctypes.c_int,
    ]
    lib.bus_quick_sort.restype = None

    # Test helpers from test_bus_lines.h. They return TEST_SUCCESS (1) or
    # TEST_FAILURE (0), despite what the header comments say.
    for helper in (
        lib.is_sorted_by_distance,
        lib.is_sorted_by_duration,
        lib.is_sorted_by_frequency,
        lib.is_sorted_by_name,
    ):
        helper.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
        helper.restype = ctypes.c_int

    lib.is_equal.argtypes = [ctypes.POINTER(BusLine)] * 4
    lib.is_equal.restype = ctypes.c_int


def _get_lib() -> ctypes.CDLL:
    global _lib
    if _lib is None:
        _lib = _load_library()
    return _lib


# --- Conversions: Python list <-> C array --------------------------------------


def _validation_error(index: int, err: ValidationError) -> ValueError:
    first = err.errors()[0]
    field = ".".join(str(part) for part in first["loc"])
    return ValueError(f"line {index}: {field}: {first['msg']}")


def _to_bus(index: int, item: BusInput) -> Bus:
    """Validate one input item and return it as a ``Bus``.

    A ``Bus`` instance is validated again: instances built with
    ``model_construct`` or changed with ``model_copy(update=...)`` skip
    pydantic's checks, and must never reach C unchecked.
    """
    try:
        if isinstance(item, Bus):
            return Bus.model_validate(item.model_dump())
        if isinstance(item, (str, bytes)) or not isinstance(item, Sequence):
            raise TypeError(
                f"line {index}: expected a Bus or a (name, distance, "
                f"duration, frequency) tuple, got {type(item).__name__}"
            )
        if len(item) != 4:
            raise TypeError(
                f"line {index}: expected 4 fields (name, distance, duration, "
                f"frequency), got {len(item)}"
            )
        name, distance, duration, frequency = item
        return Bus(
            name=name,
            distance=distance,
            duration=duration,
            frequency=frequency,
        )
    except ValidationError as err:
        raise _validation_error(index, err) from err


def _encode_name(index: int, name: str) -> bytes:
    """Second line of defence at the C boundary: the name must fit NAME_LEN
    with its terminating NUL, and contain no NUL of its own."""
    raw = name.encode("ascii")
    if not 1 <= len(raw) <= MAX_NAME_CHARS or b"\0" in raw:
        raise ValueError(f"line {index}: name: not a valid C string")
    return raw


def to_c_array(lines: Iterable[BusInput]):
    """Validate ``lines`` and build a C array of ``BusLine`` from them.

    Python owns the returned ctypes array, so nothing is malloc'ed or freed
    across the Python/C boundary. Raises ``ValueError`` if there are more than
    ``MAX_LINES`` lines (checked while reading, so a huge or endless iterable
    is not consumed).
    """
    buses: list[Bus] = []
    for index, item in enumerate(lines):
        if index >= MAX_LINES:
            raise ValueError(f"too many lines: at most {MAX_LINES} allowed")
        buses.append(_to_bus(index, item))

    array = (BusLine * len(buses))()
    for index, (c_line, bus) in enumerate(zip(array, buses)):
        c_line.name = _encode_name(index, bus.name)
        c_line.distance = bus.distance
        c_line.duration = bus.duration
        c_line.frequency = bus.frequency
    return array


def from_c_array(array) -> list[Bus]:
    """Convert a C array of ``BusLine`` back to a list of ``Bus`` objects."""
    return [
        Bus(
            name=c_line.name.decode("ascii"),
            distance=c_line.distance,
            duration=c_line.duration,
            frequency=c_line.frequency,
        )
        for c_line in array
    ]


def _bounds(array):
    """Return (start, end) pointers; ``end`` is the INCLUSIVE last element.

    This is the single place that builds the pointers handed to C, so the
    inclusive-end convention (end = start + n - 1) is checked here once.
    """
    n = len(array)
    if n == 0:
        raise ValueError("cannot take the bounds of an empty array")
    start = ctypes.pointer(array[0])
    end = ctypes.pointer(array[n - 1])
    distance = ctypes.addressof(end.contents) - ctypes.addressof(start.contents)
    if distance != (n - 1) * ctypes.sizeof(BusLine):
        raise RuntimeError("internal error: bad end pointer for the C call")
    return start, end


def _call_c(func_name: str, array, *extra, empty=None):
    """Call a C function ``func(start, end, *extra)`` on a non-empty array.

    An empty array never reaches C (the C bubble sort underflows on length 0);
    ``empty`` is returned instead.
    """
    if len(array) == 0:
        return empty
    start, end = _bounds(array)
    return getattr(_get_lib(), func_name)(start, end, *extra)


# --- Public API: sorting ---------------------------------------------------------
#
# Every function takes any iterable of lines (``Bus`` objects or
# (name, distance, duration, frequency) tuples) and returns a NEW list of
# ``Bus`` objects. The caller's list is never modified. An empty list returns
# an empty list without calling C.


def _quick_sort(lines: Iterable[BusInput], sort_type: SortType) -> list[Bus]:
    array = to_c_array(lines)
    _call_c("bus_quick_sort", array, int(sort_type))
    return from_c_array(array)


def sort_by_name(lines: Iterable[BusInput]) -> list[Bus]:
    """Sort by name with the C ``bus_bubble_sort``."""
    array = to_c_array(lines)
    _call_c("bus_bubble_sort", array)
    return from_c_array(array)


def sort_by_distance(lines: Iterable[BusInput]) -> list[Bus]:
    """Sort by distance with the C ``bus_quick_sort`` (``DISTANCE``)."""
    return _quick_sort(lines, SortType.DISTANCE)


def sort_by_duration(lines: Iterable[BusInput]) -> list[Bus]:
    """Sort by duration with the C ``bus_quick_sort`` (``DURATION``)."""
    return _quick_sort(lines, SortType.DURATION)


def sort_by_frequency(lines: Iterable[BusInput]) -> list[Bus]:
    """Sort by frequency with the C ``bus_quick_sort`` (``FREQUENCY``)."""
    return _quick_sort(lines, SortType.FREQUENCY)


# --- Public API: the C test helpers ------------------------------------------------
#
# Thin wrappers over test_bus_lines.c, returning bool. An empty list counts as
# sorted (there is nothing out of order).


def _check_sorted(func_name: str, lines: Iterable[BusInput]) -> bool:
    array = to_c_array(lines)
    return _call_c(func_name, array, empty=TEST_SUCCESS) == TEST_SUCCESS


def is_sorted_by_name(lines: Iterable[BusInput]) -> bool:
    return _check_sorted("is_sorted_by_name", lines)


def is_sorted_by_distance(lines: Iterable[BusInput]) -> bool:
    return _check_sorted("is_sorted_by_distance", lines)


def is_sorted_by_duration(lines: Iterable[BusInput]) -> bool:
    return _check_sorted("is_sorted_by_duration", lines)


def is_sorted_by_frequency(lines: Iterable[BusInput]) -> bool:
    return _check_sorted("is_sorted_by_frequency", lines)


def is_equal(
    sorted_lines: Iterable[BusInput], original_lines: Iterable[BusInput]
) -> bool:
    """C ``is_equal``: same length and the same lines (all fields), counting
    duplicates, in any order."""
    sorted_arr = to_c_array(sorted_lines)
    original_arr = to_c_array(original_lines)
    if len(sorted_arr) != len(original_arr):
        return False
    if len(sorted_arr) == 0:
        return True
    s_start, s_end = _bounds(sorted_arr)
    o_start, o_end = _bounds(original_arr)
    result = _get_lib().is_equal(s_start, s_end, o_start, o_end)
    return result == TEST_SUCCESS
