# bus_sort

Exercise 2 (sorting bus lines, in C) with a Python binding on top of it.
The sorting is done by the original C code; Python calls it through a shared library (`ctypes`).

## Quick start

```bash
make setup     # once: creates .venv and installs the Python dependencies (needs uv)
make demo      # runs the Python demo
make check     # format check + lint + all tests
```

The compiled library `lib/libbus_sort.so` is included, so nothing has to be compiled on Linux x86-64.
On macOS (`make` builds `lib/libbus_sort.dylib`), another platform, or after changing the C code, run `make` (needs `gcc`). Commit `lib/libbus_sort.so` when updating the Linux build.

## Makefile targets

Run `make help` to see this list in the terminal.

| Target | What it does |
|---|---|
| `make` (or `make all`) | Builds the shared library `lib/libbus_sort.so`. Does nothing if it is up to date. |
| `make setup` | `uv sync`: creates `.venv` and installs the dependencies from `uv.lock`. |
| `make demo` | Runs `python/demo.py`. |
| `make program` | Builds the original C program into `build/sort_lines`. |
| `make run MODE=distance` | Builds and runs the C program. `MODE` is `distance`, `duration`, `frequency`, `name` or `test` (default `distance`). Input is read from stdin. |
| `make test` | Runs the Python tests (`pytest`). |
| `make lint` | Lints the Python code (`ruff check`). |
| `make format` | Formats the Python code (`ruff format`). |
| `make format-check` | Checks the formatting without changing files. |
| `make check` | Runs `format-check`, `lint` and `test`. |
| `make memcheck` | Runs the C program under valgrind on valid and hostile inputs (needs valgrind). |
| `make clean` | Deletes `build/` **and** `lib/libbus_sort.so`. Run `make` afterwards to restore the library. |

## Running the C program

```bash
make run MODE=distance
```

The program asks for the number of lines (1 to 100,000), then one line per bus in the form
`name,distance,duration,frequency`, and prints the lines sorted by the chosen field. For example:

```bash
printf '2\nl30,500,60,5\na12,100,90,20\n' | make run MODE=distance
```

| Field | Rule |
|---|---|
| name | 1 to 20 characters, lowercase letters and digits only |
| distance | integer, 0 to 1000 |
| duration | integer, 10 to 100 |
| frequency | integer, 1 to 50 |

An invalid line is rejected with a message and the program asks for it again.
If the input ends before all lines were read, the program exits with status 1.
`MODE=test` sorts the input by every field and checks the results.

## Using the Python API

```python
from bus_sort_module import (
    sort_by_name,
    sort_by_distance,
    sort_by_duration,
    sort_by_frequency,
)

lines = [
    ("l30", 500, 60, 5),
    ("a12", 100, 90, 20),
]  # (name, distance, duration, frequency)
print(sort_by_distance(lines))  # a new list of Bus objects; `lines` is unchanged
```

Run it from this folder with `PYTHONPATH=python uv run python your_script.py`.

- Sorting by name uses the C bubble sort. The other fields use the C quick sort.
- Invalid input raises `ValueError` (bad value, for example a name with capital letters) or `TypeError` (wrong shape or type).
  The message names the offending line, e.g. `line 1: name: String should match pattern '^[a-z0-9]+$'`.
- An empty list returns an empty list.
- `is_sorted_by_name`, `is_sorted_by_distance`, `is_sorted_by_duration`, `is_sorted_by_frequency` and `is_equal` expose the C test helpers.
- At most `BUS_SORT_MAX_LINES` lines (default 10,000) are accepted per call, because the C sorts are slow on already sorted input.
- `BUS_SORT_LIB` can point to another build of the shared library.

## Folder structure

```
bus_sort/
├── c/             the original Exercise 2 C code (main.c, sort_bus_lines.*, test_bus_lines.*)
├── python/
│   ├── bus_sort_module.py   the ctypes binding and public API
│   └── demo.py              usage example
├── tests/
│   ├── test_bus_sort.py     tests of the Python API
│   ├── test_c_fixes.py      regression tests for the C code (they run the C program)
│   ├── conftest.py          rebuilds the library before the tests
│   └── memcheck.sh          valgrind checks
├── lib/libbus_sort.so       the compiled shared library (committed)
├── build/                   output of `make program` (not committed)
├── Makefile                 the tasks above
├── CMakeLists.txt           builds the C program with CMake (target MovitEx2)
├── pyproject.toml           Python dependencies (uv), pytest and ruff settings
└── uv.lock                  locked dependency versions
```
