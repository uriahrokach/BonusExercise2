"""Demo: sort a few bus lines with the C code, through the Python module."""

import sys

from bus_sort_module import (
    LibraryLoadError,
    is_equal,
    is_sorted_by_distance,
    sort_by_distance,
    sort_by_duration,
    sort_by_frequency,
    sort_by_name,
)

LINES = [
    ("l30", 500, 60, 5),
    ("a12", 100, 90, 20),
    ("z9", 900, 15, 1),
    ("b7", 300, 40, 50),
]


def show(title, lines):
    print(f"{title}:")
    for bus in lines:
        print(f"  {bus.name},{bus.distance},{bus.duration},{bus.frequency}")


def main():
    show("by name", sort_by_name(LINES))
    show("by distance", sort_by_distance(LINES))
    show("by duration", sort_by_duration(LINES))
    show("by frequency", sort_by_frequency(LINES))
    print("input already sorted by distance?", is_sorted_by_distance(LINES))
    print(
        "sorted result sorted by distance?",
        is_sorted_by_distance(sort_by_distance(LINES)),
    )
    print(
        "same lines (by name) before and after?", is_equal(sort_by_name(LINES), LINES)
    )
    print("empty list ->", sort_by_name([]))

    # Invalid input is reported as an exception, not a retry prompt.
    try:
        sort_by_name([("ok1", 10, 20, 3), ("Bad Name", 10, 20, 3)])
    except ValueError as err:
        print("invalid input ->", err)


if __name__ == "__main__":
    try:
        main()
    except LibraryLoadError as err:
        sys.exit(f"error: {err}")
