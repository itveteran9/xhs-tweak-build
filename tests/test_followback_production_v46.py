"""V46 must normalize relationship direction before the unchanged serial queue.

The V45 cold-chat trace ending 124945-C97BC238 observed no cached chat, fresh
fans, explicit follow next both + completed, then successful card/text ACKs.
These tests preserve that preparation path and the V44 execution boundaries.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class FollowBackProductionV46Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "production.c"
            binary = Path(directory) / "production"
            source.write_text(
                '#include <assert.h>\n#include <string.h>\n'
                '#include "XCAFreshFollowPolicyV33.h"\n'
                '#include "XCASerialWorkflowPolicyV44.h"\n'
                '#include "XCASingleVerificationPolicyV44.h"\n'
                '#include "XCAWorkflowRecoveryPolicyV44.h"\n'
                '#include "XCANativeChatPreparationPolicyV36.h"\n'
                'int main(void) {\n' + body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_raw_four_states_reach_existing_offer_and_whole_comment_serial_gate(self):
        self.run_c(r'''
            const char *account = "64da351c000000000100d766";
            const char *user = "6733706a000000001d02c75e";
            const char *raw[] = {"none", "fans", "follows", "both"};
            const char *expected[] = {"none", "none", "follows", "follows"};
            int actions[12], count = 0, follows = 0, cards = 0, texts = 0;
            size_t active = 0;
            double now = 100, notBefore = 0;
            for (unsigned comment = 0; comment < 4; comment++) {
                XCAFreshFollowValueV33 value = XCAFreshFollowCandidateV33(user, user, raw[comment], 0, 0);
                assert(XCAFreshFollowMayResolveV33(1, 1, 0, value));
                assert(!XCAFreshFollowMayResolveV33(1, 0, 0, value));
                assert(!XCAFreshFollowMayResolveV33(0, 1, 0, value));
                const char *canonical = value == XCAFreshFollowFollowsV33 ? "follows" : "none";
                assert(!strcmp(canonical, expected[comment]));
                assert(XCASerialWorkflowFollowStateUsableV44(canonical, 0, 1, 1));
                XCASingleOfferInput offer = {
                    .active=1, .sameRun=1, .sameAccount=1, .fresh=1, .ownRoot=1,
                    .identityComplete=1, .chatVerified=1, .cardVerified=1, .textPresent=1,
                    .abiVerified=1, .accountID=account, .userID=user,
                    .followState=value == XCAFreshFollowFollowsV33 ? XCASingleFollowAlready : XCASingleFollowNone
                };
                assert(XCASingleDecideOfferV44(offer) == XCASingleOfferReady);
                assert(XCASerialWorkflowMayStartV44(1,1,1,active,1,now,notBefore));
                ++active;
                if (offer.followState == XCASingleFollowNone) {
                    actions[count++] = (int)comment * 10 + 1; ++follows;
                    assert(XCAFollowRelationAlreadyFollowingV46(comment == 1 ? "both" : "follows"));
                    assert(!XCASingleFollowConfirmed(1,1,0,0,0));
                    assert(XCASingleFollowConfirmed(1,1,1,0,0));
                }
                for (int phase = 2; phase <= 3; phase++) {
                    assert(!XCASerialWorkflowMayStartV44(1,1,1,active,1,now,notBefore));
                    actions[count++] = (int)comment * 10 + phase;
                    if (phase == 2) ++cards; else ++texts;
                    now += phase == 2 && comment == 1 ? 8.0 : 0.1;
                }
                --active;
                notBefore = XCASerialWorkflowAfterTerminalV44(now);
                assert(!XCASerialWorkflowMayStartV44(1,1,1,active,1,now+0.999,notBefore));
                now = notBefore;
            }
            assert(follows == 2 && cards == 4 && texts == 4 && count == 10 && active == 0);
            const int expectedOrder[] = {1,2,3,11,12,13,22,23,32,33};
            for (int i = 0; i < count; ++i) assert(actions[i] == expectedOrder[i]);
            assert(XCAFreshFollowCandidateV33(user, account, "fans", 0, 0) == XCAFreshFollowUnknownV33);
            assert(XCAFreshFollowCandidateV33(user, user, "both", 1, 0) == XCAFreshFollowUnknownV33);
            assert(XCAFreshFollowCandidateV33(user, user, "both", 0, 1) == XCAFreshFollowUnknownV33);
            assert(XCAFreshFollowCandidateV33(user, user, "friend", 0, 0) == XCAFreshFollowUnknownV33);
        ''')

    def test_existing_follow_never_converts_an_ambiguous_send_to_complete(self):
        self.run_c(r'''
            XCARecoveryInputV44 v = {.phase="follow_confirmed", .payloadComplete=1, .followConfirmed=1};
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryCardV44);
            assert(!strcmp(XCAFollowRelationCanonicalV46("both"), "follows"));
            v.cardIntent = 1; v.phase="card_intent";
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryNeedsReviewV44);
            v.cardVerified = 1; v.phase="card_ack_confirmed";
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryTextV44);
            v.textIntent = 1; v.phase="text_intent";
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryNeedsReviewV44);
            v.textVerified = 1;
            assert(XCAWorkflowRecoveryV44(v) == XCARecoveryCompleteV44);
        ''')

    def test_same_user_new_comment_is_not_filtered_as_a_duplicate_user(self):
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        admission = queue.split("- (void)offerCommittedCandidate:", 1)[1].split("- (void)drain {", 1)[0]
        self.assertIn('stringWithFormat:@"%@/%@", account, comment', admission)
        self.assertIn("self->_byKey[key]", admission)
        self.assertNotIn("_users containsObject:", queue)
        self.assertNotIn("followed", admission)
        for guard in ("enableEpoch", "runID", "accountID", "rawMatches:"):
            self.assertIn(guard, admission)
        restore = queue.split("- (void)restoreQueuedJobs {", 1)[1].split("- (void)finishPreflight:", 1)[0]
        for guard in ("enableEpoch", "cutoffAt", "accountID", "XCARecoveryNeedsReviewV44"):
            self.assertIn(guard, restore)

    def test_all_fresh_queue_checks_consume_the_same_canonical_reader(self):
        reader = (ROOT / "Sources/XCAFreshFollowStateV33.m").read_text(encoding="utf-8")
        finish = reader.split("- (void)finish:(XCAFreshFollowOperationV33 *)operation reason:(NSString *)reason success:(BOOL)success {", 1)[1]
        finish = finish.split("- (void)readUserID:", 1)[0]
        self.assertIn('operation.observed == XCAFreshFollowFollowsV33 ? @"follows" : @"none"', finish)
        self.assertIn("self.latest = operation.evidence.copy", finish)
        self.assertIn("completion(state, self.latest, error)", finish)
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        self.assertEqual(queue.count("[XCAFreshFollowStateV33.shared readUserID:"), 3)
        refresh = queue.split("- (void)refreshFollowStateForScheduledMutation:", 1)[1].split("@end", 1)[0]
        self.assertIn('([state isEqual:@"none"] || [state isEqual:@"follows"])', refresh)
        prepared = queue.split("- (void)startPreparedJob:(XCAV33NativeJob *)job state:(NSString *)state {", 1)[1]
        prepared = prepared.split("- (BOOL)deferScheduledFollowRead:", 1)[0]
        self.assertIn('facts[@"followed"] = @([state isEqual:@"follows"])', prepared)
        self.assertIn("verification.freshFollowState = state", prepared)

    def test_first_cold_chat_retains_fetched_user_constructor_and_identity_guards(self):
        source = (ROOT / "Sources/XCANativeChatPreparationV36.m").read_text(encoding="utf-8")
        prepare = source.split("- (void)prepareUserID:", 1)[1].split("- (id)chatFromFetchedUser:", 1)[0]
        self.assertLess(prepare.index("resolveUser:userID"), prepare.index('@"fetchUserInfoWithUserIds:completionBlock:"'))
        for field in ("void (^callback)(NSArray *,NSArray *,NSError *)", "chatFromFetchedUser:selected",
                      "matchingNativeUserModelCount", "native_user_info_callback_target_model_conflict"):
            self.assertIn(field, prepare)
        constructor = source.split("- (id)chatFromFetchedUser:", 1)[1]
        self.assertLess(constructor.index('NSSelectorFromString(@"setChat_id:")'), constructor.index('NSSelectorFromString(@"updateWithUserModel:")'))
        self.assertIn("NCPChatValid(chat,target,account)", constructor)
        for forbidden in ('@"none"', '@"follows"', '@"fans"', '@"both"', "followWithId:", "sendTextMessageWithText:"):
            self.assertNotIn(forbidden, source)
        self.run_c(r'''
            assert(XCAV40FetchedUserMayBuildChat(1,1,1,0,0,1,1,1));
            assert(XCAV40FetchedUserMayBindChatID(1,1,1,1,1,1));
            assert(!XCAV40FetchedUserMayBindChatID(1,1,1,1,0,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,1,0,1,1,1,1));
            assert(XCAV36NativeChatVerified(1,1,1,1,1,1,0,1,1,1,0));
            assert(!XCAV36NativeChatVerified(1,1,0,1,1,1,0,1,1,1,0));
        ''')

    def test_actual_preprocessed_production_path_has_no_analysis_mode_or_legacy_driver(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        flags = [str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                 "-fobjc-arc", "-fblocks", "-Wno-deprecated-declarations",
                 "-Wno-nullability-completeness", "-Wno-unguarded-availability-new"]
        runtime = subprocess.run(flags + ["-E", str(ROOT / "Sources/XCARuntime.m")],
                                 check=True, capture_output=True, text=True).stdout
        install = runtime.split("- (void)install {", 1)[1].split("- (void)startAnalysis", 1)[0]
        self.assertIn("installProductionV36", install)
        self.assertNotIn("XCAHook(NSClassFromString", install)
        start = runtime.split("- (BOOL)startProductionV36:(NSError **)error {", 1)[1].split("- (void)rebindAutomationToAccountV43:", 1)[0]
        self.assertIn("XCANativeTestQueueV33.shared startWithContext:self.nativeTestContext", start)
        self.assertIn("XCAHeadlessReadResumeV33", start)
        for forbidden in ("startFollowBackAnalysisV45", "installFollowBackAnalysisV45", "readFollowBackStateV45",
                          "XHSFollowBackAnalysisInboxV45", "XHSFollowBackAnalysisLedgerV45"):
            self.assertNotIn(forbidden, runtime)
        for name in ("XCARuntime.m", "XCANativeTestQueueV33.m", "XCASingleVerification.m", "XCAFreshFollowStateV33.m"):
            subprocess.run(flags + ["-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                           "-Wno-unused-function", "-Wno-unused-parameter", str(ROOT / "Sources" / name)],
                           check=True, capture_output=True, text=True)
        for name, expected in (("XCADurableInboxV33.m", '@"XHSCommentAssistantDurableInbox"'),
                               ("XCAExecutionLedgerV36.m", '@"XHSCommentAssistantV36"')):
            source = (ROOT / "Sources" / name).read_text(encoding="utf-8")
            self.assertIn(expected, source)
            self.assertNotIn("AnalysisV45", source)


if __name__ == "__main__":
    unittest.main()
