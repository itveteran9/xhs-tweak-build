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
TEST_MODE = '#define XCA_AUTOMATION_TEST_V40 1' in (ROOT / "Sources/XCAVersion.h").read_text(encoding="utf-8")


class ProductionUIStoreV36Tests(unittest.TestCase):
    def test_normal_outcomes_and_retry_noise_do_not_become_failure_logs(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        harness = '''#include <assert.h>
#include "XCAFailureLogPolicyV36.h"
int main(void) {
    assert(!XCAF36StoredFailureBelongsToProduction("V35",0));
    assert(!XCAF36StoredFailureBelongsToProduction("V34",0));
    assert(!XCAF36StoredFailureBelongsToProduction(NULL,0));
    assert(XCAF36StoredFailureBelongsToProduction("V36",0));
    assert(XCAF36StoredFailureBelongsToProduction("V37",0));
    assert(XCAF36StoredFailureBelongsToProduction(NULL,1));
    assert(!XCAF36FailureMayRecord("native_test_job_finished_v33", "completed",
        "follow_card_text_native_transport_confirmed", 0, 1, 0, 1, 0));
    assert(!XCAF36FailureMayRecord("native_test_job_finished_v33", "skipped",
        "already_followed_skip_entire_chain", 1, 0, 0, 1, 0));
    assert(!XCAF36FailureMayRecord("native_test_job_finished_v33", "stopped",
        "queue_disabled_no_retry", 0, 0, 0, 1, 0));
    assert(!XCAF36FailureMayRecord("native_test_follow_state_retry_scheduled_v35", "waiting",
        "fresh_follow_state_unresolved", 0, 0, 0, 0, 0));
    assert(!XCAF36FailureMayRecord("backend_headless_read_error", "",
        "request_temporarily_unavailable", 0, 0, 0, 0, 0));
    assert(XCAF36FailureMayRecord("backend_headless_read_error", "",
        "retry_exhausted", 0, 0, 1, 0, 0));
    assert(XCAF36FailureMayRecord("automation_dependency_pending_v37", "queued",
        "native_getChat_argument_contract_unverified", 0, 0, 1, 0, 0));
    assert(XCAF36FailureMayRecord("native_test_job_finished_v33", "failed",
        "card_ack_timeout_ambiguous_no_retry", 0, 0, 0, 1, 0));
    assert(XCAF36FailureMayRecord("native_test_candidate_rejected_v33", "",
        "same_account_cached_chat_missing_or_mismatched", 0, 0, 0, 0, 0));
    assert(XCAF36FailureMayRecord("persistence_error", "",
        "failure_log_persistence_failed", 0, 0, 0, 0, 1));
    assert(!XCAF36FailureMayRecord("persistence_error", "", "", 0, 0, 0, 0, 1));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "failures.c"
            binary = Path(directory) / "failures"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    @unittest.skipIf(TEST_MODE, "V40 test UI is covered by test_automation_test_v40")
    def test_panel_exposes_one_master_templates_and_failures_only(self):
        source = (ROOT / "Sources/XCAUI.m").read_text(encoding="utf-8")
        self.assertNotIn("logButton", source)
        self.assertNotIn("chooseScenario", source)
        self.assertNotIn("nativeTestChanged", source)
        self.assertNotIn("statusText", source)
        self.assertIn('setTitle:@"自动化"', source)
        self.assertIn('cell.textLabel.text = @"自动执行总开关"', source)
        self.assertIn('setAutomationEnabled:toggle.on', source)
        self.assertIn('cell.textLabel.text = @"文字话术"', source)
        self.assertIn('cell.textLabel.text = @"日志"', source)
        self.assertIn('initWithTitle:@"导出失败日志"', source)

    @unittest.skipIf(TEST_MODE, "V40 test export is covered by test_automation_test_v40")
    def test_failure_export_excludes_analysis_templates_and_raw_content(self):
        source = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        method = source.split("- (NSURL *)exportArchiveWithError:", 1)[1].split("- (BOOL)importArchiveAtURL:", 1)[0]
        self.assertIn("XCAF36Failures(self->_events)", method)
        self.assertIn('@"failureLogOnly":@YES', method)
        self.assertIn('@"recipientDeliveryProven":@NO', method)
        for forbidden in ('@"templates"', '@"comments"', "liveDiagnostics", "XCARuntime", "ledger",
                          "durableExecutionReceipts", "rawCardRow", "messageText"):
            self.assertNotIn(forbidden, method)
        append = source.split("- (void)appendEvent:", 1)[1].split("- (void)scheduleDiagnosticFlushV33", 1)[0]
        self.assertIn("XCAF36FailureDetail(kind, detail)", append)
        self.assertIn("if (!capturedDetail) return;", append)
        self.assertLess(append.index("if (!capturedDetail) return;"), append.index("XCAEventKind(kind)"))
        self.assertIn('productionDetail[@"pluginVersion"] = XCAPluginVersion', append)
        failures = source.split("static NSArray<NSDictionary *> *XCAF36Failures", 1)[1].split("static BOOL XCAContainsNull", 1)[0]
        self.assertIn("XCAF36StoredFailureBelongsToProduction", failures)
        self.assertIn('original[@"failureLogOnly"]', failures)
        detail_policy = source.split("static NSDictionary *XCAF36FailureDetail", 1)[1].split("static NSArray<NSDictionary *> *XCAF36Failures", 1)[0]
        for field in ("readRetryCount", "nextAttemptAt", "pendingIntentRetained"):
            self.assertIn('@"' + field + '"', detail_policy)
        for field in ("dependencyStage", "lookupArgumentClass", "lookupArgumentContract", "nativeGetChatReturnedClass",
                      "nativeUserClassVerified", "nativeChatIdentityVerified", "dependencyReason"):
            self.assertIn('@"' + field + '"', detail_policy)
        direct_fields = detail_policy.split('for (NSString *key in @[', 1)[1].split('safe[key] = detail[key];', 1)[0]
        self.assertIn('@"dependencyReason"', direct_fields)
        self.assertNotIn('safe[@"evidence"]', detail_policy)
        self.assertNotIn("XCAScan", detail_policy)
        self.assertIn('XHSRequestComparisonAnalysisV33', source)
        self.assertIn('XHSRequestComparisonAnalysisV32', source)

    def test_ui_and_store_compile_against_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        for filename in ("XCAUI.m", "XCAStore.m"):
            subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                            "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra",
                            "-Wno-unused-parameter", "-Wno-deprecated-declarations",
                            "-Wno-nullability-completeness", "-Wno-unguarded-availability-new",
                            str(ROOT / "Sources" / filename)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
