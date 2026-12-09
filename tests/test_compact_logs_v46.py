from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CompactLogsV46Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'log_policy.c'
            binary = Path(folder) / 'log_policy'
            source.write_text('#include <assert.h>\n#include "XCACompactLogPolicyV46.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', str(ROOT/'Sources'),
                            str(source), '-o', str(binary)], check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_idle_polls_shrink_but_each_comment_keeps_admission_start_and_terminal(self):
        self.run_c(r'''
            const char *polls[] = {"automation_test_read_preflight", "automation_test_read_started",
                "automation_test_read_subscribed", "automation_test_read_response", "automation_test_read_validated_response",
                "automation_test_read_observer_delivered", "automation_test_read_completed"};
            int dropped = 0, queued = 0, started = 0, terminal = 0;
            for (int round = 0; round < 100; round++) for (unsigned i=0; i<7; i++)
                dropped += !XCACompactLogKeepV46((XCACompactLogInputV46){.kind=polls[i]});
            for (int comment = 0; comment < 10; comment++) {
                queued += XCACompactLogKeepV46((XCACompactLogInputV46){.kind="native_test_candidate_queued_v33"});
                started += XCACompactLogKeepV46((XCACompactLogInputV46){.kind="native_test_job_started_v33"});
                terminal += XCACompactLogKeepV46((XCACompactLogInputV46){.kind="native_test_job_finished_v33",.success=true});
                assert(!XCACompactLogKeepV46((XCACompactLogInputV46){.kind="native_test_candidate_duplicate_v33"}));
                assert(!XCACompactLogKeepV46((XCACompactLogInputV46){.kind="arrival_track_observed"}));
                assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind="native_test_follow_state_read_v33",.freshResult=true}));
            }
            assert(dropped == 700 && queued == 10 && started == 10 && terminal == 10);
        ''')

    def test_error_gap_late_receipt_and_unknown_stages_override_suppression(self):
        self.run_c(r'''
            const char *kinds[] = {"automation_test_read_preflight", "automation_test_read_response",
                "automation_test_read_completed", "backend_adaptive_paging_state_v33",
                "native_test_candidate_duplicate_v33", "native_test_follow_state_read_v33",
                "native_test_card_preflight_v33", "verification_result", "verification_phase",
                "automation_message_receipt_v41", "arrival_track_observed"};
            for (unsigned i=0; i<sizeof(kinds)/sizeof(kinds[0]); i++) {
                XCACompactLogInputV46 v={.kind=kinds[i],.state="native_transport_success",
                    .critical=true,.success=true,.cardVerified=true,.receiptConfirmed=true};
                assert(XCACompactLogKeepV46(v));
            }
            assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind="verification_result",.success=false}));
            assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind="verification_phase",.state="failure_observed_waiting_final_callback"}));
            assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind="automation_message_receipt_v41",.receiptConfirmed=false}));
            assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind="automation_workflow_needs_review_v44"}));
            assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind="future_new_diagnostic_kind"}));
        ''')

    def test_bridge_preserves_failure_signals_and_normal_relation_raw_values(self):
        source = (ROOT/'Sources/XCAStore.m').read_text(encoding='utf-8')
        bridge = source.split('static BOOL XCACompactCriticalV46',1)[1].split('static BOOL XCACompactBoolV46',1)[0]
        for key in ('errorPresent','errorCode','nativeErrorCode','storageFailure','pipelineCommitSucceeded',
                    'coverageUnresolved','admissionGapDetected','needsReview','lateAfterTerminal','identityConflict',
                    'followSignalConflict','followSignalError'):
            self.assertIn('@"'+key+'"', bridge)
        self.assertIn('@[detail, evidence]',bridge)
        self.assertIn('XCACompactGapReasonV46(reason.UTF8String)',bridge)
        self.assertIn('XCAFollowRelationAlreadyFollowingV46(raw.UTF8String)',bridge)
        summary = source.split('NSDictionary *XCACompactDetailV46',1)[1].split('#endif',1)[0]
        for key in ('accountID','userID','commentID','noteID','freshFollowState','stateFields','identityMatched',
                    'nativeGetChatReturnedClass','chatSource','nativeChatIdentityVerified'):
            self.assertIn('@"'+key+'"', summary)
        self.assertIn('if (critical || (!relation && !chat)) return detail;', summary)
        self.assertIn('@"relationObservationsV46"',summary)
        reader=(ROOT/'Sources/XCAFreshFollowStateV33.m').read_text(encoding='utf-8')
        self.assertIn('operation.evidence[@"relationObservationsV46"] = relations.copy',reader)

    def test_actual_gap_reasons_without_error_flags_are_not_normal_poll_noise(self):
        self.run_c(r'''
            const char *gaps[] = {"history_ended_without_boundary_gap_retained",
                "unresolved_history_gap_restart_from_latest_saved_page", "history_cursor_stalled_unresolved_gap"};
            for (unsigned i=0; i<3; i++) {
                XCACompactLogInputV46 event={.kind="backend_adaptive_paging_state_v33", .reason=gaps[i]};
                assert(!event.critical);
                assert(XCACompactLogKeepV46(event));
            }
            assert(!XCACompactLogKeepV46((XCACompactLogInputV46){.kind="backend_adaptive_paging_state_v33",
                .reason="latest_page_reaches_confirmed_boundary"}));
        ''')

    def test_new_machine_kinds_survive_both_storage_gates_and_reload(self):
        self.run_c(r'''
            const char *kind="future_new_diagnostic_kind";
            assert(XCACompactKindValidV46(kind));
            assert(XCACompactLogKeepV46((XCACompactLogInputV46){.kind=kind}));
            assert(!XCACompactKindValidV46(""));
            assert(!XCACompactKindValidV46("not a machine kind"));
            assert(!XCACompactKindValidV46("header:value"));
            assert(!XCACompactKindValidV46(NULL));
        ''')
        source=(ROOT/'Sources/XCAStore.m').read_text(encoding='utf-8')
        self.assertIn('return XCACompactKindValidV46(kind.UTF8String) ? kind : nil;',source)
        self.assertIn('return XCAEventKind(kind) != nil;',source)
        self.assertIn('!XCAEventKind(input[@"kind"])',source)
        version=(ROOT/'Sources/XCAVersion.h').read_text(encoding='utf-8')
        self.assertIn('#define XCA_FOLLOW_BACK_SUPPORT_V46 1',version)

    def test_filter_is_only_on_event_storage_and_does_not_limit_receipt_export(self):
        source = (ROOT/'Sources/XCAStore.m').read_text(encoding='utf-8')
        append = source.split('- (void)appendEvent:',1)[1].split('- (void)scheduleDiagnosticFlushV33',1)[0]
        self.assertIn('XCAKeepCompactEventV46(kind, detail, critical)',append)
        self.assertIn('#if XCA_FULL_COMMENT_AUDIT_V47',append)
        self.assertIn('XCAFullDetailV47(detail)',append)
        for forbidden in ('XCADurableInbox','XCAExecutionLedger','setMonitoringEnabled','removeAllObjects','resetForRun','stopProduction'):
            self.assertNotIn(forbidden,append)
        export = source.split('- (NSURL *)exportArchiveWithError:',1)[1].split('- (BOOL)importArchiveAtURL:',1)[0]
        self.assertIn('for (NSDictionary *entry in runtime[key])',export)
        self.assertIn('loadAllEventsWithError:&failure',export)
        self.assertIn('recoverableEntriesV44',export)
        self.assertIn('@"executionReceiptExportTruncatedV44"] = @NO',export)
        self.assertIn('@"normalDiagnosticEventsSuppressedThisProcess"',export)
        self.assertIn('@"inboxAndExecutionLedgerUnaffectedByLogFilter":@YES',export)
        self.assertIn('@"XHSAutomationV46"',source)
        self.assertIn('previousDirectory=@"XHSAutomationTestV40"',source)


if __name__ == '__main__':
    unittest.main()
