from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ContinuousReadV33Tests(unittest.TestCase):
    def test_compiled_scheduler_boundaries_and_coalesced_triggers(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = r'''
#include <assert.h>
#include "XCAHeadlessPolicyV33.h"
int main(void) {
    double start = 1000;
    assert(XCAH27BudgetAvailable(0, start, start));
    assert(XCAH27BudgetAvailable(63, start, start + 599.9));
    assert(XCAH27BudgetAvailable(64, start, start + 10));
    assert(XCAH27BudgetAvailable(100000, start, start + 3600));
    assert(XCAH27BudgetAvailable(100000, start, start + 86400 * 30));
    assert(!XCAH27BudgetAvailable(0, start, start - 1));
    assert(!XCAH27BudgetAvailable(0, start, NAN));
    assert(XCAH27ReadDue(1, 1, 1, 0, 0, 0, 0, start));
    assert(!XCAH27ReadDue(0, 1, 1, 0, 1, 1, start, start + 20));
    assert(!XCAH27ReadDue(1, 0, 1, 0, 1, 1, start, start + 20));
    assert(!XCAH27ReadDue(1, 1, 0, 0, 1, 1, start, start + 20));
    assert(!XCAH27ReadDue(1, 1, 1, 1, 1, 1, start, start + 20));
    assert(!XCAH27ReadDue(1, 1, 1, 0, 1, 1, start, start + 9.999));
    assert(XCAH27ReadDue(1, 1, 1, 0, 1, 1, start, start + 10));
    assert(!XCAH27ReadDue(1, 1, 1, 0, 1, 0, start, start + 29.9));
    assert(XCAH27ReadDue(1, 1, 1, 0, 1, 0, start, start + 30));
    assert(!XCAH27ReadDue(1, 1, 1, 0, 0, 0, start, start + 9.999));
    assert(XCAH27ReadDue(1, 1, 1, 0, 0, 0, start, start + 10));
    assert(!XCAH27ReadDue(1, 1, 1, 0, 1, 0, start, start - 1));
    assert(!XCAH27ReadDue(1, 1, 1, 0, 1, 0, start, INFINITY));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scheduler.c"
            binary = Path(directory) / "scheduler"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
