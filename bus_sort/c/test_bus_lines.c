#include <stdbool.h>
#include <stdlib.h>

#include "test_bus_lines.h"
#include "sort_bus_lines.h"

/**
 * Tests if an array of bus lines is sorted by a certain type.
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 * @param type - the sorting type to test by.
 *
 * @return TEST_SUCCESS if the array is sorted, TEST_FAILURE if not.
 */
int is_sorted_by_type (const BusLine *start, const BusLine *end,
                       const SortType type)
{
    for (const BusLine *i = start; i < end ; i++)
    {
        const BusLine *result = compare_lines(i, i + 1, type);
        if (result != NULL && result != i + 1)
        {
            return TEST_FAILURE;
        }
    }
    return TEST_SUCCESS;
}

// See full documentation in header file
int is_sorted_by_distance (const BusLine *start, const BusLine *end)
{
    return is_sorted_by_type(start, end, DISTANCE);
}

// See full documentation in header file
int is_sorted_by_duration (const BusLine *start, const BusLine *end)
{
    return is_sorted_by_type(start, end, DURATION);
}

// See full documentation in header file
int is_sorted_by_frequency (const BusLine *start, const BusLine *end)
{
    return is_sorted_by_type(start, end, FREQUENCY);
}

// See full documentation in header file
int is_sorted_by_name (const BusLine *start, const BusLine *end)
{
    for (const BusLine *i = start; i < end; i++)
    {
        if (strcmp((i + 1)->name, i->name) < 0)
        {
            return TEST_FAILURE;
        }
    }
    return TEST_SUCCESS;
}

/**
 * Checks if two bus lines are identical in all of their fields.
 */
static bool same_line (const BusLine *a, const BusLine *b)
{
    return strcmp(a->name, b->name) == 0 && a->distance == b->distance
        && a->duration == b->duration && a->frequency == b->frequency;
}

// See full documentation in header file
int is_equal (const BusLine *start_sorted,
              const BusLine *end_sorted,
              const BusLine *start_original,
              const BusLine *end_original)
{
    const size_t count = end_original - start_original + 1;
    if ((size_t) (end_sorted - start_sorted + 1) != count)
    {
        return TEST_FAILURE;
    }

    bool *used = calloc(count, sizeof(bool));
    if (used == NULL)
    {
        return TEST_FAILURE;
    }
    for (size_t i = 0; i < count; i++)
    {
        bool found = false;
        for (size_t j = 0; j < count && !found; j++)
        {
            if (!used[j] && same_line(start_original + i, start_sorted + j))
            {
                used[j] = true;
                found = true;
            }
        }
        if (!found)
        {
            free(used);
            return TEST_FAILURE;
        }
    }
    free(used);
    return TEST_SUCCESS;
}
