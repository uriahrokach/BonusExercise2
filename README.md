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
- **Part C (extension of our own, `course_app/`):** a Duolingo-style course-learning web app. Members of a course upload its material (PDF, Word, PowerPoint, Markdown or text); an AI pipeline built on Claude turns each week into 3 to 5 short interactive lessons, and friends learn together:
  - five exercise types (multiple choice, true/false with a reason, match pairs, fill the blank, order the steps), all graded on the server; answer keys never reach the browser before an answer is sent;
  - every AI-written exercise is checked before learners see it: it must cite the course passages it came from, and its arithmetic is recomputed by a safe expression evaluator; flawed exercises are rewritten once or held back;
  - XP, daily streaks, a course map, spaced review of finished lessons (Leitner boxes), friends with per-course privacy, a weekly leaderboard, an activity feed and a weekly challenge of multi-step problems with hints;
  - course owners open and lock phases (weeks) for learners; learners can start any open phase;
  - 203 automated backend tests (pytest against a real PostgreSQL), plus strict type checking and linting of the backend and frontend.

---

## Architecture & Design

How the three parts fit together. They were done in order, since each part is a prerequisite for the next:

```text
  Part A: Python bindings (mandatory)
    fibonacci/   CFib in C ──ctypes──► fib() in Python
    bus_sort/    Exercise 2 sorting in C ──ctypes──► validated Python API
        │
        │  memory_viz/ includes bus_sort/c/sort_bus_lines.h; its tests compile the
        │  unmodified bus_sort/c/sort_bus_lines.c and compare the sorted results
        ▼
  Part B: memory visualization
    memory_viz/  bubble_sort_viz, quick_sort_viz: pointer and memory traces of the Part A sorts
        │
        │  its own idea; it does not reuse the Exercise 2 code
        ▼
  Part C: own extension
    course_app/  course-learning web app (FastAPI, PostgreSQL, React, Claude)
```

### 1. Part A — Warm-up (`fibonacci/`)

```text
  main.py ── fib(10) ──► fib_module.py ─────────────────► libfib.so ──► CFib(n)   (fib.c)
                         ctypes.CDLL, path from __file__    built by make:
                         argtypes = [c_int]                 gcc -shared -fPIC
                         restype  = c_int
  test_fib.py ──► fib_module.fib: base cases, fib(10), bad types (ArgumentError), int wraparound
```

- **Layered separation:** `fib.c` / `fib.h` hold pure C logic (`CFib`), `fib_module.py` encapsulates `ctypes.CDLL` loading (resolved relative to `__file__`) and explicit `argtypes = [ctypes.c_int]` / `restype = ctypes.c_int`, and `main.py` stays completely free of `ctypes` boilerplate.
- **Boundary behavior documented in tests:** `test_fib.py` tests base and recursive cases (`0`, `1`, `10`) alongside FFI edge cases (`ctypes.ArgumentError` on floats/strings, negative inputs, and 32-bit `c_int` wraparound at `2**31`).

### 2. Part A — Bus-Lines Python Binding (`bus_sort/`)

```text
  Python caller (demo.py / pytest / user script)
        │  list / iterable of Bus or (name, distance, duration, frequency)
        ▼
  bus_sort/python/bus_sort_module.py
        ├─ pydantic validation (Bus model) + MAX_LINES limit
        ├─ ABI layout check (sizeof(BusLine) == 36, field offsets)
        ├─ allocates Python-owned (BusLine * n) ctypes array
        │  ctypes CDLL + explicit argtypes/restype (inclusive [start, end])
        ▼
  bus_sort/lib/libbus_sort.{so,dylib}  ◄──── compiled from bus_sort/c/{sort,test}_bus_lines.c
        │  sorts the array in place (bubble sort, quick sort)
        ▼
  sorted structs copied back into new Bus objects; the caller's input is never changed

  bus_sort/c/main.c  ── the original C program, still built on its own (make run MODE=...)
```

- **Keep C algorithms authoritative, replace only `main()` I/O:** The sorting logic (`bus_bubble_sort`, Lomuto `partition`, `bus_quick_sort`, `compare_lines`) and verification helpers (`is_sorted_by_*`, `is_equal`) remain in C (`bus_sort/c/`). Python replaces the interactive stdin/stdout loop in `main.c` with pure functions (`sort_by_name`, `sort_by_distance`, `sort_by_duration`, `sort_by_frequency`) that never mutate the caller's input sequence.
- **Memory ownership across FFI (zero cross-language `malloc`/`free`):** `to_c_array()` allocates a contiguous `(BusLine * n)()` `ctypes` array owned by Python, passes inclusive `(start, end)` pointers (`&arr[0]`, `&arr[n - 1]`) for in-place sorting in C, and `from_c_array()` copies the sorted structs back into immutable `Bus` objects.
- **Defense-in-depth input validation before C:**
  - `Bus` (`pydantic.BaseModel` with `frozen=True, strict=True, extra="forbid"`) enforces the exact C domain rules (`name`: 1–20 chars matching `^[a-z0-9]+$`; `distance`: 0–1000; `duration`: 10–100; `frequency`: 1–50).
  - `_to_bus()` re-validates even pre-built `Bus` objects (blocking `model_construct()` / `model_copy(update=...)` bypasses), and `_encode_name()` re-checks ASCII length and embedded NUL bytes before writing to the C `char[21]` buffer.
  - `to_c_array()` enforces `BUS_SORT_MAX_LINES` (default `10,000`) lazily while iterating, preventing unbounded iterables or adversarial inputs from triggering `O(n^2)` stalls or `O(n)` quicksort stack overflow in C.
- **ABI & pointer-contract guards:**
  - `_check_layout()` runs at import time and raises `ImportError` if `sizeof(BusLine)` (`36`) or field offsets (`distance=24`, `duration=28`, `frequency=32` after `char name[21]` + 3 alignment bytes) do not match the C struct layout.
  - `_call_c()` short-circuits empty inputs in Python so C never receives invalid `[start, start - 1]` bounds, and `_bounds()` verifies that the pointer span equals `(n - 1) * sizeof(BusLine)`.
  - `_get_lib()` loads the OS-appropriate shared library (`.so` on Linux, `.dylib` on macOS, `.dll` on Windows, or `BUS_SORT_LIB` override) lazily on first C call and translates load/symbol errors into `LibraryLoadError`.
- **Hardening in `bus_sort/c/`:** Code-review fixes eliminated before-array pointer UB in `partition` (`next_slot = start` instead of `start - 1`) and `bus_quick_sort` (`if (pivot > start)` guard), prevented `size_t` underflow on empty ranges in `bus_bubble_sort`, fixed `is_equal` to check all 4 fields with multiplicity, and hardened `main.c` against `EOF` loops, `atoi`/`scanf` overflow, and over-long lines.

### 3. Part B — External Memory Visualization (`memory_viz/`)

```text
  bus_sort/c/sort_bus_lines.h ── BusLine, NAME_LEN, SortType (shared, never modified)
        │ #include
        ▼
  bubble_sort_viz.c                         quick_sort_viz.c
  mirrors bus_bubble_sort                   mirrors bus_quick_sort + Lomuto partition
  prints per comparison:                    prints per step and recursion depth:
    start, end, i, j, j + 1,                  start, end (pivot), next_slot, line,
    strcmp result, swap box                   pivot, active/locked cells, swaps
        │                                         │
        └──────────── text memory diagrams ───────┘
          fake addresses 0x1000 + k * 0x24 (sizeof(BusLine) = 36) next to real %p addresses

  test_bubble_viz.py / test_quick_viz.py
    compile the unmodified bus_sort/c/sort_bus_lines.c with gcc, then check that each
    visualizer sorts exactly like it, in every mode, with ties and edge cases
```

- **Strictly non-invasive design:** Both `bubble_sort_viz.c` and `quick_sort_viz.c` include `../bus_sort/c/sort_bus_lines.h` to share `BusLine`, `NAME_LEN`, and `SortType`, while mirroring the exact pointer mechanics (`viz_bus_bubble_sort`, `viz_partition`, `viz_quick_sort_rec`) in standalone executables so `bus_sort/c/` remains untouched.
- **Consistent virtual addresses + real addresses:** Every `BusLine` cell is mapped via `fake_addr()` to readable addresses starting at `0x1000` with stride `sizeof(BusLine) = 36` (`0x24`), displayed alongside real runtime addresses (`%p`). In `quick_sort_viz.c`, `VizContext` anchors `arr_base` and `arr_end` across all recursion depths so cell `[k]` keeps the same address (`0x1000 + k * 0x24`) throughout the entire trace, and `print_full_memory_cells()` labels every cell `(active)` or `(locked)` relative to `[sub_start, sub_end]`.
- **Safe `one-past-end` pointer handling:** When `pivot == end`, the right recursive call receives `start = pivot + 1` (`arr_end + 1`). `safe_name()` verifies `ptr >= arr_base && ptr <= arr_end` before any dereference and prints `(one-past-end, do not dereference)` on base-case returns.
- **CLI safety & automated parity verification:** Custom CLI inputs in `quick_sort_viz.c` are parsed with bounds checks (`NAME_LEN`, `MAX_CUSTOM_LINES`, and `strtol` validation). `test_bubble_viz.py` and `test_quick_viz.py` compile the unmodified `bus_sort/c/sort_bus_lines.c` at test time and assert exact output parity across all sort modes, ties, single-element arrays, already-sorted (`one-past-end`) inputs, and `+0x24` address spacing.

### 4. Part C — Course-learning app (`course_app/`)

```text
  Browser (React + TypeScript)
        │  typed client generated from the API's OpenAPI schema
        ▼
  FastAPI backend ──── PostgreSQL + pgvector (courses, lessons, answers, mastery)
        │                    ▲
        │ files              │ job queue in a Postgres table (no Redis)
        ▼                    │
  MinIO (S3) ◄──────── worker: extract text → chunk → embed (BGE-M3, local)
                              → plan lessons → write exercises → validate → publish
                                        │
                                        ▼
                               Claude (behind typed interfaces in app/agent/)
```

- **AI behind typed interfaces:** each pipeline step (plan a week, write a lesson, review it, write the weekly challenge) takes and returns Pydantic models, so the rest of the app never handles raw model output. Only `app/agent/claude.py` talks to the model, and tests swap in a fake writer (`tests/fake_agent.py`), so the whole pipeline is tested without AI calls.
- **Checks on AI output:** a lesson's exercises must cite the chunks of material they came from (`source_chunk_ids`); `domain/calculator.py` evaluates the arithmetic the model wrote with a whitelist of Python AST nodes (no `eval`) and flags wrong results; a second model call reviews each exercise. Flawed exercises are rewritten once and dropped if still wrong. The tokens of every call are recorded per step, so the owner sees what each phase cost.
- **Server-side grading:** exercises are plugins (`app/exercises/<type>.py`: a schema plus a grader, with a matching React component). The client gets exercises without their answers, and grades come only from the server.
- **Immutable lessons:** a published lesson never changes. A fix creates a new version, and learners keep their progress on the old one.
- **Spaced review (`domain/mastery.py`, `domain/review.py`):** each concept tag sits in one of five Leitner boxes (waits of 1, 3, 7, 14 and 30 days). A finished lesson is due for review at once; right first time moves it up a box, a mistake sends it back to box 1. A review picks up to 3 exercises per due lesson, most overdue first and previously missed ones first. With nothing due, learners can practise their weakest lessons, which earns no XP and only moves a lesson down.
- **Hebrew support:** right-to-left layouts, UTF-8 throughout, and KaTeX for formulas inside Hebrew text.

---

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
├── memory_viz/                              Part B external memory & pointer visualization
    ├── B1_B3_bubble_sort_walkthrough.md     Steps B.1–B.3 pointer analysis & manual trace
    ├── bubble_sort_viz.c                    Step B.4 external visualizer for bus_bubble_sort
    ├── test_bubble_viz.py                   pytest verification for bubble_sort_viz
    ├── B5_B11_quick_sort_walkthrough.md     Steps B.5–B.6 & B.9–B.11 walkthrough and code review
    ├── quick_sort_viz.c                     Step B.7 external visualizer for bus_quick_sort & partition
    ├── test_quick_viz.py                    Step B.8 parity & pointer-address tests vs original C
│   └── Makefile                             Strict C99 build (-Wall -Wextra -Wpedantic -Werror) & tests
└── course_app/                              Part C course-learning app (own git history, merged in)
    ├── README.md                            Full local setup guide
    ├── docker-compose.yml                   PostgreSQL + pgvector and MinIO for local development
    ├── docs/                                Product spec (SPEC.md) and UI mockups
    ├── backend/                             Python 3.13, FastAPI, SQLAlchemy, Alembic (uv)
    │   ├── src/app/api/                     HTTP endpoints
    │   ├── src/app/domain/                  Logic: lessons, grading, XP, review, friends, challenge
    │   ├── src/app/agent/                   Typed AI pipeline steps; claude.py is the only model caller
    │   ├── src/app/exercises/               One file per exercise type: schema + grader
    │   ├── src/app/workers/                 Background worker (extraction, embedding, lesson writing)
    │   ├── alembic/                         Database migrations
    │   └── tests/                           pytest suites (real Postgres via testcontainers)
    └── frontend/                            React, Vite, TypeScript, TanStack Router/Query, Tailwind
        └── src/                             Screens by feature, plus one component per exercise type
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

### 4. Part C — Course-learning app (`course_app/`)

Needs Docker, [uv](https://docs.astral.sh/uv/) and Node 20.19+. The full guide, including the Google sign-in setup, is in [`course_app/README.md`](course_app/README.md). In short:

```bash
cd course_app
docker compose up -d                       # PostgreSQL + pgvector, MinIO
cp backend/.env.example backend/.env       # then fill in the Google OAuth client
```

Then, each in its own terminal:

```bash
cd course_app/backend && uv sync && uv run alembic upgrade head && uv run fastapi dev src/app/main.py
cd course_app/backend && uv run python -m app.workers.main    # first start downloads BGE-M3 (~2.3 GB)
cd course_app/frontend && npm install && npm run dev          # open http://localhost:5173
```

- **Signing in** needs a Google OAuth client whose redirect URI is `http://localhost:5173/api/v1/auth/oauth/google/callback`.
- **Writing lessons** calls Claude: set `CLAUDE_BILLING=api` with an `ANTHROPIC_API_KEY` (paid per use), or `CLAUDE_BILLING=plan` to use the Claude Code sign-in on that computer. Everything else works without either.
- **Tests:** `cd course_app/backend && uv run pytest` (Docker must be running; the tests start their own PostgreSQL and MinIO and make no AI calls). Frontend checks: `cd course_app/frontend && npm run typecheck && npm run build`.

## Links

- Git repository: https://github.com/uriahrokach/BonusExercise2
- Video (YouTube, public, up to 2 minutes): _TODO: add YouTube link_
