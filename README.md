# Bonus Exercise 2: AI Coding Agents — Python Bindings & Memory Visualization

Course: C/C++ for Practical Algorithmics (67315), winter 2026-2027.  
Team: Uriah Rokach (אוריה רוקח), Yael Chouraqui (יעל שורקי).

## What was implemented

- **Part A (mandatory), warm-up (`fibonacci/`):** a Python `ctypes` binding for `int CFib(int n)` (`fib.c` / `fib.h`), a clean wrapper module (`fib_module.py`), `main.py`, and `pytest` unit and edge-case tests (`test_fib.py`).
- **Part A (mandatory), Exercise 2 (`bus_sort/`):** a Python binding for the Exercise 2 bus-lines sorting code:
  - the original C sorting functions (`bus_bubble_sort`, `bus_quick_sort`, and test helpers in `bus_sort/c/`) are called through a shared library (`ctypes`); the sorting algorithms are **not** reimplemented in Python and `main()` is not wrapped;
  - Python (`bus_sort_module.py`) validates inputs with `pydantic`, checks `BusLine` struct layout, enforces a line limit, and replaces the stdin/stdout I/O flow of C `main()`;
  - comprehensive `pytest` suites (API tests + C regression tests), `valgrind` memory checks, and code-review fixes in C (`main.c`, `sort_bus_lines.c`, `test_bus_lines.c`).
- **Part B (extension, `memory_viz/`):** external text-based C memory and pointer visualizations for the Exercise 2 sorting algorithms (without modifying the original `bus_sort/c/` source):
  - **Bubble sort (`bubble_sort_viz.c`, steps B.1–B.4):** step-by-step memory diagrams for `bus_bubble_sort` showing `BusLine` struct layout (`sizeof(BusLine) = 36` bytes / `0x24`), consecutive fake addresses (`0x1000`, `0x1024`, ...) and real runtime addresses, `start`, inclusive `end`, `end - i`, `j`, `j + 1`, `strcmp` results, and `swap_lines` before/after boxes;
  - **Quick sort (`quick_sort_viz.c`, steps B.5–B.8):** step-by-step trace of `bus_quick_sort` and Lomuto `partition` across recursion depths, tracking `start`, `end` (pivot), `next_slot`, `line`, and `pivot`, preserving consistent fake addresses relative to `arr_base`, guarding `one-past-end` (`pivot + 1`) against dereferencing, and supporting `distance` / `duration` / `frequency` modes with default or custom CLI inputs;
  - **Walkthroughs, code review & parity tests (steps B.1–B.3, B.5–B.6, B.8–B.11):** documented pointer walkthroughs and security/UB reviews (`B1_B3_bubble_sort_walkthrough.md`, `B5_B11_quick_sort_walkthrough.md`), plus `pytest` suites (`test_bubble_viz.py`, `test_quick_viz.py`) that compile and verify parity directly against the unmodified `bus_sort/c/sort_bus_lines.c`.
- **Part C (optional):** _TODO: add Part C extension description and instructions here._

## Folder structure

```text
.
├── README.md
├── .github/workflows/ci.yml                 CI: format, lint, pytest, strict C build, valgrind, Part B viz
├── docs/
│   └── exercise.pdf                         Assignment specification
├── fibonacci/                               Part A warm-up (CFib in C + ctypes binding + pytest)
│   ├── fib.h
│   ├── fib.c
│   ├── fib_module.py
│   ├── main.py
│   ├── test_fib.py
│   └── Makefile
├── bus_sort/                                Part A Exercise 2 (C bus-line sort + Python ctypes wrapper)
│   ├── c/                                   C source & headers (main.c, sort_bus_lines.*, test_bus_lines.*)
│   ├── python/
│   │   ├── bus_sort_module.py               ctypes binding, pydantic validation, and public API
│   │   └── demo.py                          Usage example
│   ├── tests/
│   │   ├── test_bus_sort.py                 Python API tests
│   │   ├── test_c_fixes.py                  Regression tests for the C code fixes
│   │   ├── conftest.py                      Rebuilds the shared library if C sources changed
│   │   └── memcheck.sh                      Runs the C program under valgrind
│   ├── lib/libbus_sort.so                   Prebuilt Linux x86-64 shared library
│   ├── CMakeLists.txt                       Builds the C executable (target MovitEx2)
│   ├── Makefile                             Builds libbus_sort (.so / .dylib on macOS); check/test/run targets
│   ├── pyproject.toml                       Python dependencies (uv), pytest and ruff config
│   └── uv.lock                              Locked dependency versions
└── memory_viz/                              Part B external memory & pointer visualization
    ├── B1_B3_bubble_sort_walkthrough.md     Steps B.1–B.3 pointer analysis & manual trace
    ├── bubble_sort_viz.c                    Step B.4 external visualizer for bus_bubble_sort
    ├── test_bubble_viz.py                   pytest verification for bubble_sort_viz
    ├── B5_B11_quick_sort_walkthrough.md     Steps B.5–B.6 & B.9–B.11 walkthrough and code review
    ├── quick_sort_viz.c                     Step B.7 external visualizer for bus_quick_sort & partition
    ├── test_quick_viz.py                    Step B.8 parity & pointer-address tests vs original C
    └── Makefile                             Strict C99 build (-Wall -Wextra -Wpedantic -Werror) & tests
```

## How to run

### 1. Part A — Warm-up (`fibonacci/`)

From `fibonacci/`:

```bash
make          # builds libfib.so
make run      # runs python3 main.py (prints fib(10) = 55)
make test     # runs pytest on test_fib.py
```

### 2. Part A — Exercise 2 (`bus_sort/`)

See [`bus_sort/README.md`](bus_sort/README.md) for the full guide (Makefile targets, input format, Python API). In short, from `bus_sort/`:

```bash
make setup          # once: uv sync (creates .venv, installs pydantic, pytest, ruff)
make demo           # Python demo
make run MODE=name  # original C program (MODE: distance | duration | frequency | name | test)
make check          # format check + lint + all tests
make memcheck       # C program under valgrind (Linux)
make help           # list all targets
```

The prebuilt `bus_sort/lib/libbus_sort.so` is compiled for **Linux x86-64**. On macOS (where `make` builds `lib/libbus_sort.dylib`), on another platform, or after editing the C code, run `make` in `bus_sort/` (requires `gcc` and `make`).

Using the Python API:

```python
from bus_sort_module import sort_by_name, sort_by_distance, sort_by_duration, sort_by_frequency

lines = [("l30", 500, 60, 5), ("a12", 100, 90, 20)]   # (name, distance, duration, frequency)
print(sort_by_distance(lines))                         # returns a new list of Bus objects
```

Invalid lines raise `ValueError` or `TypeError`. Up to `BUS_SORT_MAX_LINES` lines (default 10,000) are accepted per call.

### 3. Part B — Memory visualization (`memory_viz/`)

From `memory_viz/`:

```bash
make            # builds build/bubble_sort_viz and build/quick_sort_viz with strict C99 flags
make run        # runs bubble_sort_viz on default ["Dan", "Alice", "Charlie"]
make run-quick  # runs quick_sort_viz on default 4-line array (DISTANCE)
make test       # runs pytest on test_bubble_viz.py and test_quick_viz.py
```

Custom inputs via CLI:

```bash
./build/bubble_sort_viz Zed Mid Amy
./build/quick_sort_viz duration Alpha:10:45:5 Beta:20:15:8 Gamma:30:30:2
```

### 4. Part C — Extension

_TODO: add run instructions for Part C._

## Links

- Git repository: https://github.com/uriahrokach/BonusExercise2
- Video (YouTube, public, up to 2 minutes): _TODO: add YouTube link_
