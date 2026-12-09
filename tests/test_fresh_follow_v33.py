from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class FreshFollowV33Tests(unittest.TestCase):
    def test_identity_binding_conflicts_and_completion_are_required(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "fresh_follow"
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "tests/fresh_follow_policy_v33.c"), "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_fresh_reader_compiles_with_actual_ios_arc_and_blocks(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                        "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                        "-Wno-nullability-completeness", "-Wno-unguarded-availability-new",
                        str(ROOT / "Sources/XCAFreshFollowStateV33.m")],
                       check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
