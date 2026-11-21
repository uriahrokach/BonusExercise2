#ifndef EX2_REPO_SORTBUSLINES_H
#define EX2_REPO_SORTBUSLINES_H
// write only between #define EX2_REPO_SORTBUSLINES_H and #endif //EX2_REPO_SORTBUSLINES_H
#include <string.h>
#define NAME_LEN 21

/**
 * A struct representing bus lines.
 */
typedef struct BusLine
{
    char name[NAME_LEN];
    int distance, duration, frequency;
} BusLine;

/**
 * Sorting types for the bus_quick_sort function.
 */
typedef enum SortType
{
    DISTANCE,
    DURATION,
    FREQUENCY
} SortType;

/**
 * Sorts an array of bus lines in a bubble sort method. (average time
 * complexity O(n^2).
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 */
void bus_bubble_sort (BusLine *start, BusLine *end);

/**
 * Sorts an array of bus lines in a quick sort method. (average time complexity
 * O(nlog(n)).
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 * @param sort_type The sorting type to sort by.
 */
void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type);

/**
 * Compares two bus lines based on a sorting type.
 *
 * @param line1 - pointer to the first line to compare.
 * @param line2 - pointer to the second line to compare.
 * @param sort_type - the type of sorting to compare by.
 *
 * @return the pointer to the bus which has the larger sort_type, or the first
 *         line if they are equal.
 */
const BusLine *compare_lines(
    const BusLine *line1, const BusLine *line2, SortType sort_type
    );

/**
 * Partitions an array of bus lines by its pivot element - chooses the end
 * as its pivot index, then separate all larger numbers to the right, and all
 * smaller numbers to the left.
 *
 * @param start pointer to the start of the array.
 * @param end pointer to the end of the array.
 * @param sort_type the sorting type to partition by.
 *
 * @return pointer to the pivot element of the array.
 */
BusLine *partition (BusLine *start, BusLine *end, SortType sort_type);
#endif //EX2_REPO_SORTBUSLINES_H
