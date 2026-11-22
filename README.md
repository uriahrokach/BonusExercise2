# Bonus Exercise: Python bindings for the bus-lines sorting code (Exercise 2)

Course: C/C++ for Practical Algorithmics (67315), winter 2026-2027.
Team: _TODO: names_

## What was implemented

- **Part A (mandatory), warm-up:** `fibonacci/`: a Python binding for `int CFib(int n)` with `ctypes`, a wrapper module, and pytest tests.
- **Part A, Exercise 2:** a Python binding for the Exercise 2 bus-lines sorting code (`bus_sort/`):
  - the original C code is called through a shared library (`ctypes`); the sorting is **not** reimplemented in Python and `main()` is not wrapped;
  - Python validates the input (pydantic) and replaces the input/output flow of the C `main()`;
  - tests (pytest), a code review of the C code and of the new code, and the resulting fixes.
- **Parts B and C (optional):** _TODO: not done / describe_

## Folder structure

```
.
├── README.md
├── .github/workflows/ci.yml   CI: format, lint, tests, strict C build, valgrind
├── docs/
│   └── exercise.pdf         the assignment
├── fibonacci/               the warm-up (C function + Python binding + tests)
└── bus_sort/
    ├── c/                   the original Exercise 2 C code (main.c, sort_bus_lines.*, test_bus_lines.*)
    ├── python/
    │   ├── bus_sort_module.py   the ctypes binding and the public API
    │   └── demo.py              small usage example
    ├── tests/
    │   ├── test_bus_sort.py     tests of the Python API
    │   ├── test_c_fixes.py      regression tests for the C fixes (they run the C program)
    │   ├── conftest.py          rebuilds the library if the C code changed
    │   └── memcheck.sh          runs the C program under valgrind
    ├── lib/libbus_sort.so   the compiled shared library (committed, see below)
    ├── CMakeLists.txt       builds the original C program (target MovitEx2)
    ├── Makefile             builds lib/libbus_sort.so; also `make test` and `make format`
    ├── pyproject.toml       Python dependencies (uv), pytest and ruff settings
    └── uv.lock              locked dependency versions
```

## How to run

See [`bus_sort/README.md`](bus_sort/README.md) for the full guide (Makefile targets, input format, Python API). In short, from `bus_sort/`:

```bash
make setup          # once: uv sync (creates .venv, installs pydantic, pytest, ruff)
make demo           # Python demo
make run MODE=name  # the original C program (MODE: distance | duration | frequency | name | test)
make check          # format check + lint + all tests
make memcheck       # the C program under valgrind
make help           # list all targets
```

The compiled library `bus_sort/lib/libbus_sort.so` is included, so no compile step is needed **on Linux x86-64** (it was built in WSL).
On another platform, or after changing the C code, rebuild it with `make` (needs `gcc` and `make`) and commit the new library.
The tests run `make` automatically, which does nothing when the library is up to date.

Using the API:

```python
from bus_sort_module import sort_by_name, sort_by_distance, sort_by_duration, sort_by_frequency

lines = [("l30", 500, 60, 5), ("a12", 100, 90, 20)]   # (name, distance, duration, frequency)
print(sort_by_distance(lines))                         # a new list of Bus objects; the input is not modified
```

Invalid lines raise `ValueError` (bad values, for example a name with capital letters or a distance above 1000) or `TypeError` (wrong shape or type).
At most `BUS_SORT_MAX_LINES` lines (default 10,000) are accepted per call, because the C sorts are quadratic on sorted input.

## Links

- Git repository: _TODO_
- Video (YouTube, up to 2 minutes): _TODO_
