#ifndef EX2_REPO_TESTBUSLINES_H
#define EX2_REPO_TESTBUSLINES_H
// write only between #define EX2_REPO_TESTBUSLINES_H and #endif //EX2_REPO_TESTBUSLINES_H
#include "sort_bus_lines.h"

#define TEST_SUCCESS 1
#define TEST_FAILURE 0

/**
 * Tests if an array of bus lines is sorted by distance.
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 *
 * @return TEST_SUCCESS if the array is sorted, TEST_FAILURE if not.
 */
int is_sorted_by_distance (const BusLine *start, const BusLine *end);

/**
 * Tests if an array of bus lines is sorted by duration.
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 *
 * @return TEST_SUCCESS if the array is sorted, TEST_FAILURE if not.
 */
int is_sorted_by_duration (const BusLine *start, const BusLine *end);

/**
 * Tests if an array of bus lines is sorted by frequency.
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 *
 * @return TEST_SUCCESS if the array is sorted, TEST_FAILURE if not.
 */
int is_sorted_by_frequency (const BusLine *start, const BusLine *end);

/**
 * Tests if an array of bus lines is sorted by name.
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 *
 * @return TEST_SUCCESS if the array is sorted, TEST_FAILURE if not.
 */
int is_sorted_by_name (const BusLine *start, const BusLine *end);

/**
 * Tests if an original BusLine array and and a sorted BusLine array have the
 * same elements: every field of every line is compared, and a line that
 * appears twice in one array must appear twice in the other.
 *
 * @param start_sorted Pointer to the start of the sorted array.
 * @param end_sorted Pointer to the end of the sorted array.
 * @param start_original Pointer to the start of the original array.
 * @param end_original Pointer to the end of the original array.
 *
 * @return TEST_SUCCESS if the arrays have equal elements, TEST_FAILURE if
 * not.
 */
int is_equal (const BusLine *start_sorted,
              const BusLine *end_sorted,
              const BusLine *start_original,
              const BusLine *end_original);
// write only between #define EX2_REPO_TESTBUSLINES_H and #endif //EX2_REPO_TESTBUSLINES_H
#endif //EX2_REPO_TESTBUSLINES_H
