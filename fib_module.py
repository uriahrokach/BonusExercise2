import ctypes

# Load the shared library
fib_lib = ctypes.CDLL("./libfib.so")

# Explicitly define the argument types and return type for CFib
fib_lib.CFib.argtypes = [ctypes.c_int]
fib_lib.CFib.restype = ctypes.c_int


def fib(n):
    return fib_lib.CFib(n)
