from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCHEDULER = ROOT / "Sources/XCAActionSchedulerV41.m"
VERIFIER = ROOT / "Sources/XCASingleVerification.m"
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class ActionSchedulerV41Tests(unittest.TestCase):
    def test_compiled_spacing_boundary_and_independent_accounts(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = r'''
#include <assert.h>
#include <math.h>
#include "XCAActionSchedulerPolicyV41.h"
int main(void) {
    const double gap = 1.5;
    assert(XCAActionRemainingV41(100.0, 100.0, 1, 0.0) == 0.0);
    assert(XCAActionRemainingV41(100.0, 0.0, 0, gap) == 0.0);
    assert(XCAActionRemainingV41(100.0, 100.0, 1, gap) == gap);
    assert(fabs(XCAActionRemainingV41(101.499, 100.0, 1, gap) - 0.001) < 1e-10);
    assert(XCAActionRemainingV41(101.5, 100.0, 1, gap) == 0.0);
    assert(XCAActionRemainingV41(110.0, 100.0, 1, gap) == 0.0);
    assert(XCAActionRemainingV41(99.0, 100.0, 1, gap) >= gap);
    assert(XCAActionRemainingV41(NAN, 100.0, 1, gap) > 0.0);
    assert(XCAActionRemainingV41(101.5, NAN, 1, gap) > 0.0);
    assert(XCAActionRemainingV41(INFINITY, 100.0, 1, gap) > 0.0);
    assert(XCAActionRemainingV41(100.0, INFINITY, 1, gap) > 0.0);

    /* Spacing belongs to the current account, not an unrelated account. */
    double account_a = 100.0, account_b = 90.0;
    assert(XCAActionRemainingV41(101.0, account_a, 1, gap) > 0.0);
    assert(XCAActionRemainingV41(101.0, account_b, 1, gap) == 0.0);
    account_b = 101.0;
    assert(XCAActionRemainingV41(101.5, account_a, 1, gap) == 0.0);
    assert(XCAActionRemainingV41(101.5, account_b, 1, gap) > 0.0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scheduler_policy.c"
            binary = Path(directory) / "scheduler_policy"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_fifo_monotonic_spacing_and_nonblocking_wait(self):
        source = SCHEDULER.read_text(encoding="utf-8")
        self.assertIn("self.pending.firstObject", source)
        self.assertIn("[self.pending addObject:", source)
        self.assertIn("removeObjectAtIndex:0", source)
        self.assertIn("NSProcessInfo.processInfo.systemUptime", source)
        self.assertIn("self.lastStarted[account]", source)
        self.assertIn("XCAActionRemainingV41", source)
        self.assertIn("NSRunLoopCommonModes", source)
        for blocking in ("sleep(", "usleep(", "dispatch_sync(", "dispatch_semaphore_wait", "while (remaining"):
            self.assertNotIn(blocking, source)
        self.assertNotIn("NSDate.date.timeIntervalSince1970", source)
        self.assertIn('@"intakePausedByScheduler":@NO', source)
        self.assertNotIn("XCAHeadlessReadPause", source)
        self.assertNotIn("setMonitoringEnabled:", source)

    def test_generation_and_identity_validated_at_slot_without_admission_cap(self):
        source = VERIFIER.read_text(encoding="utf-8")
        follow = source.split("- (void)startFollow {", 1)[1].split("- (void)invokeFollowV41", 1)[0]
        send = source.split("- (void)submitPhase:(NSString *)phase {", 1)[1].split("- (void)invokeSendV41", 1)[0]
        for stage in (follow, send):
            self.assertIn("generation == self.generation", stage)
            self.assertIn("[self contextCurrent]", stage)
            self.assertIn("[self rowCurrent]", stage)
            self.assertIn("cancelled:", stage)
            self.assertNotIn("15 * NSEC_PER_SEC", stage)
        # Follow state must be read at the actual FIFO slot, after any scheduler wait.
        self.assertIn("prepare:^(void (^ready)(void))", follow)
        self.assertIn("refreshFollowStateForScheduledMutation:ready", follow)
        self.assertIn("self.preparingEntry", SCHEDULER.read_text(encoding="utf-8"))
        self.assertIn("self.preparedEntry", SCHEDULER.read_text(encoding="utf-8"))
        self.assertIn('self.latest[@"followConfirmed"]', send)
        scheduler = SCHEDULER.read_text(encoding="utf-8")
        self.assertNotIn("pending.count >= 20", scheduler)
        self.assertNotIn("pending.count > 20", scheduler)
        self.assertIn("if (!valid())", scheduler)
        self.assertIn("self.cancelled++", scheduler)
        self.assertIn("dispatch_async(dispatch_get_main_queue()", scheduler)

    def test_confirmed_stages_cannot_be_expired_by_old_native_timeouts(self):
        source = VERIFIER.read_text(encoding="utf-8")
        follow_timeout = source.split("dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(15 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{", 1)[1].split("});", 1)[0]
        send_timeout = source.split("dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(15 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{", 2)[2].split("});", 1)[0]
        self.assertIn("![self.latest[@\"followConfirmed\"] boolValue]", follow_timeout)
        self.assertIn("XCAAckTimeoutMayFinishV41", send_timeout)
        self.assertIn("self.ackFailurePending", send_timeout)
        # A confirmed card remains valid while text waits for the next slot.
        self.assertIn("if ([phase isEqual:@\"card\"]) [self submitPhase:@\"text\"]", source)
        self.assertIn("self.latest[@\"cardTransportVerified\"]", source)

    def test_async_preparation_holds_fifo_and_late_ready_cannot_release_other_entry(self):
        source = SCHEDULER.read_text(encoding="utf-8")
        pump = source.split("- (void)pump {", 1)[1].split("- (NSDictionary *)diagnostics", 1)[0]
        self.assertLess(pump.index("if (!valid())"), pump.index("void (^prepare)"))
        self.assertLess(pump.index("XCAActionRemainingV41"), pump.index("void (^prepare)"))
        self.assertLess(pump.index("prepare(^{"), pump.index("self.lastStarted[account] = @(now)"))
        self.assertLess(pump.index("self.lastStarted[account] = @(now)"), pump.index("action();"))
        self.assertIn("if (self.preparingEntry == entry) break", pump)
        self.assertIn("if (self.preparingEntry != entry) return", pump)
        self.assertIn("self.preparingEntry = nil; self.preparedEntry = entry", pump)
        self.assertIn("&& !self.preparingEntry", pump)
        self.assertIn("if (self.preparingEntry == entry) self.preparingEntry = nil", pump)
        self.assertIn("if (self.preparedEntry == entry) self.preparedEntry = nil", pump)

    def test_actual_queue_override_refreshes_follow_state_and_discards_stale_or_failed_read(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        subclass = source.split("@implementation XCAV33NativeVerification", 1)[1].split("@end", 1)[0]
        refresh = subclass.split("- (void)refreshFollowStateForScheduledMutation:", 1)[1]
        self.assertIn("self.context.copy", refresh)
        self.assertIn("self.candidate.copy", refresh)
        self.assertLess(refresh.index('self.freshFollowState = @""'), refresh.index("readUserID:"))
        self.assertIn('readUserID:candidate[@"userID"] completion:', refresh)
        self.assertIn("self.busy && generation == self.generation && [self receiptContextCurrentV44]", refresh)
        self.assertIn("[self.context isEqual:context]", refresh)
        self.assertIn('[self.candidate[@"commentID"] isEqual:candidate[@"commentID"]]', refresh)
        self.assertIn('[self.candidate[@"userID"] isEqual:candidate[@"userID"]]', refresh)
        self.assertIn('!error && ([state isEqual:@"none"] || [state isEqual:@"follows"])', refresh)
        self.assertIn("self.freshFollowState = state", refresh)
        self.assertIn("else [self.queue deferScheduledFollowRead:self evidence:", refresh)
        self.assertIn('@"scheduled_follow_read_transient_error"', refresh)
        self.assertIn('@"scheduled_follow_state_pending"', refresh)
        self.assertNotIn("finish:", refresh)
        self.assertIn("ready();", refresh)
        invoke = VERIFIER.read_text(encoding="utf-8").split("- (void)invokeFollowV41 {", 1)[1].split("- (void)submitPhase:", 1)[0]
        self.assertLess(invoke.index("validatedFollowStateBeforeMutation"), invoke.index("followWithId:"))
        self.assertIn('if (!XCAFollowRelationNeedsFollowV46(currentState.UTF8String))', invoke)
        self.assertIn('@"already_followed_continue_messages"', invoke)
        self.assertNotIn('@"already_followed_skip_entire_chain"', invoke)

    def test_export_builds_current_sections_even_while_publication_is_coalesced(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        store = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        snapshot = runtime.split("static NSDictionary *XCATestDiagnosticsSnapshotV41(XCARuntime *runtime) {", 1)[1].split("\n}", 1)[0]
        for key in ("reader", "queue", "sendScheduler"):
            self.assertIn(f'@"{key}":', snapshot)
        self.assertIn("XCAHeadlessReadDiagnosticsV33()", snapshot)
        self.assertIn("XCANativeTestQueueV33.shared.testDiagnosticsV40", snapshot)
        self.assertIn("XCAActionSchedulerV41.shared.diagnostics", snapshot)
        export_snapshot = runtime.split("- (NSDictionary *)snapshotDiagnosticsForExport {", 1)[1].split("\n}", 1)[0]
        self.assertIn("if (!NSThread.isMainThread)", export_snapshot)
        self.assertIn("XCATestDiagnosticsSnapshotV41(self)", export_snapshot)
        self.assertIn('@"executionReceiptsV44"', export_snapshot)
        export = store.split("- (NSURL *)exportArchiveWithError:", 1)[1].split("- (BOOL)importArchiveAtURL:", 1)[0]
        self.assertIn("[XCARuntime.shared snapshotDiagnosticsForExport]", export)
        self.assertLess(export.index("snapshotDiagnosticsForExport"), export.index("[self sync:"))
        changed = runtime.split("static void XCAChanged(XCARuntime *runtime) {", 1)[1].split("static void XCASetPhase", 1)[0]
        guarded_copy = changed.split("#if !XCA_AUTOMATION_TEST_V40", 1)[1].split("#endif", 1)[0]
        self.assertIn("runtime.diagnostics = runtime.diag.copy", guarded_copy)
        self.assertNotIn("runtime.diagnostics = runtime.diag.copy", changed.split("#endif", 1)[1])

    def test_actual_ios_arc_blocks_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                        "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                        "-Wno-nullability-completeness", "-Wno-unguarded-availability-new",
                        str(SCHEDULER)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
