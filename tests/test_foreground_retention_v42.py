from pathlib import Path
import os
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class ForegroundRetentionV42Tests(unittest.TestCase):
    def test_pause_keeps_run_and_queue_and_resume_restarts_reader(self):
        source = (ROOT / "Sources/XCAProductionRuntimeV36.inc").read_text(encoding="utf-8")
        pause = source.split("- (void)pauseProductionV36", 1)[1].split("\n}", 1)[0]
        self.assertNotIn("self.analyzing = NO", pause)
        self.assertNotIn("[XCANativeTestQueueV33.shared pause]", pause)
        self.assertIn("queueRetainedInMemory", pause)
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        resumed = runtime.split("- (void)foregroundResumed:", 1)[1].split("#endif", 1)[0]
        self.assertIn("XCAHeadlessReadResumeV33()", resumed)
        self.assertIn("automation_foreground_resumed_v42", resumed)

    def test_inactive_poll_does_not_terminalize_unsubmitted_stage(self):
        source = (ROOT / "Sources/XCASingleVerification.m").read_text(encoding="utf-8")
        poll = source.split("- (void)pollGeneration:", 1)[1].split("- (void)finish:", 1)[0]
        self.assertIn("runtime.automationEnabled", poll)
        self.assertIn("runtime.analyzing", poll)
        self.assertIn("UIApplication.sharedApplication.applicationState", poll)
        self.assertIn("[self pollGeneration:generation]; return", poll)

    def test_runtime_and_production_include_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Actual iOS SDK required")
        flags = [str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                 "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                 "-Wno-unused-function", "-Wno-unused-parameter", "-Wno-deprecated-declarations",
                 "-Wno-nullability-completeness", "-Wno-unguarded-availability-new"]
        for name in ("XCARuntime.m", "XCASingleVerification.m"):
            subprocess.run(flags + [str(ROOT / "Sources" / name)], check=True,
                           capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
