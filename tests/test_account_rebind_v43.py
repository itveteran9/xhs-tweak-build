from pathlib import Path
import os
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class AccountRebindV43Tests(unittest.TestCase):
    def test_switch_rebinds_without_clearing_enabled_preference(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        production = (ROOT / "Sources/XCAProductionRuntimeV36.inc").read_text(encoding="utf-8")
        self.assertIn("rebindAutomationToAccountV43", runtime)
        self.assertIn("automation_account_rebind_v43", runtime)
        self.assertIn("automation_account_rebind_waiting_v43", production)
        self.assertIn("XCAAutomationEnabledKey", production)
        self.assertIn("setMonitoringEnabled:NO", production)
        self.assertIn("setMonitoringEnabled:YES", production)
        self.assertNotIn("setAutomationEnabled:NO", runtime.split("- (void)beginForegroundGuard", 1)[1].split("#else", 1)[0])

    def test_overlay_rehomes_across_windows_and_scenes(self):
        ui = (ROOT / "Sources/XCAUI.m").read_text(encoding="utf-8")
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        for marker in ("UIWindowDidBecomeVisibleNotification", "UISceneDidActivateNotification", "windowRefreshTimer"):
            self.assertIn(marker, ui)
        self.assertIn("UISceneActivationStateForegroundActive", runtime)
        self.assertIn("UISceneActivationStateForegroundInactive", runtime)

    def test_ios_sdk_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Actual iOS SDK required")
        flags = [str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                 "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                 "-Wno-unused-function", "-Wno-unused-parameter", "-Wno-deprecated-declarations",
                 "-Wno-nullability-completeness", "-Wno-unguarded-availability-new"]
        for name in ("XCARuntime.m", "XCAUI.m"):
            subprocess.run(flags + [str(ROOT / "Sources" / name)], check=True,
                           capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
