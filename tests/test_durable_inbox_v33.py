from pathlib import Path
import shutil, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[1]

class DurableInboxPolicyV33Tests(unittest.TestCase):
    def test_policy_boundaries(self):
        cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not cc: self.skipTest("C compiler required")
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "policy"
            subprocess.run([cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "tests/durable_inbox_policy_v28.c"), "-o", str(out), "-lm"], check=True)
            subprocess.run([str(out)], check=True)

if __name__ == "__main__": unittest.main()
