CC ?= gcc
CFLAGS ?= -Wall -Wextra -Werror

LIB = libfib.so

.PHONY: all run test clean

all: $(LIB)

$(LIB): fib.c fib.h
	$(CC) -shared -fPIC $(CFLAGS) -o $@ fib.c

run: $(LIB)
	python3 main.py

test: $(LIB)
	python3 -m pytest -q test_fib.py

clean:
	rm -f $(LIB)
