/*
 * External, educational text-based memory visualization for bus_quick_sort
 * and partition.
 *
 * Mirrors the exact pointer mechanics of compare_lines(), swap_lines(),
 * partition(), and bus_quick_sort() in ../bus_sort/c/sort_bus_lines.c
 * without modifying or replacing any original C source file.
 */

#include <errno.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../bus_sort/c/sort_bus_lines.h"

#define FAKE_BASE_ADDR ((size_t) 0x1000U)
#define DEFAULT_LINE_COUNT 4
#define MAX_CUSTOM_LINES 16

typedef struct VizContext
{
    const BusLine *arr_base;
    const BusLine *arr_end;
    SortType sort_type;
    size_t step;
} VizContext;

static const char *sort_type_name(SortType sort_type)
{
    switch (sort_type)
    {
        case DISTANCE:
            return "DISTANCE";
        case DURATION:
            return "DURATION";
        case FREQUENCY:
            return "FREQUENCY";
    }
    return "UNKNOWN";
}

static int metric_value(const BusLine *line, SortType sort_type)
{
    switch (sort_type)
    {
        case DISTANCE:
            return line->distance;
        case DURATION:
            return line->duration;
        case FREQUENCY:
            return line->frequency;
    }
    return 0;
}

static size_t fake_addr(const VizContext *ctx, const BusLine *ptr)
{
    ptrdiff_t offset = ptr - ctx->arr_base;
    if (offset < 0)
    {
        return FAKE_BASE_ADDR;
    }
    return FAKE_BASE_ADDR + (size_t) offset * sizeof(BusLine);
}

static int in_bounds(const VizContext *ctx, const BusLine *ptr)
{
    return ptr != NULL && ptr >= ctx->arr_base && ptr <= ctx->arr_end;
}

static const char *safe_name(const VizContext *ctx, const BusLine *ptr)
{
    if (in_bounds(ctx, ptr))
    {
        return ptr->name;
    }
    if (ptr == ctx->arr_end + 1)
    {
        return "(one-past-end, do not dereference)";
    }
    return "(out-of-bounds, do not dereference)";
}

static void viz_swap_lines(BusLine *line1, BusLine *line2)
{
    const BusLine tmp = *line1;
    *line1 = *line2;
    *line2 = tmp;
}

static const BusLine *viz_compare_lines(const BusLine *line1,
                                        const BusLine *line2,
                                        SortType sort_type)
{
    int metric_1 = metric_value(line1, sort_type);
    int metric_2 = metric_value(line2, sort_type);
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

static void print_name_summary(const char *label, const VizContext *ctx)
{
    printf("%s: [", label);
    for (const BusLine *p = ctx->arr_base; p <= ctx->arr_end; p++)
    {
        printf("%s(%d)%s", p->name, metric_value(p, ctx->sort_type),
               (p < ctx->arr_end) ? ", " : "");
    }
    printf("]\n");
}

static void print_full_memory_cells(const VizContext *ctx,
                                    const BusLine *sub_start,
                                    const BusLine *sub_end,
                                    const BusLine *next_slot,
                                    const BusLine *line,
                                    const BusLine *pivot_ptr)
{
    printf("Memory cells (consistent addresses from arr_base = 0x%04zX):\n",
           FAKE_BASE_ADDR);
    for (const BusLine *p = ctx->arr_base; p <= ctx->arr_end; p++)
    {
        ptrdiff_t idx = p - ctx->arr_base;
        const char *scope = (p >= sub_start && p <= sub_end) ? "active" : "locked";
        printf("  [%td] addr=0x%04zX (%s) name=%-8s dist=%-3d dur=%-3d freq=%-2d",
               idx, fake_addr(ctx, p), scope, p->name,
               p->distance, p->duration, p->frequency);

        int tagged = 0;
        if (p == sub_start)
        {
            printf("%sstart", tagged ? ", " : "  <-- ");
            tagged = 1;
        }
        if (p == sub_end)
        {
            printf("%send", tagged ? ", " : "  <-- ");
            tagged = 1;
        }
        if (p == next_slot)
        {
            printf("%snext_slot", tagged ? ", " : "  <-- ");
            tagged = 1;
        }
        if (p == line)
        {
            printf("%sline", tagged ? ", " : "  <-- ");
            tagged = 1;
        }
        if (p == pivot_ptr)
        {
            printf("%spivot", tagged ? ", " : "  <-- ");
        }
        putchar('\n');
    }
}

static void print_swap_box(const VizContext *ctx, const char *reason,
                           const BusLine *a, const BusLine *b, int before)
{
    printf("  %s %s:\n", before ? "Before" : "After ", reason);
    printf("    0x%04zX [%td] -> { name: \"%-7s\", %s=%d }\n",
           fake_addr(ctx, a), a - ctx->arr_base, a->name,
           sort_type_name(ctx->sort_type), metric_value(a, ctx->sort_type));
    printf("    0x%04zX [%td] -> { name: \"%-7s\", %s=%d }\n",
           fake_addr(ctx, b), b - ctx->arr_base, b->name,
           sort_type_name(ctx->sort_type), metric_value(b, ctx->sort_type));
}

static BusLine *viz_partition(VizContext *ctx, BusLine *start, BusLine *end,
                              size_t depth)
{
    BusLine *next_slot = start;
    printf("[depth %zu] partition(start=0x%04zX [idx %td], end=0x%04zX [idx %td], %s)\n",
           depth, fake_addr(ctx, start), start - ctx->arr_base,
           fake_addr(ctx, end), end - ctx->arr_base,
           sort_type_name(ctx->sort_type));
    printf("  Pivot element at end = 0x%04zX -> \"%s\" (%s=%d)\n\n",
           fake_addr(ctx, end), end->name,
           sort_type_name(ctx->sort_type), metric_value(end, ctx->sort_type));

    for (BusLine *line = start; line < end; line++)
    {
        printf("Step %zu (depth %zu, partition scan)\n", ctx->step++, depth);
        print_full_memory_cells(ctx, start, end, next_slot, line, end);

        printf("Pointer values:\n");
        printf("  start     = 0x%04zX -> \"%s\" (real addr %p)\n",
               fake_addr(ctx, start), start->name, (const void *) start);
        printf("  end       = 0x%04zX -> \"%s\" (pivot, real addr %p)\n",
               fake_addr(ctx, end), end->name, (const void *) end);
        printf("  next_slot = 0x%04zX -> \"%s\" (real addr %p)\n",
               fake_addr(ctx, next_slot), next_slot->name,
               (const void *) next_slot);
        printf("  line      = 0x%04zX -> \"%s\" (real addr %p)\n",
               fake_addr(ctx, line), line->name, (const void *) line);

        const BusLine *result = viz_compare_lines(line, end, ctx->sort_type);
        int lhs = metric_value(line, ctx->sort_type);
        int rhs = metric_value(end, ctx->sort_type);
        const char *cmp_desc = (result == line)
            ? "line (line > pivot)"
            : ((result == end) ? "end (line < pivot)" : "NULL (equal)");
        printf("Compare compare_lines(line, end, %s): %d vs %d -> %s\n",
               sort_type_name(ctx->sort_type), lhs, rhs, cmp_desc);

        if (result != line)
        {
            if (line == next_slot)
            {
                printf("Result != line: self-swap swap_lines(0x%04zX, 0x%04zX), "
                       "then next_slot++ (0x%04zX -> 0x%04zX)\n",
                       fake_addr(ctx, line), fake_addr(ctx, next_slot),
                       fake_addr(ctx, next_slot), fake_addr(ctx, next_slot + 1));
            }
            else
            {
                printf("Result != line: swap_lines(0x%04zX, 0x%04zX), "
                       "then next_slot++ (0x%04zX -> 0x%04zX)\n",
                       fake_addr(ctx, line), fake_addr(ctx, next_slot),
                       fake_addr(ctx, next_slot), fake_addr(ctx, next_slot + 1));
                print_swap_box(ctx, "swap_lines(line, next_slot)",
                               line, next_slot, 1);
            }
            viz_swap_lines(line, next_slot);
            if (line != next_slot)
            {
                print_swap_box(ctx, "swap_lines(line, next_slot)",
                               line, next_slot, 0);
            }
            next_slot++;
            print_name_summary("Array after step", ctx);
        }
        else
        {
            printf("Result == line: no swap, next_slot stays at 0x%04zX\n",
                   fake_addr(ctx, next_slot));
            print_name_summary("Array unchanged", ctx);
        }
        putchar('\n');
    }

    printf("Step %zu (depth %zu, final pivot placement)\n", ctx->step++, depth);
    print_full_memory_cells(ctx, start, end, next_slot, NULL, end);
    printf("Final pivot swap: swap_lines(next_slot=0x%04zX, end=0x%04zX)\n",
           fake_addr(ctx, next_slot), fake_addr(ctx, end));
    if (next_slot != end)
    {
        print_swap_box(ctx, "swap_lines(next_slot, end)", next_slot, end, 1);
        viz_swap_lines(next_slot, end);
        print_swap_box(ctx, "swap_lines(next_slot, end)", next_slot, end, 0);
    }
    else
    {
        printf("  next_slot == end: pivot already in final slot 0x%04zX\n",
               fake_addr(ctx, next_slot));
    }
    print_name_summary("Array after partition", ctx);
    printf("partition returns pivot = 0x%04zX -> \"%s\" (idx %td)\n\n",
           fake_addr(ctx, next_slot), next_slot->name,
           next_slot - ctx->arr_base);
    return next_slot;
}

static void viz_quick_sort_rec(VizContext *ctx, BusLine *start, BusLine *end,
                               size_t depth)
{
    if (start >= end)
    {
        printf("[depth %zu] Base case: start=0x%04zX (%s) >= end=0x%04zX (%s) -> return\n\n",
               depth, fake_addr(ctx, start), safe_name(ctx, start),
               fake_addr(ctx, end), safe_name(ctx, end));
        return;
    }

    printf("=== [depth %zu] bus_quick_sort(start=0x%04zX [idx %td], end=0x%04zX [idx %td]) ===\n",
           depth, fake_addr(ctx, start), start - ctx->arr_base,
           fake_addr(ctx, end), end - ctx->arr_base);

    BusLine *pivot = viz_partition(ctx, start, end, depth);

    if (pivot > start)
    {
        printf("[depth %zu] Recurse left: [0x%04zX .. 0x%04zX]\n\n",
               depth, fake_addr(ctx, start), fake_addr(ctx, pivot - 1));
        viz_quick_sort_rec(ctx, start, pivot - 1, depth + 1);
    }
    else
    {
        printf("[depth %zu] Guard: pivot (0x%04zX) == start (0x%04zX) -> skip left recursion (no pivot - 1)\n\n",
               depth, fake_addr(ctx, pivot), fake_addr(ctx, start));
    }

    printf("[depth %zu] Recurse right: [0x%04zX .. 0x%04zX]\n\n",
           depth, fake_addr(ctx, pivot + 1), fake_addr(ctx, end));
    viz_quick_sort_rec(ctx, pivot + 1, end, depth + 1);
}

static void viz_bus_quick_sort(BusLine *start, BusLine *end, SortType sort_type)
{
    if (start == NULL || end == NULL || end < start)
    {
        printf("Empty or invalid range: nothing to sort.\n");
        return;
    }
    if (sort_type != DISTANCE && sort_type != DURATION && sort_type != FREQUENCY)
    {
        printf("Invalid SortType: %d\n", (int) sort_type);
        return;
    }

    VizContext ctx = {start, end, sort_type, 1};

    printf("=== BusLine Struct Layout & Quick Sort Configuration ===\n");
    printf("sizeof(BusLine) = %zu bytes (0x%zX)\n", sizeof(BusLine), sizeof(BusLine));
    printf("Offsets: name=%zu, distance=%zu, duration=%zu, frequency=%zu\n",
           offsetof(BusLine, name), offsetof(BusLine, distance),
           offsetof(BusLine, duration), offsetof(BusLine, frequency));
    printf("SortType: %s | arr_base real addr=%p | fake base=0x%04zX\n",
           sort_type_name(sort_type), (const void *) start, FAKE_BASE_ADDR);
    printf("Note: `end` is INCLUSIVE (last element and initial pivot).\n");
    print_name_summary("Initial array", &ctx);
    putchar('\n');

    viz_quick_sort_rec(&ctx, start, end, 0);

    printf("=== Final sorted array (%s) ===\n", sort_type_name(sort_type));
    print_name_summary("Sorted result", &ctx);
}

static int parse_sort_mode(const char *arg, SortType *out)
{
    if (strcmp(arg, "distance") == 0)
    {
        *out = DISTANCE;
        return 1;
    }
    if (strcmp(arg, "duration") == 0)
    {
        *out = DURATION;
        return 1;
    }
    if (strcmp(arg, "frequency") == 0)
    {
        *out = FREQUENCY;
        return 1;
    }
    return 0;
}

static int parse_int_token(const char *str, const char *end_expected, int *out)
{
    char *end = NULL;
    errno = 0;
    long val = strtol(str, &end, 10);
    if (end == str || errno == ERANGE || val < INT_MIN || val > INT_MAX)
    {
        return 0;
    }
    if (end_expected != NULL && end != end_expected)
    {
        return 0;
    }
    if (end_expected == NULL && *end != '\0')
    {
        return 0;
    }
    *out = (int) val;
    return 1;
}

static int parse_custom_line(const char *spec, BusLine *out)
{
    const char *c1 = strchr(spec, ':');
    const char *c2 = (c1 != NULL) ? strchr(c1 + 1, ':') : NULL;
    const char *c3 = (c2 != NULL) ? strchr(c2 + 1, ':') : NULL;
    if (c1 == NULL || c2 == NULL || c3 == NULL || c1 == spec)
    {
        return 0;
    }
    size_t name_len = (size_t) (c1 - spec);
    if (name_len >= NAME_LEN)
    {
        return 0;
    }
    memset(out, 0, sizeof(*out));
    memcpy(out->name, spec, name_len);
    out->name[name_len] = '\0';

    return parse_int_token(c1 + 1, c2, &out->distance)
        && parse_int_token(c2 + 1, c3, &out->duration)
        && parse_int_token(c3 + 1, NULL, &out->frequency);
}

int main(int argc, char *argv[])
{
    SortType mode = DISTANCE;
    if (argc >= 2)
    {
        if (!parse_sort_mode(argv[1], &mode))
        {
            fprintf(stderr,
                    "Usage: %s [distance|duration|frequency] [name:dist:dur:freq ...]\n",
                    argv[0]);
            return 1;
        }
    }

    if (argc > 2)
    {
        int count = argc - 2;
        if (count > MAX_CUSTOM_LINES)
        {
            fprintf(stderr, "At most %d custom lines allowed.\n", MAX_CUSTOM_LINES);
            return 1;
        }
        BusLine custom[MAX_CUSTOM_LINES];
        for (int k = 0; k < count; k++)
        {
            if (!parse_custom_line(argv[k + 2], &custom[k]))
            {
                fprintf(stderr, "Invalid line spec '%s' (expected name:dist:dur:freq)\n",
                        argv[k + 2]);
                return 1;
            }
        }
        viz_bus_quick_sort(custom, custom + count - 1, mode);
        return 0;
    }

    BusLine demo[DEFAULT_LINE_COUNT] = {
        {"Dan", 30, 25, 10},
        {"Alice", 10, 15, 20},
        {"Bob", 40, 35, 5},
        {"Charlie", 20, 30, 8}
    };
    viz_bus_quick_sort(demo, demo + DEFAULT_LINE_COUNT - 1, mode);
    return 0;
}
