#!/usr/bin/env bash
# Runs the original C program under valgrind on valid and hostile inputs.
# Fails on any memory error (invalid read/write, use of uninitialised data) or
# leak. Usage: bash tests/memcheck.sh   (from anywhere; needs gcc and valgrind)
set -u

cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

gcc -g -O0 -Wall -Wextra -o "$tmp/sort_lines" \
    c/main.c c/sort_bus_lines.c c/test_bus_lines.c || exit 1

failures=0

# check <description> <mode> <stdin text, printf %b escapes allowed>
# The program may exit with 0 or 1 (1 = it rejected the input); valgrind
# itself reports memory problems with exit code 99.
check() {
    local description=$1 mode=$2 input=$3 rc=0
    printf '%b' "$input" | valgrind --quiet --error-exitcode=99 \
        --leak-check=full --show-leak-kinds=all --errors-for-leak-kinds=all \
        --track-origins=yes "$tmp/sort_lines" "$mode" >/dev/null 2>"$tmp/err" || rc=$?
    if [ "$rc" -eq 99 ] || [ "$rc" -gt 1 ]; then
        echo "FAIL ($rc): $description"
        sed 's/^/    /' "$tmp/err" | head -25
        failures=$((failures + 1))
    else
        echo "ok:   $description"
    fi
}

SAMPLE='4\nl30,500,60,5\na12,100,90,20\nz9,900,15,1\nb7,300,40,50\n'
for mode in name distance duration frequency test; do
    check "sample input, mode $mode" "$mode" "$SAMPLE"
done

check "single line"                  distance '1\na,1,10,1\n'
check "duplicate lines"              test     '3\na,1,10,1\na,1,10,1\nb,2,20,2\n'
check "sorted input"                 distance '3\na,1,10,1\nb,2,20,2\nc,3,30,3\n'
check "reverse sorted input"         distance '3\nc,3,30,3\nb,2,20,2\na,1,10,1\n'
check "all equal input"              frequency '3\na,5,20,3\nb,5,20,3\nc,5,20,3\n'
check "last line without newline"    distance '1\na,1,10,1'
check "empty stdin (EOF)"            distance ''
check "EOF before all lines"         distance '3\na,1,10,1\nb,2,20,2\n'
check "malformed lines, then valid"  distance '1\nabc,5\n,5,20,3\nabc\n,,,\nok1,5,20,3\n'
check "trailing text / overflow"     distance '1\nabc,5,20,3,junk\na,99999999999999999999,20,3\nok1,5,20,3\n'
check "out-of-range fields"          distance '1\nA!,5,20,3\na,5000,20,3\na,5,5,3\na,5,20,99\nok1,5,20,3\n'
check "over-long lines"              distance "2\n$(printf 'a%.0s' $(seq 1 500)),1,10,1\nb,2,20,2\nc,1,10,1\n"
check "huge line count"              distance '4294967297\n2147483647\n1\na,1,10,1\n'
check "largest allowed line count"   distance '100000\n'
check "no mode argument"             ''       ''

if [ "$failures" -ne 0 ]; then
    echo "$failures valgrind check(s) failed"
    exit 1
fi
echo "all valgrind checks passed"
