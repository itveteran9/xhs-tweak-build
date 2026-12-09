from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MessageHistoryPolicyV33Tests(unittest.TestCase):
    def test_live_allowlist_and_scalar_policy(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = r'''
#include <assert.h>
#include "XCAMessageHistoryPolicyV33.h"
int main(void) {
    assert(XCAHistoryPagingKeyV33("start"));
    assert(XCAHistoryPagingKeyV33("start_id"));
    assert(XCAHistoryPagingKeyV33("hasMore"));
    assert(XCAHistoryPagingKeyV33("targetType"));
    assert(XCAHistoryPagingKeyV33("num"));
    assert(!XCAHistoryPagingKeyV33("authorization"));
    assert(!XCAHistoryPagingKeyV33("token"));
    assert(!XCAHistoryPagingKeyV33("cookie"));
    assert(XCAHistorySafeScalarV33("1791190312345"));
    assert(XCAHistorySafeScalarV33("6ac342430000000008031382"));
    assert(XCAHistorySafeScalarV33("6ac342430000000008031382abcdef01"));
    assert(XCAHistorySafeScalarV33("FDB19708-624C-4F11-9156-36EA91FC9EAC"));
    assert(!XCAHistorySafeScalarV33("opaque-authlike-token-value"));
    assert(!XCAHistorySafeScalarV33("https://example.com/?token=secret"));
    assert(!XCAHistorySafeScalarV33(""));
    assert(!XCAHistorySafeScalarV33("6ac34243000000000803138Z"));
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
