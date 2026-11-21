#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

#include "sort_bus_lines.h"
#include "test_bus_lines.h"

#define BUFFER_SIZE 60
#define DECIMAL_BASE 10

#define BUS_LINE_PARAMETERS 4
#define MIN_DISTANCE 0
#define MAX_DISTANCE 1000
#define MIN_DURATION 10
#define MAX_DURATION 100
#define MIN_FREQUENCY 1
#define MAX_FREQUENCY 50

#define CLI_ARG_NUMBER 2
#define TEST_COMMAND "test"
#define DISTANCE_COMMAND "distance"
#define DURATION_COMMAND "duration"
#define FREQUENCY_COMMAND "frequency"
#define NAME_COMMAND "name"

#define USAGE_ERR "Usage: ./sort_lines " \
    "(distance | duration | test | frequency)\n"
#define LINE_NUM_INPUT_ERR "Error: Number of lines must be an integer.\n"
#define LINE_NUM_RANGE_ERR "Error: Number of lines should be a positive" \
    "integer\n"
#define INVALID_INPUT_ERR "Error: Invalid input.\n"
#define INVALID_LINE_ERR "Error: Failed to parse user input.\n"
#define INVALID_DISTANCE_ERR "Error: Distance should be an integer between " \
    "0 and 1000.\n"
#define INVALID_DURATION_ERR "Error: Duration should be an integer between " \
    "10 and 100.\n"
#define INVALID_FREQUENCY_ERR "Error: Frequency should be an integer " \
    " between 10 and 100.\n"
#define INVALID_LINE_NAME_ERR "Error: Line name must contain numbers and " \
    "small letters or numbers only.\n"

#define INPUT_LINE_MESSAGE "Enter line info. Then enter\n"

#define IN_RANGE(num, min, max) (((num) <= (max)) && ((num) >= (min)))
#define EQUAL_STRINGS(a,b) (strcmp(a,b) == 0)

/**
 * An enum representing the different test types.
 */
typedef enum
{
    TEST_DISTANCE,
    TEST_DURATION,
    TEST_FREQUENCY,
    TEST_NAME,
    TEST_COUNT
} TestCase;

/**
 * An enum representing the different CLI modes.
 */
typedef enum
{
    MODE_TEST,
    MODE_SORT_NAME,
    MODE_SORT_FIELD
} CmdMode;

/**
 * Struct for holding argument parsing data.
 */
typedef struct
{
    CmdMode mode;
    SortType sort_type;
} ArgParser;


/**
 * Parses the number of lines as a parameter from stdin.
 *
 * @param num_lines - pointer to the num_line variable.
 * @return EXIT_SUCCESS if succeeded to parse, else EXIT_FAILURE.
 */
void input_num_lines(int *num_lines)
{
    char buffer[BUFFER_SIZE];
    bool success = false;
    while (!success)
    {
        char *endptr;
        printf("Enter number of lines. Then enter\n");
        if (fgets(buffer, sizeof(buffer), stdin) == NULL)
        {
            printf(INVALID_INPUT_ERR);
            continue;
        }
        *num_lines = (int) strtol(buffer, &endptr, DECIMAL_BASE);
        if (endptr == buffer || *endptr != '\n')
        {
            printf(LINE_NUM_INPUT_ERR);
        }
        else if (*num_lines <= 0)
        {
            printf(LINE_NUM_RANGE_ERR);
        }
        else
        {
            success = true;
        }
    }

}

/**
 * Checks if a name of bus line is valid.
 *
 * @param line_name - The name of the line.
 * @return true if the name is valid, false if not.
 */
bool is_valid_line_name(const char *line_name)
{
    for (int i = 0; line_name[i] != '\0'; i++)
    {
        char c = line_name[i];
        if (!(IN_RANGE(c,'a','z') || IN_RANGE(c,'0','9')))
        {
            return false;
        }
    }
    return true;
}

/**
 * Checks the validity of a given bus line.
 *
 * @param bus_line The bus line to check the validity of.
 * @return EXIT_SUCCESS if all checks passed, else EXIT_FAILURE.
 */
int check_bus_line_validity(const BusLine *bus_line)
{
    if (!is_valid_line_name(bus_line->name))
    {
        printf(INVALID_LINE_NAME_ERR);
        return EXIT_FAILURE;
    }
    if (!IN_RANGE(bus_line->distance, MIN_DISTANCE, MAX_DISTANCE))
    {
        printf(INVALID_DISTANCE_ERR);
        return EXIT_FAILURE;
    }
    if (!IN_RANGE(bus_line->duration, MIN_DURATION, MAX_DURATION))
    {
        printf(INVALID_DURATION_ERR);
        return EXIT_FAILURE;
    }
    if (!IN_RANGE(bus_line->frequency, MIN_FREQUENCY, MAX_FREQUENCY))
    {
        printf(INVALID_FREQUENCY_ERR);
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}

/**
 * Receives a bus line struct from stdin. Tries again until success.
 *
 * @param bus_line pointer to the bus line.
 */
void input_bus_line(BusLine *bus_line)
{
    bool success = false;
    char buffer[BUFFER_SIZE];
    while (!success)
    {
        printf(INPUT_LINE_MESSAGE);
        if (fgets(buffer, sizeof(buffer), stdin) == NULL)
        {
            printf(INVALID_INPUT_ERR);
            continue;
        }
        const int parsed = sscanf(
            buffer, "%20[^,],%d,%d,%d", bus_line->name, &bus_line->distance,
            &bus_line->duration, &bus_line->frequency
            );

        if (parsed != BUS_LINE_PARAMETERS)
        {
            printf(INVALID_LINE_ERR);
        }
        if (check_bus_line_validity(bus_line) == EXIT_SUCCESS)
        {
            success = true;
        }
    }
}

/**
 * Receives multiple bus lines from STDIN.
 *
 * @param start - the pointer to the start of the bus lines array.
 * @param end - the pointer to the end of the bus lines array.
 */
int input_bus_line_array(BusLine **start, BusLine **end)
{
    int num_lines;
    input_num_lines(&num_lines);

    *start = malloc(num_lines * sizeof(BusLine));
    if (*start == NULL)
    {
        return EXIT_FAILURE;
    }
    *end = *start + num_lines - 1;
    for (int i = 0; i < num_lines; i++)
    {
        input_bus_line(*start + i);
    }
    return EXIT_SUCCESS;
}

/**
 * Copy a bus line array.
 *
 * @param orig_start pointer to the start of the original array.
 * @param orig_end pointer to the end of the original array.
 * @param copy_start pointer to the start of the copy array.
 * @param copy_end pointer to the end of the copy.
 *
 * @return EXIT_SUCCESS if copy action was successful, else EXIT_FAILURE.
 */
int copy_bus_lines(const BusLine *orig_start, const BusLine *orig_end,
                   BusLine **copy_start,BusLine **copy_end)
{
    const size_t length = orig_end - orig_start + 1;
    BusLine *copied_lines = malloc(length * sizeof(BusLine));

    if (copied_lines == NULL)
    {
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < length; i++)
    {
        copied_lines[i] = orig_start[i];
    }

    *copy_start = copied_lines;
    *copy_end = copied_lines + length - 1;

    return EXIT_SUCCESS;
}

/**
 * Judge the result of a given test function and prints input accordingly.
 *
 * @param result - The result of the test - EXIT_SUCCESS on success, else
 *                 EXIT_FAILURE.
 * @param index - The index of the test itself.
 * @param test_type - The type of the test.
 *
 * @return EXIT_SUCCESS if test was successful, else EXIT_FAILURE.
 */
int judge_test(const int result, const int index, const char *test_type)
{
    if (result == TEST_SUCCESS)
    {
        printf("TEST %d PASSED: Sorted by %s\n", index, test_type);
        return TEST_SUCCESS;
    }
    printf("TEST %d FAILED: Not sorted by %s\n", index, test_type);
    return TEST_FAILURE;
}

/**
 * Sorts an array of bus lines according to a sorting type, and tests the sort.
 *
 * @param test - The test case of the sort.
 * @param start - The pointer to the start of the array.
 * @param end - The pointer to the end of the array.
 * @param test_num - The number of the test in the test suite.
 *
 * @return EXIT_SUCCESS if test was successful, else EXIT_FAILURE.
 */
int execute_single_test(const TestCase test, BusLine *start, BusLine *end,
    const int test_num)
{
    switch (test)
    {
        case TEST_DISTANCE:
            bus_quick_sort(start, end, DISTANCE);
            return judge_test(is_sorted_by_distance(start, end), test_num,
                DISTANCE_COMMAND);
        case TEST_DURATION:
            bus_quick_sort(start, end, DURATION);
            return judge_test(is_sorted_by_duration(start, end), test_num,
                DURATION_COMMAND);
        case TEST_FREQUENCY:
            bus_quick_sort(start, end, FREQUENCY);
            return judge_test(is_sorted_by_frequency(start, end), test_num,
                FREQUENCY_COMMAND);
        case TEST_NAME:
            bus_bubble_sort(start, end);
            return judge_test(is_sorted_by_name(start, end), test_num,
                NAME_COMMAND);
        case TEST_COUNT:
            break;
    }
    return EXIT_SUCCESS;
}

/**
 * Runs a sequence of tests on a bus lines array, checking different sorting
 * functions and ensuring the output remains consistent.
 *
 * @param start the start of the bus lines array.
 * @param end the end of the bus lines array.
 *
 * @return EXIT_SUCCESS if all tests pass, else EXIT_FAILURE.
 */
int run_tests(const BusLine *start, const BusLine *end)
{
    int result = EXIT_SUCCESS;
    int test_num = 1;
    for (int i = 0; i < TEST_COUNT; i++)
    {
        BusLine *copy_start = NULL, *copy_end = NULL;
        if (copy_bus_lines(start, end, &copy_start, &copy_end) == EXIT_FAILURE)
        {
            free(copy_start);
            return EXIT_FAILURE;
        }

        const TestCase test = (TestCase) i;
        int test_result = execute_single_test(test, copy_start, copy_end,
            test_num);
        test_num++;
        if (test_result == TEST_FAILURE)
        {
            result = EXIT_FAILURE;
        }
        test_result = is_equal(copy_start, copy_end, start, end);
        if (test_result == TEST_SUCCESS)
        {
            printf("TEST %d PASSED: Sorted and original are equal\n",
                test_num);
        }
        else
        {
            printf("TEST %d FAILED: Sorted and original are not equal\n",
                test_num);
            result = EXIT_FAILURE;
        }
        test_num++;
        free(copy_start);
    }
    return result;
}

/**
 * Parse CLI arguments to an ArgParser object.
 *
 * @param argc number of cli arguments.
 * @param argv the array of the cli arguments.
 * @param arg_parser Pointer to the ArgParser CLI object.
 *
 * @return true if parse succeeded, else false.
 */
bool parse_args(const int argc, char *argv[], ArgParser *arg_parser)
{
    if (argc != CLI_ARG_NUMBER)
    {
        printf(USAGE_ERR);
        return false;
    }

    if (EQUAL_STRINGS(argv[1], DISTANCE_COMMAND))
    {
        arg_parser->mode = MODE_SORT_FIELD;
        arg_parser->sort_type = DISTANCE;
        return true;
    }
    if (EQUAL_STRINGS(argv[1], DURATION_COMMAND))
    {
        arg_parser->mode = MODE_SORT_FIELD;
        arg_parser->sort_type = DURATION;
        return true;
    }
    if (EQUAL_STRINGS(argv[1], FREQUENCY_COMMAND))
    {
        arg_parser->mode = MODE_SORT_FIELD;
        arg_parser->sort_type = FREQUENCY;
        return true;
    }

    if (EQUAL_STRINGS(argv[1], NAME_COMMAND))
    {
        arg_parser->mode = MODE_SORT_NAME;
        return true;
    }
    if (EQUAL_STRINGS(argv[1], TEST_COMMAND))
    {
        arg_parser->mode = MODE_TEST;
        return true;
    }
    printf(USAGE_ERR);
    return false;
}

/**
 * Prints an array of bus lines.
 *
 * @param start - The start of the array.
 * @param end - The end of the array.
 */
void print_bus_lines(const BusLine *start, const BusLine *end)
{
    const BusLine *index = start;
    while (index <= end)
    {
        printf("%s,%d,%d,%d\n", index->name, index->distance,
            index->duration, index->frequency);
        index++;
    }
}

/**
 * Sorts bus lines based on different parameters - receives a parameter type
 * as a cli argument, then receives a number of bus lines from STDIN. Sorts
 * the bus lines according to the given parameter type, and prints them out.
 * Also receives a test option that is able to test all parameters on the given
 * input.
 *
 * @param argc - The number of command line arguments.
 * @param argv - The command line argument array.
 *
 * @return EXIT_SUCCESS on program success, else EXIT_FAILURE.
 */
int main (const int argc, char *argv[])
{
    ArgParser arg_parser = {0};
    BusLine *start_line = NULL, *end_line = NULL;
    if (!parse_args(argc, argv, &arg_parser))
    {
        return EXIT_FAILURE;
    }

    if (input_bus_line_array(&start_line, &end_line) == EXIT_FAILURE)
    {
        return EXIT_FAILURE;
    }
    if (start_line == NULL)
    {
        return EXIT_FAILURE;
    }
    int result = EXIT_SUCCESS;
    if (arg_parser.mode == MODE_TEST)
    {
        result = run_tests(start_line, end_line);
    }
    else if (arg_parser.mode == MODE_SORT_NAME)
    {
        bus_bubble_sort(start_line, end_line);
        print_bus_lines(start_line, end_line);
    }
    else
    {
        bus_quick_sort(start_line, end_line, arg_parser.sort_type);
        print_bus_lines(start_line, end_line);
    }
    free(start_line);
    return result;
}
