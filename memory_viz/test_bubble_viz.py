"""Tests verifying the external bubble_sort memory visualization (Part B.4)."""

import ctypes
import subprocess
from pathlib import Path

VIZ_DIR = Path(__file__).resolve().parent
REPO_ROOT = VIZ_DIR.parent
C_SORT_SRC = REPO_ROOT / "bus_sort" / "c" / "sort_bus_lines.c"
VIZ_BIN = VIZ_DIR / "build" / "bubble_sort_viz"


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


def test_default_visualization_steps_and_pointers() -> None:
    """Verify B.4 required elements appear accurately for ['Dan', 'Alice', 'Charlie']."""
    _ensure_built()
    proc = subprocess.run(
        [str(VIZ_BIN)],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    out = proc.stdout

    # Struct layout and stride
    assert "sizeof(BusLine) = 36 bytes (0x24)" in out

    # Fake consecutive addresses (0x1000, 0x1024, 0x1048)
    assert "0x1000" in out
    assert "0x1024" in out
    assert "0x1048" in out

    # Required pointers / indices and events
    for token in (
        "start",
        "end",
        "end - i",
        "j + 1",
        "Step 1",
        "Step 2",
        "Step 3",
        'strcmp("Dan", "Alice")',
        'strcmp("Dan", "Charlie")',
        'strcmp("Alice", "Charlie")',
        "swap_lines(0x1000, 0x1024) triggered!",
        "swap_lines(0x1024, 0x1048) triggered!",
        "Result <= 0: no swap.",
        "Array after swap: [Alice, Dan, Charlie]",
        "Array after swap: [Alice, Charlie, Dan]",
        "Sorted names: [Alice, Charlie, Dan]",
    ):
        assert token in out, f"Missing expected output token: {token}"


def test_matches_original_c_bus_bubble_sort(tmp_path: Path) -> None:
    """Compile original unmodified sort_bus_lines.c and confirm identical sort output."""
    _ensure_built()
    so_path = tmp_path / "liborig_sort.so"
    subprocess.run(
        ["gcc", "-shared", "-fPIC", "-std=c99", str(C_SORT_SRC), "-o", str(so_path)],
        check=True,
    )

    lib = ctypes.CDLL(str(so_path))
    lib.bus_bubble_sort.argtypes = [ctypes.POINTER(BusLine), ctypes.POINTER(BusLine)]
    lib.bus_bubble_sort.restype = None

    sample = [
        (b"Dan", 12, 25, 10),
        (b"Alice", 7, 15, 20),
        (b"Charlie", 20, 30, 5),
    ]
    arr = (BusLine * len(sample))(
        *[BusLine(name=n, distance=d, duration=t, frequency=f) for n, d, t, f in sample]
    )
    lib.bus_bubble_sort(ctypes.pointer(arr[0]), ctypes.pointer(arr[len(sample) - 1]))
    orig_sorted = [row.name.decode("ascii") for row in arr]

    proc = subprocess.run(
        [str(VIZ_BIN)],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    assert f"Sorted names: [{', '.join(orig_sorted)}]" in proc.stdout


def test_custom_cli_inputs() -> None:
    """Verify edge cases: 1 element (0 comparisons) and reverse sorted input."""
    _ensure_built()
    one = subprocess.run(
        [str(VIZ_BIN), "Solo"],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Sorted names: [Solo]" in one.stdout
    assert "Step 1" not in one.stdout

    rev = subprocess.run(
        [str(VIZ_BIN), "Zed", "Mid", "Amy"],
        cwd=VIZ_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Sorted names: [Amy, Mid, Zed]" in rev.stdout
