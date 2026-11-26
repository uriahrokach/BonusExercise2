CC ?= gcc
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Wpedantic -Werror

TARGET = build/bubble_sort_viz

.PHONY: all run test clean

all: $(TARGET)

$(TARGET): bubble_sort_viz.c ../bus_sort/c/sort_bus_lines.h
	mkdir -p build
	$(CC) $(CFLAGS) -o $@ bubble_sort_viz.c

run: $(TARGET)
	./$(TARGET)

test: $(TARGET)
	python3 -m pytest -q test_bubble_viz.py

clean:
	rm -rf build
