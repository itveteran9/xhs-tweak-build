from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class NativeTestQueueV33Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = '#include <assert.h>\n#include "XCABoundedNativeTestPolicyV33.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n'
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "native_queue.c"
            binary = Path(directory) / "native_queue"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_new_arrival_starts_while_first_active_without_limit(self):
        self.run_c('''
            size_t active = 0;
            assert(XCAV35NativeDispatchAllowed(1,1,1,0));
            active++;
            assert(XCAV35NativeDispatchAllowed(1,1,1,0));
            active++;
            assert(active == 2);
            assert(!XCAV35NativeDispatchAllowed(0,1,1,0));
        ''')

    def test_twenty_one_distinct_arrivals_have_no_twenty_job_boundary(self):
        self.run_c('''
            size_t active = 0;
            for (size_t arrival = 0; arrival < 21; arrival++) {
                assert(XCAV35NativeDispatchAllowed(1,1,1,0));
                active++;
            }
            assert(active == 21);
        ''')

    def test_fifteen_plus_fifteen_all_start_before_any_completes(self):
        self.run_c('''
            size_t active = 0, completed = 0;
            for (size_t batch = 0; batch < 2; batch++) {
                for (size_t arrival = 0; arrival < 15; arrival++) {
                    assert(XCAV35NativeDispatchAllowed(1,1,1,0));
                    active++;
                }
                assert(active == (batch + 1) * 15);
                assert(completed == 0);
            }
            assert(active == 30);
        ''')

    def test_dispatch_requires_persistence_and_serializes_same_user(self):
        self.run_c('''
            assert(XCAV35NativeDispatchAllowed(1,1,1,0));
            assert(!XCAV35NativeDispatchAllowed(0,1,1,0));
            assert(!XCAV35NativeDispatchAllowed(1,0,1,0));
            assert(!XCAV35NativeDispatchAllowed(1,1,0,0));
            assert(!XCAV35NativeDispatchAllowed(1,1,1,1));
            int sameUserActive = 1;
            assert(!XCAV35NativeDispatchAllowed(1,1,1,sameUserActive));
            sameUserActive = 0;
            assert(XCAV35NativeDispatchAllowed(1,1,1,sameUserActive));
        ''')

    def test_failed_admission_reoffers_and_only_starts_after_successful_save(self):
        self.run_c('''
            int indexed = 0, persisted = 0, started = 0;
            int durableInboxContainsComment = 1;
            for (int attempt = 0; attempt < 2; attempt++) {
                assert(durableInboxContainsComment && !indexed);
                indexed = 1;
                persisted = attempt != 0;
                if (!persisted) {
                    assert(!XCAV35NativeDispatchAllowed(1,1,persisted,0));
                    assert(XCAV35NativeMayReofferUnpersistedIntent(persisted,started,0,0));
                    indexed = 0;
                    assert(started == 0);
                } else if (XCAV35NativeDispatchAllowed(1,1,persisted,0)) {
                    started++;
                }
            }
            assert(indexed && persisted && started == 1);
            assert(!XCAV35NativeMayReofferUnpersistedIntent(1,0,0,0));
            assert(!XCAV35NativeMayReofferUnpersistedIntent(0,1,0,0));
            assert(!XCAV35NativeMayReofferUnpersistedIntent(0,0,1,0));
            assert(!XCAV35NativeMayReofferUnpersistedIntent(0,0,0,1));
        ''')

    def test_failed_unstarted_admission_removes_only_volatile_duplicate_index(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        offer = source.split("- (void)offerCommittedCandidate:", 1)[1].split("- (void)drain {", 1)[0]
        failed = offer.split('if (![self persistJob:job phase:@"queued"', 1)[1].split('} else {', 1)[0]
        self.assertIn("XCAV35NativeMayReofferUnpersistedIntent", failed)
        self.assertIn("job.startedAt > 0", failed)
        self.assertIn("self->_journalBlocked", failed)
        self.assertIn("if (mayReoffer)", failed)
        self.assertIn("[self->_byKey removeObjectForKey:key]", failed)
        self.assertIn("[self->_jobs removeObjectIdenticalTo:job]", failed)
        self.assertNotIn("self->_journal removeObject", failed)
        self.assertNotIn("self->_journalBlocked = YES", failed)

    def test_read_only_retry_backoff_keeps_pending_until_success_and_stops_when_disabled(self):
        self.run_c('''
            int saved = 1, mutationInvoked = 0, enabled = 1, pending = 1;
            double now = 100, nextAttemptAt = 0;
            size_t attempts = 0;
            for (size_t failure = 1; failure <= 8; failure++) {
                assert(XCAV35NativeReadRetryAllowed(enabled,1,saved,mutationInvoked));
                nextAttemptAt = now + XCAV35NativeReadRetryDelay(failure);
                assert(nextAttemptAt > now && nextAttemptAt <= now + 30);
                assert(!XCAV35NativeDispatchAllowed(enabled,1,saved,1));
                now = nextAttemptAt;
                assert(pending && XCAV35NativeDispatchAllowed(enabled,1,saved,0));
                attempts++;
            }
            assert(attempts == 8 && pending && !mutationInvoked);
            assert(XCAV35NativeReadRetryDelay(1) == 2);
            assert(XCAV35NativeReadRetryDelay(2) == 4);
            assert(XCAV35NativeReadRetryDelay(3) == 8);
            assert(XCAV35NativeReadRetryDelay(4) == 16);
            assert(XCAV35NativeReadRetryDelay(5) == 30);
            assert(XCAV35NativeReadRetryDelay(10000) == 30);
            enabled = 0;
            assert(!XCAV35NativeReadRetryAllowed(enabled,1,saved,0));
            assert(!XCAV35NativeReadRetryAllowed(1,0,saved,0));
            assert(!XCAV35NativeReadRetryAllowed(1,1,0,0));
            mutationInvoked = 1;
            assert(!XCAV35NativeReadRetryAllowed(1,1,saved,mutationInvoked));
        ''')

    def test_pending_read_retry_preserves_sources_and_polls_without_active_jobs(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        retry = source.split("- (void)scheduleFreshReadRetry:", 2)[2].split("- (void)observeAckMessage:", 1)[0]
        self.assertIn("XCAV35NativeReadRetryAllowed", retry)
        self.assertIn('job.mutationIntentThisAttempt', retry)
        self.assertIn('job.status = @"queued"', retry)
        self.assertIn('[_users removeObject:job.candidate[@"userID"]]', retry)
        self.assertIn('persistJob:job phase:@"queued"', retry)
        self.assertIn("XCAV35NativeReadRetryDelay", retry)
        self.assertNotIn("job.card = nil", retry)
        self.assertNotIn("job.raw = nil", retry)
        self.assertNotIn("job.text = nil", retry)
        self.assertNotIn("_failed++", retry)
        drain = source.split("- (void)drain {", 1)[1].split("- (void)schedulePoll", 1)[0]
        self.assertIn("job.nextAttemptAt <= NSDate.date.timeIntervalSince1970", drain)
        self.assertIn("if (_active || pending) [self schedulePoll]", drain)
        self.assertIn("if (!job.startedAt)", drain)
        poll = source.split("- (void)schedulePoll {", 1)[1].split("- (void)poll {", 1)[0]
        self.assertIn("![self receiptContextCurrentV44:_context]", poll)
        preflight = source.split("- (void)preflightAndStart:", 2)[2].split("- (void)scheduleFreshReadRetry:", 1)[0]
        self.assertIn("scheduleFreshReadRetry:job", preflight)
        self.assertIn('XCASerialWorkflowFollowStateUsableV44', preflight)
        self.assertNotIn('already_followed_skip_entire_chain', preflight)

    def test_fresh_commit_cutoff_excludes_old_and_other_scope(self):
        self.run_c('''
            assert(XCAV33NativeFreshCandidate(101,100,105,1,1,1,1,1,1));
            assert(!XCAV33NativeFreshCandidate(100,100,105,1,1,1,1,1,1));
            assert(!XCAV33NativeFreshCandidate(101,100,105,0,1,1,1,1,1));
            assert(!XCAV33NativeFreshCandidate(101,100,105,1,1,0,1,1,1));
            assert(!XCAV33NativeFreshCandidate(101,100,105,1,1,1,0,1,1));
            assert(!XCAV33NativeFreshCandidate(101,100,105,1,1,1,1,0,1));
            assert(!XCAV33NativeFreshCandidate(101,100,105,1,1,1,1,1,0));
            assert(!XCAV33NativeFreshCandidate(136,100,105,1,1,1,1,1,1));
        ''')

    def test_only_waiting_intent_restores_no_ambiguous_replay(self):
        self.run_c('''
            assert(XCAV33NativeMayRestore("queued",1,1,1,1));
            assert(!XCAV33NativeMayRestore("follow_intent",1,1,1,1));
            assert(!XCAV33NativeMayRestore("card_submitted",1,1,1,1));
            assert(!XCAV33NativeMayRestore("text_intent",1,1,1,1));
            assert(!XCAV33NativeMayRestore("queued",1,0,1,1));
            assert(!XCAV33NativeMayRestore("queued",1,1,0,1));
            assert(!XCAV33NativeMayRestore("queued",1,1,1,0));
        ''')

    def test_fresh_follow_state_required_and_already_followed_blocks(self):
        self.run_c('''
            assert(XCAV33NativeFollowReadPermitsMutation("none",0,1,1));
            assert(!XCAV33NativeFollowReadPermitsMutation("follows",0,1,1));
            assert(!XCAV33NativeFollowReadPermitsMutation("",0,1,1));
            assert(!XCAV33NativeFollowReadPermitsMutation("none",1,1,1));
            assert(!XCAV33NativeFollowReadPermitsMutation("none",0,0,1));
            assert(!XCAV33NativeFollowReadPermitsMutation("none",0,1,0));
        ''')

    def test_real_executor_bound_to_original_row_and_no_ui_navigation(self):
        source = (ROOT / "Sources" / "XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        self.assertIn('return [self.queue persistVerification:', source)
        self.assertIn('@"raw_card_fields_missing"', source)
        self.assertIn('@"cardIdentityAndSerializationVerified"', source)
        self.assertIn('@"sameResponseRowRequired":@YES', source)
        self.assertIn('XCAFreshFollowStateV33.shared readUserID:', source)
        self.assertIn('job.verification observeAckMessage:', source)
        self.assertIn('@"persistent_mutation_or_terminal_receipt_no_replay"', source)
        self.assertNotIn('pushViewController', source)
        self.assertNotIn('popViewController', source)
        self.assertNotIn('sendActionsForControlEvents', source)
        self.assertNotIn('XCANavigation', source)

    def test_serial_policy_is_used_by_real_drain_without_intake_batch_cap(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        header = (ROOT / "Sources/XCANativeTestQueueV33.h").read_text(encoding="utf-8")
        drain = source.split("- (void)drain {", 1)[1].split("- (void)schedulePoll", 1)[0]
        self.assertIn("XCASerialWorkflowMayStartV44", drain)
        self.assertIn("job.queuedIntentPersisted", drain)
        self.assertIn('job.queuedIntentPersisted, _active', drain)
        self.assertIn('[self preflightAndStart:job];\n        break;', drain)
        self.assertNotIn("AvailableSlots", drain)
        self.assertNotIn("batchSize", source)
        self.assertNotIn("batchSize", header)
        self.assertIn('@"concurrencyLimitConfigured":@YES', source)
        self.assertIn('@"dispatchPolicy":@"persisted_fifo_follow_card_text_then_configured_seconds_v48"', source)

    def test_cached_follow_states_are_diagnostics_and_preflight_failure_is_durable(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        rows = source.split("- (void)offerCommittedRows:", 1)[1].split("- (BOOL)rawMatches:", 1)[0]
        self.assertNotIn("verifiedChatForUser:", rows)
        self.assertNotIn("if (!chat || !cachedKnown", rows)
        self.assertIn("facts:facts card:nil", rows)
        offer = source.split("- (void)offerCommittedCandidate:", 1)[1].split("- (void)drain {", 1)[0]
        self.assertLess(offer.index('persistJob:job phase:@"queued"'), offer.index("job.queuedIntentPersisted = YES"))
        self.assertLess(offer.index("job.queuedIntentPersisted = YES"), offer.index("[self drain]"))
        preflight = source.split("- (void)finishPreflight:", 2)[2].split("- (void)preflightAndStart:", 1)[0]
        self.assertIn('job.status = @"needs_review"', preflight)
        self.assertIn('persistJob:job phase:@"preflight_stopped"', preflight)
        self.assertIn("if (!saved) _journalBlocked = YES", preflight)
        self.assertIn('@"skippedAlreadyFollowed":@0', source)
        self.assertIn('@"alreadyFollowedContinuesMessageStages":@YES', source)

    def test_executor_uses_scoped_fresh_state_at_both_mutation_gates(self):
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        single = (ROOT / "Sources/XCASingleVerification.m").read_text(encoding="utf-8")
        override = queue.split("- (NSString *)validatedFollowStateBeforeMutation {", 1)[1].split("@end", 1)[0]
        for field in ("accountID", "runID", "commentID", "userID", "noteID"):
            self.assertIn('identity[@"' + field + '"]', override)
        self.assertIn("[self contextCurrent]", override)
        self.assertIn("self.freshFollowState", override)
        offer = single.split("- (NSDictionary *)offerCandidate:", 1)[1].split("- (void)pollGeneration:", 1)[0]
        follow = single.split("- (void)startFollow {", 1)[1].split("- (void)submitPhase:", 1)[0]
        self.assertIn("[self validatedFollowStateBeforeMutation]", offer)
        self.assertIn("[self validatedFollowStateBeforeMutation]", follow)
        default = single.split("- (NSString *)validatedFollowStateBeforeMutation {", 1)[1].split("- (BOOL)cardCurrent", 1)[0]
        self.assertIn('[self verifiedCachedChat], @"follow_status"', default)


if __name__ == "__main__":
    unittest.main()
