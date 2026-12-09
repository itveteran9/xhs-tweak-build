"""Full production audit connects all observations without changing admission."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get('THEOS', '/home/root200301/theos'))
CLANG = THEOS / 'toolchain/linux/iphone/bin/clang'
SDK = THEOS / 'sdks/iPhoneOS16.5.sdk'


class FullLogIntegrationV47Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = (ROOT / 'Sources/XCAStore.m').read_text(encoding='utf-8')
        cls.production = (ROOT / 'Sources/XCAProductionRuntimeV36.inc').read_text(encoding='utf-8')
        cls.reader = (ROOT / 'Sources/XCAHeadlessReadV33.inc').read_text(encoding='utf-8')
        cls.audit = (ROOT / 'Sources/XCAFullAuditV47.m').read_text(encoding='utf-8')
        cls._preprocessed = {}

    def preprocess(self, filename):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        if filename not in self._preprocessed:
            self._preprocessed[filename] = subprocess.run([
                str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                '-fobjc-arc', '-fblocks', '-E', '-P', str(ROOT / 'Sources' / filename)],
                check=True, capture_output=True, text=True).stdout
        return self._preprocessed[filename]

    @staticmethod
    def method(source, start, end):
        return source.split(start, 1)[1].split(end, 1)[0]

    def test_real_production_appends_full_detail_without_compact_filter_or_reader_count_caps(self):
        store = self.preprocess('XCAStore.m')
        append = self.method(store, '- (void)appendEvent:(NSString *)kind detail:(NSDictionary *)detail {', '- (void)scheduleDiagnosticFlushV33')
        self.assertIn('XCAFullDetailV47(detail)', append)
        for compact in ('XCAKeepCompactEventV46(', 'XCACompactDetailV46(', '_compactSuppressedEventsV46++', 'XCAF36FailureDetail('):
            self.assertNotIn(compact, append)
        self.assertIn('if(!XCAT40Kind(kind))return;', append)
        runtime = self.preprocess('XCARuntime.m')
        read_event = self.method(runtime, 'static void XCAH40ReadEvent(NSDictionary *operation, NSString *stage, NSDictionary *extra) {', 'static void XCAH25Record(')
        for bound in ('gH40ReadFailureEvents >= 128', 'gH40ReadEvents >= 160', 'eventLogBoundReached'):
            self.assertNotIn(bound, read_event)
        self.assertIn('automation_test_read_', read_event)
        self.assertIn('gH40ReadDiagnostics[count]', read_event)

    def test_full_projection_does_not_apply_legacy_array_or_shared_node_budget(self):
        projection = self.method(self.store, 'static id XCAFullProjectV47(', 'static NSDictionary *XCAFullDetailV47')
        self.assertIn('for (id item in value)', projection)
        self.assertIn('for (id key in value)', projection)
        for truncated in ('out.count>=128', 'out.count >= 128', '*budget', 'out.count>=100', 'out.count >= 100'):
            self.assertNotIn(truncated, projection)
        self.assertIn('depth > 24', projection)
        self.assertIn('projectionDepthExceededV47', projection)
        self.assertIn('XCASensitiveKey(key)', projection)
        for sensitive in ('rawcardrow', 'messagetext', 'headers', 'responsebody'):
            self.assertIn('@"' + sensitive + '"', projection)
        detail = self.method(self.store, 'static NSDictionary *XCAFullDetailV47(', '#endif')
        self.assertIn('auditProjectionLimitedV47', detail)

    def test_durable_append_precedes_preview_and_export_loads_old_ack_and_all_epochs(self):
        append = self.method(self.store, '- (void)appendEvent:', '- (void)scheduleDiagnosticFlushV33')
        self.assertLess(append.index('XCAFullAuditV47.shared appendEvent:event'), append.index('[self->_events addObject:event]'))
        self.assertIn('self->_auditWriteFailuresV47++', append)
        export = self.method(self.preprocess('XCAStore.m'), '- (NSURL *)exportArchiveWithError:', '- (BOOL)importArchiveAtURL:')
        self.assertIn('loadAllEventsWithError:&failure', export)
        self.assertIn('if (!auditEvents) return;', export)
        self.assertIn('if (!event[@"auditEventID"])', export)
        self.assertIn('[allEvents addObjectsFromArray:auditEvents]', export)
        self.assertIn('[XCAExecutionLedgerV36.shared recoverableEntriesV44]', export)
        self.assertIn('commentTimelinesForEvents:allEvents receipts:allReceipts', export)
        self.assertIn('@"allExecutionReceiptsV47":allReceipts', export)
        self.assertIn('@"legacyV46SuppressedEventsRecoverable":@', export)
        self.assertNotIn('receiptsForAccount:', export)
        self.assertNotIn('ackReceiptHistory', export)
        self.assertNotIn('XCAT40Project', export)
        self.assertNotIn('automation_v46_compact', export)
        journal_append = self.method(self.audit, '- (NSDictionary *)appendEvent:', '- (NSArray<NSDictionary *> *)loadAllEventsWithError:')
        self.assertIn('writeData:line', journal_append)
        self.assertIn('synchronizeFile', journal_append)
        for pruning in ('600.0', 'removeObjectAtIndex:', 'removeAllObjects', 'terminalAt', 'ackHistoryPerUUID'):
            self.assertNotIn(pruning, journal_append)

    def test_each_returned_row_has_classification_page_result_and_admission_reason(self):
        receive = self.method(self.production, '- (void)receiveProductionPayloadV36:', '- (void)installProductionV36')
        blocks = re.findall(r'#if XCA_FULL_COMMENT_AUDIT_V47\n(.*?)\n#endif', receive, re.DOTALL)
        self.assertEqual(len(blocks), 3)
        kinds = ('automation_comment_read_v47', 'automation_comment_page_save_v47', 'automation_comment_admission_v47')
        for block, kind in zip(blocks, kinds):
            self.assertIn('XCACommentReadAuditV47(', block)
            self.assertIn('@"' + kind + '"', block)
            self.assertIn('rows', block)
            self.assertIn('@try {', block)
            self.assertIn('@catch (__unused NSException *auditException)', block)
            for action in ('observeMentionsRows:', 'offerCommittedRows:', 'setTemplates:', 'persistPagingState:',
                           'setMonitoringEnabled:', 'deferCommittedOperation:'):
                self.assertNotIn(action, block)
            self.assertNotRegex(block, r'\bpageSaved\s*=')
        helper = self.production.split('static NSDictionary *XCACommentReadAuditV47(', 1)[1].split('- (void)recordProductionPendingV44:', 1)[0]
        self.assertIn('[row mutableCopy]', helper)
        for identity in ('runID', 'operationID', 'enableEpoch', 'cutoffAt', 'responseAt', 'historyRead', 'reason'):
            self.assertIn('@"' + identity + '"', helper)
        for outcome in ('comment_identity_incomplete', 'comment_time_missing_or_unverified',
                        'comment_at_or_before_saved_enable_cutoff', 'fresh_own_note_root_comment'):
            self.assertIn(outcome, helper)
        self.assertIn('detail[@"actionsInvokedByAudit"] = @NO', helper)
        self.assertIn('@"pageSaved"] = @(pageSaved)', blocks[1])
        self.assertIn('@"errorCode"] = @(error.code)', blocks[1])
        self.assertIn('@"durableExecutionReceiptPresent"] = @(hasReceipt)', blocks[2])
        self.assertIn('execution_admission_not_saved_will_reread', blocks[2])
        self.assertIn('no_current_pending_record_existing_scope_or_completed_record_requires_ledger_check', blocks[2])
        self.assertEqual(receive.count('observeMentionsRows:rows capture:scope'), 1)
        self.assertEqual(receive.count('offerCommittedRows:records rawMessages:messages'), 1)
        self.assertLess(receive.index('observeMentionsRows:rows'), receive.index('if (!pageSaved)'))
        self.assertLess(receive.index('if (!pageSaved)'), receive.index('offerCommittedRows:records'))
        self.assertLess(receive.index('offerCommittedRows:records'), receive.index('@"automation_comment_admission_v47"'))
        self.assertIn('if (![XCANativeTestQueueV33.shared hasDurableReceiptForRecord:record])', receive)
        self.assertIn('deferCommittedOperation:operation', receive)

    def test_timeline_groups_identity_and_preserves_all_stage_and_receipt_scopes(self):
        timeline = self.audit.split('+ (NSArray<NSDictionary *> *)commentTimelinesForEvents:', 1)[1]
        self.assertIn('F47IdentityValue(detail, @"accountID")', timeline)
        self.assertIn('F47IdentityValue(detail, @"commentID")', timeline)
        self.assertIn('[timeline[@"events"] addObject:indexed.copy]', timeline)
        self.assertIn('[timeline[@"receipts"] addObject:receipt]', timeline)
        self.assertIn('@"auditEventIndex"', timeline)
        self.assertIn('@"olderEpochEventsIncluded"] = @YES', timeline)
        self.assertIn('@"currentScopeInferred"] = @NO', timeline)
        for field in ('lastJournalPhase', 'needsReview', 'pendingContinuation', 'cardUUID', 'textUUID',
                      'cardServerMessageID', 'textServerMessageID', 'verification'):
            self.assertIn('@"' + field + '"', timeline)
        for silent_cap in ('128', '160', '600', 'removeObjectAtIndex:', 'if (result.count'):
            self.assertNotIn(silent_cap, timeline)

    def test_restored_security_and_pending_history_survive_full_diagnostics(self):
        guard = (ROOT / 'Sources/XCAReaderGuardV47.m').read_text(encoding='utf-8')
        self.assertIn('_accounts[account] = [value mutableCopy]', guard)
        for retained in ('nextSecurityRetryAt', 'securityFailureCount', 'lastErrorDomain', 'lastErrorScope'):
            self.assertIn('@"' + retained + '"', guard)
        reset = self.method(self.reader, 'static void XCAResetHeadlessReadV33(void) {', 'static void XCAStopHeadlessReadV33')
        self.assertIn('pagingStateForAccount:gRuntime.runAccountID', reset)
        self.assertIn('gH30HistoryNextStart = gH30HistoryPending ? gH31PagingState[@"nextStart"] : nil', reset)
        self.assertIn('gH31HistoryRetryAt = previousHistoryRetryAt', reset)
        self.assertNotIn('recordCommittedPageForAccount:', reset)
        self.assertNotIn('setMonitoringEnabled:', reset)
        version = (ROOT / 'Sources/XCAVersion.h').read_text(encoding='utf-8')
        self.assertIn('#define XCA_FULL_COMMENT_AUDIT_V47 1', version)
        self.assertIn('#define XCAAutomationSendIntervalV41 0.0', version)
        self.assertIn('#define XCAWorkflowIntervalV44 1.0', version)

    def test_actual_ios_store_runtime_and_full_audit_compilation(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        for filename in ('XCAStore.m', 'XCARuntime.m', 'XCAFullAuditV47.m'):
            subprocess.run([str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                            '-fobjc-arc', '-fblocks', '-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                            '-Wno-unused-function', '-Wno-unused-parameter', '-Wno-deprecated-declarations',
                            '-Wno-nullability-completeness', '-Wno-unguarded-availability-new',
                            str(ROOT / 'Sources' / filename)], check=True, capture_output=True, text=True)

    def test_failed_journal_clear_restores_preview_on_disk_before_reporting_failure(self):
        store = self.preprocess('XCAStore.m')
        clear = self.method(store, '- (void)clearEvents {', '@end')
        self.assertIn('NSArray *old = [self->_events copy]', clear)
        self.assertLess(clear.index('[self persist:&error]'), clear.index('[XCAFullAuditV47.shared clearWithError:&error]'))
        failed = clear.split('if (![XCAFullAuditV47.shared clearWithError:&error]) {', 1)[1].split('[self notifyError:', 1)[0]
        self.assertLess(failed.index('self->_events = [old mutableCopy]'), failed.index('[self persist:&rollbackError]'))
        self.assertLess(failed.index('[self persist:&rollbackError]'), failed.index('[self reportPersistenceFailure:error]'))
        self.assertIn('if (![self persist:&rollbackError]) [self reportPersistenceFailure:rollbackError]', failed)
        self.assertIn('[self reportPersistenceFailure:error]; return;', failed)
        self.assertNotIn('notifyError:', failed)
        self.assertNotIn('removeAllObjects', failed)

    def test_failed_append_and_projection_or_capture_errors_cannot_claim_complete_audit(self):
        store = self.preprocess('XCAStore.m')
        append = self.method(store, '- (void)appendEvent:(NSString *)kind detail:(NSDictionary *)detail {', '- (void)scheduleDiagnosticFlushV33')
        failed = append.split('if (saved) event = saved;', 1)[1].split('[self->_events addObject:event]', 1)[0]
        self.assertIn('unsaved[@"auditAppendFailedV47"] = @__objc_yes', failed)
        self.assertIn('event = unsaved.copy', failed)
        self.assertIn('self->_auditWriteFailuresV47++', failed)
        self.assertNotIn('unsaved[@"auditEventID"]', failed)
        export = self.method(store, '- (NSURL *)exportArchiveWithError:', '- (BOOL)importArchiveAtURL:')
        self.assertIn('legacy_and_unsaved_preview_prefix_then_durable_journal_append_order', export)
        self.assertNotIn('sortUsingComparator:', export)
        self.assertLess(export.index('if (!event[@"auditEventID"])'), export.index('[allEvents addObjectsFromArray:auditEvents]'))
        condition = re.search(r'@"observedEventsCompleteThisProcess":@\((.*?)\),\s*@"auditWriteFailuresThisProcess"', export, re.DOTALL)
        self.assertIsNotNone(condition)
        expression = condition.group(1).replace('self->_auditWriteFailuresV47', 'writeFailures').replace('self->_auditProjectionLimitedV47', 'limited')
        expression = expression.replace('[runtimeDiagnostics[@"summary"][@"commentAuditCaptureFailuresV47"] unsignedIntegerValue]', 'captureFailures')
        for flag in ('writeFailures', 'limited', 'captureFailures'):
            self.assertIn(flag, expression)
        runtime = self.preprocess('XCARuntime.m')
        snapshot = self.method(runtime, '- (NSDictionary *)snapshotDiagnosticsForExport {', '@end')
        self.assertIn('snapshot[@"commentAuditCaptureFailuresV47"]', snapshot)
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        harness = '''#include <assert.h>
int main(void) {
    for(int writeFailures=0;writeFailures<3;writeFailures++)
    for(int limited=0;limited<3;limited++)
    for(int captureFailures=0;captureFailures<3;captureFailures++) {
        int complete=(''' + expression + ''');
        assert(complete == (!writeFailures && !limited && !captureFailures));
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source, binary = Path(directory) / 'complete.c', Path(directory) / 'complete'
            source.write_text(harness, encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
