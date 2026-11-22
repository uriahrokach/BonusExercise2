#include "sort_bus_lines.h"

// See full documentation in header file
const BusLine *compare_lines(
    const BusLine *line1, const BusLine *line2, const SortType sort_type
    )
{
    int metric_1 = 0, metric_2 = 0;
    switch (sort_type)
    {
        case FREQUENCY:
            metric_1 = line1->frequency;
            metric_2 = line2->frequency;
            break;
        case DURATION:
            metric_1 = line1->duration;
            metric_2 = line2->duration;
            break;
        case DISTANCE:
            metric_1 = line1->distance;
            metric_2 = line2->distance;
            break;
    }

    if (metric_1 > metric_2)
    {
        return line1;
    }
    if (metric_1 < metric_2)
    {
        return line2;
    }
    return NULL;
}

/**
 * Swap the values of two BusLines.
 *
 * @param line1 pointer to the first line.
 * @param line2 pointer to the second line.
 */
void swap_lines(BusLine *line1, BusLine *line2)
{
    const BusLine tmp = *line1;
    *line1 = *line2;
    *line2 = tmp;
}

// See full documentation in header file
BusLine *partition (BusLine *start, BusLine *end, SortType sort_type)
{
    BusLine *next_slot = start;  // where the next not-larger element goes
    for (BusLine *line = start; line < end; line++)
    {
        const BusLine *result = compare_lines(line, end, sort_type);
        if (result != line)
        {
            swap_lines(line, next_slot);
            next_slot++;
        }
    }

    swap_lines(next_slot, end);
    return next_slot;
}

// See full documentation in header file
void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type)
{
    if (start >= end)
    {
        return;
    }
    BusLine *pivot = partition(start, end, sort_type);
    if (pivot > start)
    {
        bus_quick_sort(start, pivot - 1, sort_type);
    }
    bus_quick_sort(pivot + 1, end, sort_type);
}

// See full documentation in header file
void bus_bubble_sort (BusLine *start, BusLine *end)
{
    if (start == NULL || end < start)
    {
        return;
    }
    size_t length = end - start + 1;
    for (size_t i = 0; i + 1 < length; i++)
    {
        for (BusLine *j = start; j < end - i; j++)
        {
            if (strcmp(j->name, (j + 1)->name) > 0)
            {
                swap_lines(j, j + 1);
            }
        }
    }
}