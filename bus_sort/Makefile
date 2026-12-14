# Common tasks for the bus_sort project. Run `make help` to list them.
#
# lib/libbus_sort.so (used by the Python binding) is committed so the project
# runs without compiling; run `make` after changing the C code and commit the
# new library. The original C program can also be built with CMake (CLion).
CC ?= gcc
CFLAGS ?= -Wall -Wextra
ifeq ($(shell uname -s),Darwin)
LIB = lib/libbus_sort.dylib
else
LIB = lib/libbus_sort.so
endif
PROGRAM = build/sort_lines
SRC = c/sort_bus_lines.c c/test_bus_lines.c
HDR = c/sort_bus_lines.h c/test_bus_lines.h
PROGRAM_SRC = c/main.c $(SRC)
MODE ?= distance

.DEFAULT_GOAL := all
.PHONY: all help setup demo program run test lint format format-check check memcheck clean

all: $(LIB) ## Build the shared library (libbus_sort.so / .dylib on macOS) for the Python binding

help: ## List the available targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*## "} {printf "  make %-13s %s\n", $$1, $$2}'

$(LIB): $(SRC) $(HDR)
	mkdir -p lib
	$(CC) -shared -fPIC $(CFLAGS) -o $@ $(SRC)

$(PROGRAM): $(PROGRAM_SRC) $(HDR)
	mkdir -p build
	$(CC) $(CFLAGS) -o $@ $(PROGRAM_SRC)

setup: ## Create .venv and install the Python dependencies (uv sync)
	uv sync

demo: $(LIB) ## Run the Python demo (python/demo.py)
	uv run python python/demo.py

program: $(PROGRAM) ## Build the original C program into build/sort_lines

run: $(PROGRAM) ## Run the C program: make run MODE=distance|duration|frequency|name|test
	./$(PROGRAM) $(MODE)

test: $(LIB) ## Run the Python tests
	uv run pytest -q

lint: ## Lint the Python code (ruff check)
	uv run ruff check .

format: ## Format the Python code (ruff format)
	uv run ruff format .

format-check: ## Check the Python formatting without changing files
	uv run ruff format --check .

check: format-check lint test ## Run all Python checks: format, lint and tests

memcheck: ## Run the C program under valgrind (needs valgrind)
	bash tests/memcheck.sh

clean: ## Delete the build output, including lib/libbus_sort.so
	rm -rf build
	rm -f $(LIB)
