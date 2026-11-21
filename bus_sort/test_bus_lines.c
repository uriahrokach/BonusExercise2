#include <stdbool.h>

#include "test_bus_lines.h"
#include "sort_bus_lines.h"

/**
 * Tests if an array of bus lines is sorted by a certain type.
 *
 * @param start Pointer to the start of the array.
 * @param end Pointer to the end of the array.
 * @param type - the sorting type to test by.
 *
 * @return EXIT_SUCCESS if the array is sorted, EXIT_FAILURE if not.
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

// See full documentation in header file
int is_equal (const BusLine *start_sorted,
              const BusLine *end_sorted,
              const BusLine *start_original,
              const BusLine *end_original)
{
    if (end_sorted - start_sorted != end_original - start_original)
    {
        return TEST_FAILURE;
    }

    for (const BusLine *i = start_original; i <= end_original; i++)
    {
        bool i_exists = false;
        for (const BusLine *j = start_sorted; j <= end_sorted; j++)
        {
            if (strcmp(i->name, j->name) == 0)
            {
                i_exists = true;
            }
        }
        if (!i_exists)
        {
            return TEST_FAILURE;
        }
    }
    return TEST_SUCCESS;
}
