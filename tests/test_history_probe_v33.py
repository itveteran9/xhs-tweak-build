from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HistoryProbeV33Tests(unittest.TestCase):
    def test_reaching_boundary_requires_valid_committed_rows(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = r'''
#include <assert.h>
#include <stdint.h>
#include "XCAHistoryProbePolicyV33.h"
int main(void) {
    assert(XCAHistoryDecisionForPageV33(1, 1, 1, 128, 1, 0, 1, 1, 1000)
           == XCAHistoryBoundaryReachedV33);
    for (int accepted = 0; accepted <= 1; ++accepted)
        for (int committed = 0; committed <= 1; ++committed)
            for (int valid = 0; valid <= 1; ++valid)
                if (!accepted || !committed || !valid)
                    assert(XCAHistoryDecisionForPageV33(accepted, committed, valid,
                        20, 1, 20, 1, 0, 1) == XCAHistoryRetryV33);
    assert(XCAHistoryMinimumPagesV33(SIZE_MAX) == SIZE_MAX / 20U + 1U);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "history.c"
            binary = Path(directory) / "history"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "Sources"), str(source), "-o", str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

if __name__ == "__main__":
    unittest.main()
