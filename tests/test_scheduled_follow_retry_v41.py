from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "Sources/XCANativeTestQueueV33.m"
SINGLE = ROOT / "Sources/XCASingleVerification.m"
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class ScheduledFollowRetryV41Tests(unittest.TestCase):
    def run_policy(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "scheduled_follow.c"
            binary = Path(directory) / "scheduled_follow"
            source.write_text('#include <assert.h>\n#include "XCABoundedNativeTestPolicyV33.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "Sources"), str(source), "-o", str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_only_current_durable_unmutated_read_can_retry(self):
        self.run_policy('''
            assert(XCAV35NativeReadRetryAllowed(1,1,1,0));
            assert(!XCAV35NativeReadRetryAllowed(0,1,1,0));
            assert(!XCAV35NativeReadRetryAllowed(1,0,1,0));
            assert(!XCAV35NativeReadRetryAllowed(1,1,0,0));
            assert(!XCAV35NativeReadRetryAllowed(1,1,1,1));
            assert(XCAV35NativeReadRetryDelay(1)==2.0);
            assert(XCAV35NativeReadRetryDelay(2)==4.0);
            assert(XCAV35NativeReadRetryDelay(4)==16.0);
            assert(XCAV35NativeReadRetryDelay(5)==30.0);
            assert(XCAV35NativeReadRetryDelay(10000)==30.0);
            assert(XCAV33NativeMayRestore("queued",1,1,1,1));
            assert(!XCAV33NativeMayRestore("follow_intent",1,1,1,1));
        ''')

    def test_refresh_rejects_stale_callbacks_and_always_releases_scheduler_head(self):
        source = QUEUE.read_text(encoding="utf-8")
        refresh = source.split("- (void)refreshFollowStateForScheduledMutation:", 1)[1].split("@end", 1)[0]
        self.assertIn("NSUInteger generation = self.generation", refresh)
        self.assertIn("generation == self.generation", refresh)
        self.assertIn("[self.context isEqual:context]", refresh)
        self.assertIn('self.freshFollowState = @""', refresh)
        self.assertIn('[state isEqual:@"none"] || [state isEqual:@"follows"]', refresh)
        self.assertIn("!error", refresh)
        self.assertIn("deferScheduledFollowRead:self evidence:evidence", refresh)
        self.assertIn('@"scheduled_follow_read_transient_error"', refresh)
        self.assertIn('@"scheduled_follow_state_pending"', refresh)
        self.assertLess(refresh.index("deferScheduledFollowRead"), refresh.index("ready();"))
        self.assertIn("}\n        ready();", refresh.replace("\r\n", "\n"))

    def test_queue_defers_same_attempt_and_reuses_durable_read_only_backoff(self):
        source = QUEUE.read_text(encoding="utf-8")
        defer = source.split("- (BOOL)deferScheduledFollowRead:", 2)[2].split("- (void)scheduleFreshReadRetry:", 1)[0]
        self.assertIn("job.verification != verification", defer)
        self.assertIn('![job.status isEqual:@"running"]', defer)
        self.assertIn("receiptContextCurrentV44:job.context", defer)
        self.assertIn("XCAV35NativeReadRetryAllowed", defer)
        self.assertIn('verification.diagnostics[@"followOrSendInvoked"]', defer)
        self.assertLess(defer.index("deferUnmutatedAttemptForQueue"), defer.index("scheduleFreshReadRetry"))
        self.assertIn("job.latest = verification.diagnostics", defer)
        self.assertIn("job.pendingFailureEvidence = pending.copy", defer)
        for action in ("finishPreflight:", "_failed++", "followWithId:", "submitPhase:", "sendTextMessage", "resetForRun:"):
            self.assertNotIn(action, defer)
        retry = source.split("- (void)scheduleFreshReadRetry:(XCAV33NativeJob *)job reason:(NSString *)reason {", 1)[1].split("- (void)pruneAckReceipts", 1)[0]
        self.assertIn('[_users removeObject:job.candidate[@"userID"]]', retry)
        self.assertIn("if (_active) _active--", retry)
        self.assertIn("job.readRetryCount++", retry)
        self.assertIn("job.nextAttemptAt", retry)
        self.assertIn('job.status = @"queued"', retry)
        self.assertIn('persistJob:job phase:@"queued"', retry)
        self.assertIn('@"readOnlyRetry":@YES', retry)
        self.assertIn('@"queuedIntentRetained":@YES', retry)
        self.assertNotIn("_failed++", retry)

    def test_base_deferral_invalidates_old_callbacks_without_terminal_receipt(self):
        source = SINGLE.read_text(encoding="utf-8")
        defer = source.split("- (BOOL)deferUnmutatedAttemptForQueue {", 1)[1].split("- (BOOL)commentAlreadyJournaled:", 1)[0]
        self.assertIn("!NSThread.isMainThread", defer)
        self.assertIn("!self.busy", defer)
        self.assertIn('self.latest[@"followOrSendInvoked"]', defer)
        self.assertIn("self.busy = NO; self.generation++", defer)
        self.assertIn("releaseNativeObjects", defer)
        for terminal in ("finish:", "writeJournal:", "verification_result", "saveEntry:"):
            self.assertNotIn(terminal, defer)
        cancel = source.split("- (void)startFollow {", 1)[1].split("- (void)invokeFollowV41", 1)[0]
        self.assertIn("self.busy && generation == self.generation", cancel)

    def test_actual_ios_arc_blocks_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK), "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-Wno-nullability-completeness", "-Wno-unguarded-availability-new", str(QUEUE)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
