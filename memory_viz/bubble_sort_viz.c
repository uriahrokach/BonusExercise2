/*
 * External, educational text-based memory visualization for bus_bubble_sort.
 *
 * This tool mirrors the exact pointer mechanics of bus_bubble_sort() and
 * swap_lines() in ../bus_sort/c/sort_bus_lines.c without modifying or
 * replacing any original C source file.
 */

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "../bus_sort/c/sort_bus_lines.h"

#define FAKE_BASE_ADDR ((size_t) 0x1000U)
#define DEFAULT_LINE_COUNT 3

static size_t fake_addr(const BusLine *base, const BusLine *ptr)
{
    return FAKE_BASE_ADDR + (size_t) (ptr - base) * sizeof(BusLine);
}

static void viz_swap_lines(BusLine *line1, BusLine *line2)
{
    const BusLine tmp = *line1;
    *line1 = *line2;
    *line2 = tmp;
}

static void print_memory_cells(const BusLine *start, const BusLine *end,
                               const BusLine *pass_limit, const BusLine *j)
{
    printf("Memory cells (consecutive BusLine objects, sizeof = %zu bytes = 0x%zX):\n",
           sizeof(BusLine), sizeof(BusLine));
    for (const BusLine *p = start; p <= end; p++)
    {
        ptrdiff_t idx = p - start;
        printf("  [%td] addr=0x%04zX  name=%-9s dist=%-3d dur=%-3d freq=%-2d",
               idx, fake_addr(start, p), p->name,
               p->distance, p->duration, p->frequency);

        int printed_tag = 0;
        if (p == start)
        {
            printf("%sstart", printed_tag ? ", " : "  <-- ");
            printed_tag = 1;
        }
        if (p == end)
        {
            printf("%send", printed_tag ? ", " : "  <-- ");
            printed_tag = 1;
        }
        if (p == pass_limit)
        {
            printf("%send - i", printed_tag ? ", " : "  <-- ");
            printed_tag = 1;
        }
        if (p == j)
        {
            printf("%sj", printed_tag ? ", " : "  <-- ");
            printed_tag = 1;
        }
        if (p == j + 1)
        {
            printf("%sj + 1", printed_tag ? ", " : "  <-- ");
        }
        putchar('\n');
    }
}

static void print_name_list(const char *label, const BusLine *start,
                            const BusLine *end)
{
    printf("%s: [", label);
    for (const BusLine *p = start; p <= end; p++)
    {
        printf("%s%s", p->name, (p < end) ? ", " : "");
    }
    printf("]\n");
}

static void print_swap_diagram(const BusLine *start, const BusLine *a,
                               const BusLine *b, int before)
{
    printf("  %s swap_lines(j, j + 1):\n", before ? "Before" : "After ");
    printf("    0x%04zX [%td] -> { name: \"%-7s\", dist: %d, dur: %d, freq: %d }\n",
           fake_addr(start, a), a - start,
           a->name, a->distance, a->duration, a->frequency);
    printf("    0x%04zX [%td] -> { name: \"%-7s\", dist: %d, dur: %d, freq: %d }\n",
           fake_addr(start, b), b - start,
           b->name, b->distance, b->duration, b->frequency);
}

static void viz_bus_bubble_sort(BusLine *start, BusLine *end)
{
    if (start == NULL || end == NULL || end < start)
    {
        printf("Empty or invalid range: nothing to sort.\n");
        return;
    }

    size_t length = (size_t) (end - start) + 1;
    size_t step = 1;

    printf("=== BusLine Struct Layout ===\n");
    printf("sizeof(BusLine) = %zu bytes (0x%zX)\n", sizeof(BusLine), sizeof(BusLine));
    printf("Offsets: name=%zu, distance=%zu, duration=%zu, frequency=%zu\n",
           offsetof(BusLine, name), offsetof(BusLine, distance),
           offsetof(BusLine, duration), offsetof(BusLine, frequency));
    printf("Note: In bus_sort/c/sort_bus_lines.c, `end` is INCLUSIVE (last element),\n");
    printf("and `i` is a size_t pass counter whose pointer bound is `end - i`.\n");
    print_name_list("Initial array", start, end);
    putchar('\n');

    for (size_t i = 0; i + 1 < length; i++)
    {
        BusLine *pass_limit = end - i;
        printf("--- Outer pass: i = %zu, pass_limit = end - i = 0x%04zX (idx %td) ---\n\n",
               i, fake_addr(start, pass_limit), pass_limit - start);

        for (BusLine *j = start; j < pass_limit; j++)
        {
            printf("Step %zu\n", step++);
            print_memory_cells(start, end, pass_limit, j);

            printf("Pointer & index values:\n");
            printf("  start   = 0x%04zX -> \"%s\" (real addr %p)\n",
                   fake_addr(start, start), start->name, (const void *) start);
            printf("  end     = 0x%04zX -> \"%s\" (inclusive last element, real addr %p)\n",
                   fake_addr(start, end), end->name, (const void *) end);
            printf("  i       = %zu (end - i = 0x%04zX -> \"%s\")\n",
                   i, fake_addr(start, pass_limit), pass_limit->name);
            printf("  j       = 0x%04zX -> \"%s\" (real addr %p)\n",
                   fake_addr(start, j), j->name, (const void *) j);
            printf("  j + 1   = 0x%04zX -> \"%s\" (real addr %p, +0x%zX bytes)\n",
                   fake_addr(start, j + 1), (j + 1)->name,
                   (const void *) (j + 1), sizeof(BusLine));

            int cmp = strcmp(j->name, (j + 1)->name);
            printf("Compare strcmp(j->name, (j + 1)->name): strcmp(\"%s\", \"%s\") = %d\n",
                   j->name, (j + 1)->name, cmp);

            if (cmp > 0)
            {
                printf("Result > 0: swap_lines(0x%04zX, 0x%04zX) triggered!\n",
                       fake_addr(start, j), fake_addr(start, j + 1));
                print_swap_diagram(start, j, j + 1, 1);
                viz_swap_lines(j, j + 1);
                print_swap_diagram(start, j, j + 1, 0);
                print_name_list("Array after swap", start, end);
            }
            else
            {
                printf("Result <= 0: no swap.\n");
                print_name_list("Array unchanged", start, end);
            }
            putchar('\n');
        }
    }

    printf("=== Final sorted array ===\n");
    print_name_list("Sorted names", start, end);
}

int main(int argc, char *argv[])
{
    if (argc > 1)
    {
        if (argc > 17)
        {
            fprintf(stderr, "Usage: %s [up to 16 bus line names]\n", argv[0]);
            return 1;
        }
        BusLine custom[16];
        int count = argc - 1;
        for (int k = 0; k < count; k++)
        {
            if (strlen(argv[k + 1]) >= NAME_LEN)
            {
                fprintf(stderr, "Name '%s' exceeds max length %d\n",
                        argv[k + 1], NAME_LEN - 1);
                return 1;
            }
            memset(&custom[k], 0, sizeof(custom[k]));
            strcpy(custom[k].name, argv[k + 1]);
            custom[k].distance = (k + 1) * 10;
            custom[k].duration = 15 + k * 5;
            custom[k].frequency = 5 + k * 3;
        }
        viz_bus_bubble_sort(custom, custom + count - 1);
        return 0;
    }

    BusLine demo[DEFAULT_LINE_COUNT] = {
        {"Dan", 12, 25, 10},
        {"Alice", 7, 15, 20},
        {"Charlie", 20, 30, 5}
    };
    viz_bus_bubble_sort(demo, demo + DEFAULT_LINE_COUNT - 1);
    return 0;
}
