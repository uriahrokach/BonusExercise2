import ctypes
import os

# Load the shared library relative to this file so imports work from any cwd
_LIB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libfib.so")
fib_lib = ctypes.CDLL(_LIB_PATH)

# Explicitly define the argument types and return type for CFib
fib_lib.CFib.argtypes = [ctypes.c_int]
fib_lib.CFib.restype = ctypes.c_int


def fib(n):
    return fib_lib.CFib(n)
