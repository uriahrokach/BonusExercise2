CC ?= gcc
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Wpedantic -Werror

BUBBLE_TARGET = build/bubble_sort_viz
QUICK_TARGET = build/quick_sort_viz

.PHONY: all run run-quick test clean

all: $(BUBBLE_TARGET) $(QUICK_TARGET)

$(BUBBLE_TARGET): bubble_sort_viz.c ../bus_sort/c/sort_bus_lines.h
	mkdir -p build
	$(CC) $(CFLAGS) -o $@ bubble_sort_viz.c

$(QUICK_TARGET): quick_sort_viz.c ../bus_sort/c/sort_bus_lines.h
	mkdir -p build
	$(CC) $(CFLAGS) -o $@ quick_sort_viz.c

run: $(BUBBLE_TARGET)
	./$(BUBBLE_TARGET)

run-quick: $(QUICK_TARGET)
	./$(QUICK_TARGET)

test: $(BUBBLE_TARGET) $(QUICK_TARGET)
	python3 -m pytest -q test_bubble_viz.py test_quick_viz.py

clean:
	rm -rf build
