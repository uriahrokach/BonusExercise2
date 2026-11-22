"""Make sure the C shared library is up to date before the tests run."""

import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # bus_sort/
LIB = os.path.join(ROOT, "lib", "libbus_sort.so")


def pytest_configure(config):
    """Run ``make`` (a no-op when lib/ is current), so a committed binary can
    never go stale after a change to the C code. Without make or a C compiler
    the committed library is used as it is."""
    if os.environ.get("BUS_SORT_LIB"):
        return
    if not (shutil.which("make") and shutil.which(os.environ.get("CC", "gcc"))):
        if os.path.exists(LIB):
            return
        raise pytest.UsageError("no make/gcc and no prebuilt lib/libbus_sort.so")
    try:
        subprocess.run(
            ["make", "-C", ROOT, "lib/libbus_sort.so"],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as err:
        raise pytest.UsageError(f"building libbus_sort.so failed:\n{err.stderr}")
