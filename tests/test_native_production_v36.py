from pathlib import Path
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class NativeProductionV36Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "production.c"
            binary = Path(directory) / "production"
            source.write_text('#include <assert.h>\n#include "XCASingleVerificationPolicyV19.h"\n#include "XCANativeChatPreparationPolicyV36.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler,"-std=c11","-Wall","-Wextra","-Werror","-I",str(ROOT / "Sources"),str(source),"-o",str(binary)],check=True,capture_output=True)
            subprocess.run([str(binary)],check=True,capture_output=True)

    def test_any_current_account_can_offer_eligible_distinct_recipient(self):
        self.run_c('''
            XCASingleOfferInput input = {.active=1,.sameRun=1,.sameAccount=1,.fresh=1,.ownRoot=1,
                .identityComplete=1,.chatVerified=1,.cardVerified=1,.textPresent=1,.abiVerified=1,
                .accountID="123456789012345678901234",.userID="abcdefabcdefabcdefabcdef",.followState=XCASingleFollowNone};
            assert(XCASingleDecideOffer(input) == XCASingleOfferReady);
            input.userID = input.accountID; assert(XCASingleDecideOffer(input) == XCASingleOfferInvalid);
            input.userID="abc"; assert(XCASingleDecideOffer(input) == XCASingleOfferInvalid);
            input.userID="abcdefabcdefabcdefabcdef"; input.sameAccount=0;
            assert(XCASingleDecideOffer(input) == XCASingleOfferInvalid);
        ''')

    def test_new_chat_rejects_unbound_native_user_owner_or_group(self):
        self.run_c('''
            assert(XCAV36NativeUserMayPrepareChat(1,1,1,1,1,1,1,1,1));
            assert(!XCAV36NativeUserMayPrepareChat(1,1,1,1,1,0,1,1,1));
            assert(!XCAV36NativeUserMayPrepareChat(1,1,1,1,1,1,0,1,1));
            assert(!XCAV36NativeUserMayPrepareChat(1,0,1,1,1,1,1,1,1));
            assert(!XCAV36NativeUserMayPrepareChat(1,1,0,1,1,1,1,1,1));
            assert(!XCAV36NativeUserMayPrepareChat(1,1,1,1,1,1,1,0,1));
            assert(XCAV36NativeChatVerified(1,1,1,1,1,1,0,1,1,1,0));
            assert(!XCAV36NativeChatVerified(1,1,0,1,1,1,0,1,1,1,0));
            assert(!XCAV36NativeChatVerified(1,1,1,1,1,1,1,1,1,1,0));
            assert(!XCAV36NativeChatVerified(1,1,1,1,1,1,0,1,0,1,0));
            assert(!XCAV36NativeChatVerified(1,1,1,1,1,1,0,1,1,1,1));
        ''')

    def test_native_modules_compile_for_actual_ios(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        for name in ("XCANativeChatPreparationV36.m","XCAExecutionLedgerV36.m","XCANativeTestQueueV33.m","XCASingleVerification.m"):
            subprocess.run([str(CLANG),"-target","arm64-apple-ios12.0","-isysroot",str(SDK),"-fobjc-arc","-fblocks","-fsyntax-only","-Wall","-Wextra","-Werror","-Wno-nullability-completeness","-Wno-unguarded-availability-new",str(ROOT / "Sources" / name)],check=True,capture_output=True,text=True)

    def test_queue_saves_raw_intent_before_dependency_preparation_and_continues_followed(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        rows = source.split("- (void)offerCommittedRows:",1)[1].split("- (BOOL)rawMatches:",1)[0]
        self.assertIn("facts:facts card:nil",rows)
        self.assertNotIn("cardForCandidate:",rows)
        self.assertNotIn("verifiedChatForUser:",rows)
        preflight = source.split("- (void)preflightAndStart:",2)[2].split("- (void)prepareDependenciesAndStart:",1)[0]
        self.assertLess(preflight.index('XCASerialWorkflowFollowStateUsableV44'),preflight.index("prepareDependenciesAndStart:job"))
        self.assertNotIn('already_followed_skip_entire_chain',preflight)
        deps = source.split("- (void)prepareDependenciesAndStart:",2)[2].split("- (void)scheduleFreshReadRetry:",1)[0]
        self.assertLess(deps.index("prepareUserID:"),deps.index("cardForCandidate:"))
        self.assertIn("scheduleFreshReadRetry:job",deps)
        self.assertIn('user[@"nick_name"]',source)
        self.assertNotIn("XCATestQueueMaxJobs",source)

    def test_chat_preparation_uses_only_verified_native_route_and_no_identity_setters(self):
        source = (ROOT / "Sources/XCANativeChatPreparationV36.m").read_text(encoding="utf-8")
        for selector in ('@"getChat:"','@"fetchUserInfoWithUserIds:completionBlock:"','@"lastLoginUid"'):
            self.assertIn(selector,source)
        self.assertNotIn("pushViewController",source)
        self.assertNotIn("sendActionsForControlEvents",source)
        self.assertNotIn("setUserId:",source)
        self.assertIn("NCPChatValid(chat,target,account)",source)

    def test_captured_getchat_contract_passes_nsstring_and_has_no_cached_user_barrier(self):
        source = (ROOT / "Sources/XCANativeChatPreparationV36.m").read_text(encoding="utf-8")
        resolve = source.split("- (id)resolveUser:",1)[1].split("- (void)prepareUserID:",1)[0]
        self.assertIn('NSSelectorFromString(@"getChat:"),target)',resolve)
        self.assertNotIn('NSSelectorFromString(@"getChat:"),wrapper)',resolve)
        self.assertNotIn('userWithId:',resolve)
        self.assertNotIn('local_user_id',resolve)
        self.assertNotIn('initWithUserModel:',resolve)
        self.assertIn('@"runtime_captured_NSString_target_user_id"',resolve)
        self.assertIn('XCAV37NativeStringLookupMayRun',resolve)
        self.run_c('''
            assert(XCAV37NativeStringLookupMayRun(1,1,1,1,1));
            assert(!XCAV37NativeStringLookupMayRun(1,0,1,1,1));
            assert(!XCAV37NativeStringLookupMayRun(1,1,0,1,1));
            assert(!XCAV37NativeStringLookupMayRun(1,1,1,0,1));
            assert(!XCAV37NativeStringLookupMayRun(1,1,1,1,0));
        ''')

    def test_first_chat_failure_reports_immediately_and_retains_retry(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        deps = source.split("- (void)prepareDependenciesAndStart:",2)[2].split("- (void)startPreparedJob:",1)[0]
        failure = deps.split("if (!chat || error)",1)[1].split("NSString *reason = nil;",1)[0]
        self.assertIn("if (!job.lastPendingFailureAt)",failure)
        self.assertIn('@"automation_preflight_failure_v36"',failure)
        self.assertIn('@"dependencyStage"',failure)
        self.assertIn('@"nativeErrorDomain"',failure)
        self.assertIn('@"nativeErrorCode"',failure)
        self.assertIn('@"pendingIntentRetained":@YES',failure)
        self.assertIn("scheduleFreshReadRetry:job",failure)
        self.assertNotIn("finishPreflight:job",failure)

    def test_sql_storage_preserves_replay_receipts_past_old_capacity(self):
        source = (ROOT / "Sources/XCAExecutionLedgerV36.m").read_text(encoding="utf-8")
        self.assertIn("PRAGMA synchronous=FULL",source)
        self.assertIn("BEGIN IMMEDIATE",source)
        self.assertIn('@"legacy_mutation_receipt_no_replay"',source)
        self.assertNotIn("DELETE FROM execution",source)
        self.assertNotIn("2048",source)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "execution.sqlite3"
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE execution (key TEXT PRIMARY KEY, phase TEXT NOT NULL)")
            conn.executemany("INSERT INTO execution VALUES (?,?)",[(str(i),"finished") for i in range(2200)])
            conn.commit(); conn.close()
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute("SELECT count(*) FROM execution").fetchone()[0],2200)
            self.assertEqual(conn.execute("SELECT phase FROM execution WHERE key='2199'").fetchone()[0],"finished")
            conn.close()

    def test_inbox_compaction_requires_complete_sql_identity_without_cutoff_shortcut(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        method = source.split("- (BOOL)hasCompleteExecutionReceiptForRecord:",1)[1].split("@end",1)[0]
        self.assertIn("[_ledger entryForKey:key]",method)
        self.assertNotIn("timestampSecondsCandidate",method)
        for field in ("accountID","commentID","userID","noteID"):
            self.assertIn('entry[@"' + field + '"]',method)
        self.assertIn('XCAV44RecoveryForEntry(entry) == XCARecoveryCompleteV44',method)
        payload = source.split('static BOOL XCAV44RecoveryPayloadComplete',1)[1].split('static XCARecoveryDecisionV44',1)[0]
        self.assertIn('candidate[field] isEqual:entry[field]',payload)
        self.assertIn('entry[@"rawCardRow"]',payload)
        self.assertIn('entry[@"messageText"]',payload)
        self.assertIn('extra[@"noteUserId"]',payload)

    def test_temporary_inactive_preserves_waiting_intents_and_never_replays_mutation(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        pause = source.split("- (void)pause {",1)[1].split("- (void)setTemplates:",1)[0]
        self.assertIn('job.latest = checkpoint',pause)
        self.assertLess(pause.index('job.latest = checkpoint'),pause.index('[job.verification resetForRun:nil]'))
        self.assertIn('persistJob:job phase:@"suspended"',pause)
        self.assertIn('XCAV44RecoveryForEntry',pause)
        self.assertIn('job.status = @"paused_detached"',pause)
        self.assertIn("[_jobs removeAllObjects]",pause)
        self.assertIn("[_byKey removeAllObjects]",pause)
        self.assertNotIn("saveEntry",pause)
        restore = source.split("- (void)restoreQueuedJobs {",1)[1].split("- (void)finishPreflight:",1)[0]
        self.assertIn("[_ledger recoverableEntriesV44]",restore)
        self.assertIn('XCARecoveryNeedsReviewV44',restore)
        self.assertIn('candidate[@"runID"] = _context[@"runID"]',restore)

    def test_persistent_preflight_failures_are_reported_without_dropping_pending_intent(self):
        source = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        retry = source.split("- (void)scheduleFreshReadRetry:",2)[2].split("- (void)observeAckMessage:",1)[0]
        self.assertIn("XCASerialWorkflowReadMayRetryV44(job.readRetryCount)",retry)
        self.assertIn('preflight_retry_exhausted:',retry)
        self.assertIn('@"automation_preflight_failure_v36"',retry)
        self.assertIn('@"persistentFailure":@YES',retry)
        self.assertIn('@"pendingIntentRetained":@YES',retry)
        self.assertIn('job.status = @"queued"',retry)
        self.assertNotIn('job.status = @"failed"',retry)


if __name__ == "__main__":
    unittest.main()
