"""Tests verifying the external quick_sort memory visualization (Part B.7-B.8)."""

import ctypes
import re
import subprocess
from pathlib import Path

import pytest

VIZ_DIR = Path(__file__).resolve().parent
REPO_ROOT = VIZ_DIR.parent
C_SORT_SRC = REPO_ROOT / "bus_sort" / "c" / "sort_bus_lines.c"
QUICK_BIN = VIZ_DIR / "build" / "quick_sort_viz"

SORT_TYPE_ENUM = {"distance": 0, "duration": 1, "frequency": 2}


class BusLine(ctypes.Structure):
    """Exact layout mirror of BusLine in bus_sort/c/sort_bus_lines.h."""

    _fields_ = [
        ("name", ctypes.c_char * 21),
        ("distance", ctypes.c_int),
        ("duration", ctypes.c_int),
        ("frequency", ctypes.c_int),
    ]


def _ensure_built() -> None:
    subprocess.run(["make"], cwd=VIZ_DIR, check=True)


def _run_quick(*args: str) -> str:
    _ensure_built()
    proc = subprocess.run(
        [str(QUICK_BIN), *args],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


@pytest.fixture(scope="module")
def orig_sort_lib(tmp_path_factory: pytest.TempPathFactory) -> ctypes.CDLL:
    """Compile unmodified sort_bus_lines.c once for parity checks."""
    so_path = tmp_path_factory.mktemp("orig_c") / "liborig_quick.so"
    subprocess.run(
        ["gcc", "-shared", "-fPIC", "-std=c99", str(C_SORT_SRC), "-o", str(so_path)],
        check=True,
    )
    lib = ctypes.CDLL(str(so_path))
    lib.bus_quick_sort.argtypes = [
        ctypes.POINTER(BusLine),
        ctypes.POINTER(BusLine),
        ctypes.c_int,
    ]
    lib.bus_quick_sort.restype = None
    return lib


def test_default_quick_sort_trace_and_consistent_addresses() -> None:
    """Verify B.7-B.8 required pointers, recursion steps, and consistent addresses."""
    out = _run_quick()

    assert "sizeof(BusLine) = 36 bytes (0x24)" in out
    assert "SortType: DISTANCE" in out

    # Consistent fake addresses for all 4 elements across the entire run
    for addr in ("0x1000", "0x1024", "0x1048", "0x106C"):
        assert addr in out

    # Verify every memory cell line maps index [k] to exact 0x1000 + k * 0x24
    cell_matches = re.findall(r"\[(\d+)\] addr=(0x[0-9A-F]+)", out)
    assert len(cell_matches) >= 16
    for idx_str, addr_str in cell_matches:
        expected = f"0x{0x1000 + int(idx_str) * 0x24:04X}"
        assert addr_str == expected

    # Verify real runtime addresses also differ by exactly +0x24 per element
    real_start_addrs = re.findall(r"start\s+= 0x1000 -> .*?\(real addr (0x[0-9a-fA-F]+)\)", out)
    real_end_addrs = re.findall(r"end\s+= 0x106C -> .*?\(pivot, real addr (0x[0-9a-fA-F]+)\)", out)
    assert real_start_addrs and real_end_addrs
    assert int(real_end_addrs[0], 16) - int(real_start_addrs[0], 16) == 3 * 36

    # Key algorithmic events from the 4-element trace
    for token in (
        "[depth 0] bus_quick_sort(start=0x1000 [idx 0], end=0x106C [idx 3])",
        "partition returns pivot = 0x1024 -> \"Charlie\" (idx 1)",
        "[depth 1] Base case: start=0x1000 (Alice) >= end=0x1000 (Alice) -> return",
        "[depth 0] Recurse right: [0x1048 .. 0x106C]",
        "Guard: pivot (0x1048) == start (0x1048) -> skip left recursion",
        "[depth 2] Base case: start=0x106C (Bob) >= end=0x106C (Bob) -> return",
        "Sorted result: [Alice(10), Charlie(20), Dan(30), Bob(40)]",
    ):
        assert token in out, f"Missing expected output token: {token}"


def test_one_past_end_never_dereferenced_when_pivot_at_end() -> None:
    """When input is already sorted, pivot == end so right recursion starts at end + 1."""
    out = _run_quick(
        "distance",
        "Alpha:10:20:5",
        "Beta:20:30:6",
        "Gamma:30:40:7",
    )
    assert "(one-past-end, do not dereference)" in out
    assert "Sorted result: [Alpha(10), Beta(20), Gamma(30)]" in out


@pytest.mark.parametrize("mode", ["distance", "duration", "frequency"])
@pytest.mark.parametrize(
    "lines",
    [
        [("Dan", 30, 25, 10), ("Alice", 10, 15, 20), ("Bob", 40, 35, 5), ("Charlie", 20, 30, 8)],
        [("DupA", 15, 40, 2), ("DupB", 15, 10, 9), ("DupC", 15, 25, 2), ("Solo", 5, 50, 1)],
        [("Zed", 90, 80, 70), ("Mid", 50, 40, 30), ("Amy", 10, 10, 10)],
        [("Single", 42, 18, 7)],
    ],
)
def test_matches_original_c_bus_quick_sort(
    orig_sort_lib: ctypes.CDLL, mode: str, lines: list[tuple[str, int, int, int]]
) -> None:
    """Compare visualization sorted output against unmodified sort_bus_lines.c."""
    arr = (BusLine * len(lines))(
        *[BusLine(name=n.encode("ascii"), distance=d, duration=t, frequency=f) for n, d, t, f in lines]
    )
    orig_sort_lib.bus_quick_sort(
        ctypes.pointer(arr[0]),
        ctypes.pointer(arr[len(lines) - 1]),
        SORT_TYPE_ENUM[mode],
    )
    field_idx = {"distance": "distance", "duration": "duration", "frequency": "frequency"}[mode]
    expected_items = [f"{r.name.decode('ascii')}({getattr(r, field_idx)})" for r in arr]

    cli_specs = [f"{n}:{d}:{t}:{f}" for n, d, t, f in lines]
    out = _run_quick(mode, *cli_specs)
    assert f"Sorted result: [{', '.join(expected_items)}]" in out


def test_rejects_invalid_cli_arguments() -> None:
    """Verify invalid SortType or malformed specs fail cleanly with exit code 1."""
    _ensure_built()
    bad_mode = subprocess.run(
        [str(QUICK_BIN), "name"],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
    )
    assert bad_mode.returncode == 1

    bad_spec = subprocess.run(
        [str(QUICK_BIN), "distance", "broken_spec"],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
    )
    assert bad_spec.returncode == 1
