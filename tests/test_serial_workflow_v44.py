from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "Sources/XCANativeTestQueueV33.m"


class SerialWorkflowV44Tests(unittest.TestCase):
    def run_policy(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "serial.c"
            binary = Path(directory) / "serial"
            source.write_text('#include <assert.h>\n#include "XCASerialWorkflowPolicyV44.h"\n'
                              '#include "XCAWorkflowRecoveryPolicyV44.h"\nint main(void) {\n' +
                              body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_ten_arrivals_hold_whole_chain_and_preserve_same_user_comments(self):
        self.run_policy(r'''
            size_t active = 0, admitted = 10, completed = 0, actionCount = 0;
            int actions[40], followed[5] = {0};
            double now = 100.0, notBefore = 0.0;
            for (size_t comment = 0; comment < admitted; comment++) {
                assert(XCASerialWorkflowMayStartV44(1,1,1,active,1,now,notBefore));
                active++;
                int user = (int)(comment % 5);
                const char *followState = followed[user] ? "follows" : "none";
                assert(XCASerialWorkflowFollowStateUsableV44(followState,0,1,1));
                if (!followed[user]) {
                    actions[actionCount++] = (int)comment * 10 + 1;
                    followed[user] = 1;
                }
                /* Delayed card or text acknowledgements cannot start comment N+1. */
                for (int stage = 2; stage <= 3; stage++) {
                    assert(!XCASerialWorkflowMayStartV44(1,1,1,active,1,now,notBefore));
                    now += comment == 2 && stage == 2 ? 8.0 : 0.1;
                    actions[actionCount++] = (int)comment * 10 + stage;
                }
                active--; completed++;
                notBefore = XCASerialWorkflowAfterTerminalV44(now);
                assert(!XCASerialWorkflowMayStartV44(1,1,1,active,1,now+0.999,notBefore));
                now = notBefore;
            }
            assert(completed == 10 && active == 0 && actionCount == 25);
            /* First five: follow/card/text. Existing follows still receive both messages. */
            size_t cursor = 0;
            for (int comment = 0; comment < 10; comment++) {
                if (comment < 5) assert(actions[cursor++] == comment * 10 + 1);
                assert(actions[cursor++] == comment * 10 + 2);
                assert(actions[cursor++] == comment * 10 + 3);
            }
            assert(cursor == actionCount);
        ''')

    def test_cooldown_scope_and_read_backoff_cannot_bypass_fifo(self):
        self.run_policy(r'''
            double deadline = XCASerialWorkflowAfterTerminalV44(80.0);
            assert(deadline == 81.0);
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,80.999,deadline));
            assert(XCASerialWorkflowMayStartV44(1,1,1,0,1,81.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,0,90.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,1,1,90.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,10,1,90.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(0,1,1,0,1,90.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,0,1,0,1,90.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,0,0,1,90.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,NAN,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,90.0,NAN));
            assert(XCASerialWorkflowRemainingV44(79.0,deadline) == 2.0);
            assert(!XCASerialWorkflowFollowStateUsableV44("none",1,1,1));
            assert(!XCASerialWorkflowFollowStateUsableV44("follows",0,0,1));
            assert(!XCASerialWorkflowFollowStateUsableV44("unknown",0,1,1));
        ''')

    def test_failures_are_bounded_and_ambiguous_send_never_becomes_follow_skip(self):
        self.run_policy(r'''
            for (size_t failure = 1; failure < 5; failure++)
                assert(XCASerialWorkflowReadMayRetryV44(failure));
            assert(!XCASerialWorkflowReadMayRetryV44(5));
            assert(!XCASerialWorkflowReadMayRetryV44(100000));
            XCARecoveryInputV44 v = {.phase="follow_confirmed", .payloadComplete=1,
                .followConfirmed=1, .followAttempted=1};
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryCardV44);
            assert(XCASerialWorkflowFollowStateUsableV44("follows",0,1,1));
            v.phase="card_intent";
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryNeedsReviewV44);
            v.phase="card_submitted"; v.cardSubmitted=1;
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryNeedsReviewV44);
            v.phase="card_ack_confirmed"; v.cardVerified=1;
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryTextV44);
            v.phase="text_intent";
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryNeedsReviewV44);
            v.textVerified=1;
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryCompleteV44);
            double deadline=XCASerialWorkflowAfterTerminalV44(123.0);
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,123.5,deadline));
            assert(XCASerialWorkflowMayStartV44(1,1,1,0,1,124.0,deadline));
        ''')

    def test_production_queue_retains_payload_and_only_complete_receipts_compact(self):
        source = QUEUE.read_text(encoding="utf-8")
        persist = source.split("- (BOOL)persistJob:(XCAV33NativeJob *)job phase:(NSString *)phase result:(NSString *)result {", 1)[1].split("- (BOOL)persistVerification:", 1)[0]
        self.assertNotIn('if ([phase isEqual:@"queued"])', persist)
        for key in ("rawCardRow", "candidate", "messageText", "verification", "lastJournalPhase"):
            self.assertIn('@"' + key + '"', persist)
        self.assertIn('entry[@"manualReviewRequired"] = @YES', persist)
        complete = source.split("- (BOOL)hasCompleteExecutionReceiptForRecord:", 1)[1]
        self.assertIn("XCAV44RecoveryForEntry(entry) == XCARecoveryCompleteV44", complete)
        restore = source.split("- (void)restoreQueuedJobs {", 1)[1].split("- (void)finishPreflight:", 1)[0]
        self.assertIn("NSSortStable", restore)
        self.assertIn('review.status = @"needs_review"', restore)
        for scope in ("accountID", "enableEpoch", "cutoffAt"):
            self.assertIn('entry[@"' + scope + '"] isEqual:_context', restore)
        start = source.split("- (void)startPreparedJob:(XCAV33NativeJob *)job state:(NSString *)state {", 1)[1].split("- (BOOL)deferScheduledFollowRead:", 1)[0]
        self.assertLess(start.index("resetForRun:"), start.index("setResumeCheckpointV44:"))
        self.assertLess(start.index("setResumeCheckpointV44:"), start.index("offerCandidate:"))

    def test_checkpoint_merge_preserves_confirmations_intents_and_message_ids(self):
        source = QUEUE.read_text(encoding="utf-8")
        merge = source.split("static NSDictionary *XCAV44MergeCheckpoint", 1)[1].split("static BOOL XCAV44RecoveryPayloadComplete", 1)[0]
        for field in ("followConfirmed", "cardTransportVerified", "textTransportVerified",
                      "cardIntentPersisted", "textIntentPersisted", "cardSubmitted", "textSubmitted"):
            self.assertIn('@"' + field + '"', merge)
        self.assertIn('[durable[field] boolValue] || [checkpoint[field] boolValue] || [current[field] boolValue]', merge)
        self.assertIn('if (!kept.length) kept = incoming', merge)
        self.assertIn('value[@"receiptIdentityConflict"] = @YES', merge)
        persist = source.split("- (BOOL)persistJob:(XCAV33NativeJob *)job phase:(NSString *)phase result:(NSString *)result {", 1)[1].split("- (BOOL)persistVerification:", 1)[0]
        self.assertIn('XCAV44MergeCheckpoint(XCAV44Checkpoint(previous', persist)
        self.assertLess(persist.index('job.latest = verification.copy'), persist.index('@"followConfirmed":job.latest'))
        self.run_policy(r'''
            /* Reset/preflight defaults must never clear the saved confirmations. */
            XCARecoveryInputV44 durable = {.phase="card_ack_confirmed", .payloadComplete=1,
                .followConfirmed=1, .followAttempted=1, .cardIntent=1, .cardSubmitted=1, .cardVerified=1};
            XCARecoveryInputV44 fresh = {0};
            durable.followConfirmed |= fresh.followConfirmed;
            durable.cardVerified |= fresh.cardVerified;
            durable.cardIntent |= fresh.cardIntent;
            durable.cardSubmitted |= fresh.cardSubmitted;
            assert(XCAWorkflowRecoveryV44(durable) == XCARecoveryTextV44);
            durable.phase="card_intent"; durable.cardVerified=0; durable.cardSubmitted=0;
            assert(XCAWorkflowRecoveryV44(durable) == XCARecoveryNeedsReviewV44);
        ''')

    def test_stop_start_before_poll_keeps_selected_cooldown(self):
        source = QUEUE.read_text(encoding="utf-8")
        start = source.split("- (BOOL)startWithContext:", 1)[1].split("- (void)stop {", 1)[0]
        detach = source.split("- (void)detachPendingJobsV44:(NSString *)reason {", 1)[1].split("- (void)setTemplates:", 1)[0]
        for method in (start, detach):
            self.assertIn("XCASerialWorkflowAfterTerminalWithIntervalV48(", method)
            self.assertIn("_lastJobCooldownOriginUptimeV48", method)
            self.assertIn("XCATimingSettingsV48.shared.workflowIntervalSeconds", method)
        self.run_policy(r'''
            double terminal = 10.0, beforeQueuePoll = 10.01;
            double notBefore = XCASerialWorkflowAfterTerminalV44(beforeQueuePoll);
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,terminal+0.99,notBefore));
            assert(XCASerialWorkflowMayStartV44(1,1,1,0,1,notBefore,notBefore));
        ''')

    def test_inactive_read_receipts_do_not_disable_the_action_gate(self):
        source = QUEUE.read_text(encoding="utf-8")
        refresh = source.split("- (void)refreshFollowStateForScheduledMutation:", 1)[1].split("@end", 1)[0]
        self.assertIn("[self receiptContextCurrentV44]", refresh)
        self.assertIn("generation == self.generation", refresh)
        self.assertIn('[self.candidate[@"runID"] isEqual:self.context[@"runID"]]', refresh)
        action_scope = source.split("- (BOOL)executionContextCurrent:", 1)[1].split("- (BOOL)receiptContextCurrentV44:", 1)[0]
        self.assertIn("UIApplicationStateActive", action_scope)
        self.assertIn("self.contextValidator", action_scope)
        receipt_scope = source.split("- (BOOL)receiptContextCurrentV44:", 1)[1].split("- (id)verifiedChatForUser:", 1)[0]
        self.assertNotIn("UIApplicationStateActive", receipt_scope)
        self.assertIn("self.receiptContextValidatorV44", receipt_scope)
        self.assertIn('monitoring[@"storageFailure"]', receipt_scope)
        self.assertIn("_journalBlocked", receipt_scope)


if __name__ == "__main__":
    unittest.main()
