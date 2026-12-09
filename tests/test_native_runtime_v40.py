from pathlib import Path
import os
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class NativeRuntimeV40Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CLANG.is_file() or not SDK.is_dir():
            raise unittest.SkipTest("Actual iOS SDK required")
        cls.compiler = [str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                        "-fobjc-arc", "-fblocks", "-Wno-deprecated-declarations",
                        "-Wno-nullability-completeness", "-Wno-unguarded-availability-new"]
        cls.runtime = subprocess.run(cls.compiler + ["-E", str(ROOT / "Sources/XCARuntime.m")],
                                     check=True, capture_output=True, text=True).stdout

    def test_native_reader_runs_in_backend_mode_without_manual_candidate_or_page_gate(self):
        start = self.runtime.split("- (BOOL)startProductionV36:(NSError **)error {", 1)[1].split("- (void)stopProductionV36", 1)[0]
        self.assertIn('_analysisScenario = @"backend_arrival_headless_read";', start)
        self.assertLess(start.index('_analysisScenario = '), start.index('XCAResetHeadlessReadV33()'))
        self.assertIn("XCAHeadlessReadInitialProbeV33()", start)
        self.assertIn("XCAHeadlessReadResumeV33()", start)
        scenario = self.runtime.split("static BOOL XCAH25Scenario(void) {", 1)[1].split("\n}", 1)[0]
        self.assertIn("backendArrivalAnalysisEnabled", scenario)
        self.assertNotIn("manualCaptureEnabled", scenario)
        tick = self.runtime.split("static void XCAH27Tick(void) {", 1)[1].split("static void XCAHeadlessReadResumeV33", 1)[0]
        self.assertNotIn("pendingCommentID", tick)
        self.assertIn("pageAllowed = __objc_yes", tick)

    def test_independent_test_switch_is_off_until_user_enables_and_all_accounts_supported(self):
        enabled = self.runtime.split("- (BOOL)nativeExecutionTestEnabled {", 1)[1].split("- (BOOL)automationEnabled", 1)[0]
        self.assertIn('@"XCAAutomationTestEnabledV40"', enabled)
        self.assertNotIn('@"XCAAutomationEnabledV36"', enabled)
        setter = self.runtime.split("- (BOOL)setAutomationEnabled:(BOOL)enabled error:(NSError **)error {", 1)[1].split("- (NSDictionary *)nativeTestContext", 1)[0]
        self.assertNotIn("6733706a000000001d02c75e", setter)
        self.assertNotIn("64da351c000000000100d766", setter)
        self.assertIn("setObject:account", setter)
        self.assertIn("setMonitoringEnabled:__objc_no", setter)

    def test_prepared_first_chat_is_reused_through_follow_and_both_send_stages(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        subclass = source.split("@implementation XCAV33NativeVerification", 1)[1].split("@end", 1)[0]
        cached = subclass.split("- (id)verifiedCachedChat", 1)[1].split("- (NSString *)validatedFollow", 1)[0]
        self.assertIn("verifiedChatForUserID:", cached)
        self.assertNotIn("chatWithChatUserId:", cached)
        verifier = (ROOT / "Sources/XCASingleVerification.m").read_text(encoding="utf-8")
        for stage in ("- (void)invokeFollowV41 {", "- (void)invokeSendV41:(NSString *)phase {"):
            method = verifier.split(stage, 1)[1].split("\n}", 1)[0]
            self.assertIn("[self verifiedCachedChat]", method)
        self.assertIn("SVSubmittedIdentity(returned)", verifier)
        self.assertIn("XCASingleAckSuccessful", verifier)

    def test_runtime_sdk_compile(self):
        subprocess.run(self.compiler + ["-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                       "-Wno-unused-function", "-Wno-unused-parameter", str(ROOT / "Sources/XCARuntime.m")],
                       check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
