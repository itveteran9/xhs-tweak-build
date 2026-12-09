from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DispatchIntegrationV35Tests(unittest.TestCase):
    def test_numeric_controls_cannot_restore_a_previous_limit(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        header = (ROOT / "Sources/XCARuntime.h").read_text(encoding="utf-8")
        ui = (ROOT / "Sources/XCAUI.m").read_text(encoding="utf-8")
        for source in (runtime, header, ui):
            for old in ("nativeTestConcurrencyLimit", "setNativeTestConcurrencyLimit", "XCANativeTestConcurrencyV32", "editBatchSize"):
                self.assertNotIn(old, source)
        self.assertIn('startWithContext:self.nativeTestContext]', runtime)
        self.assertIn('numberOfRowsInSection:(NSInteger)section { return 6; }', ui)
        self.assertIn('cell.textLabel.text = @"恢复评论读取"', ui)
        self.assertIn('if (indexPath.row == 1) [self.navigationController pushViewController:[[XCATemplatesControllerV33', ui)
        self.assertIn('setAutomationEnabled:toggle.on', ui)

    def test_export_distinguishes_saved_receipts_from_actual_execution(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        coverage = runtime.split('- (NSDictionary *)executionAdmissionCoverage', 1)[1].split('- (BOOL)nativeExecutionTestEnabled', 1)[0]
        for guard in ('@"pending_analysis"', 'record[@"enableEpoch"]', 'record[@"accountID"]', 'context[@"cutoffAt"]'):
            self.assertIn(guard, coverage)
        self.assertIn('hasDurableReceiptForRecord:record', coverage)
        self.assertIn('@"withoutExecutionReceiptCount":@(missing)', coverage)
        self.assertIn('@"outsideTestPairCount":@(eligible - supported)', coverage)
        self.assertIn('@"receiptMeansExecutionOutcome":@NO', coverage)
        self.assertIn('@"allActionsCompletedProven":@NO', coverage)
        store = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        export = store.split('- (NSURL *)exportArchiveWithError:', 1)[1].split('- (BOOL)importArchiveAtURL:', 1)[0]
        self.assertNotIn('executionAdmissionCoverage', export)
        self.assertIn('@"failureLogOnly":@YES', export)

    def test_durable_result_export_is_independent_of_detailed_job_limit(self):
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        publish = queue.split('- (void)publish {', 1)[1].split('- (NSDictionary *)snapshot', 1)[0]
        snapshot = queue.split('- (NSDictionary *)snapshot {', 1)[1].split('- (BOOL)hasDurableReceiptForRecord:', 1)[0]
        receipt_loop = snapshot.split('for (NSDictionary *entry in entries)', 1)[1]
        self.assertNotIn('XCATestQueueExportJobs', receipt_loop)
        self.assertIn('removeObjectForKey:@"rawCardRow"', receipt_loop)
        self.assertIn('removeObjectForKey:@"messageText"', receipt_loop)
        self.assertIn('receiptsForAccount:', snapshot)
        self.assertIn('_context[@"enableEpoch"]', snapshot)
        self.assertIn('_context[@"cutoffAt"]', snapshot)
        self.assertIn('value[@"durableExecutionReceipts"] = receipts.copy', snapshot)
        self.assertNotIn('receiptsForAccount:', publish)
        self.assertIn('@"receiptExportTruncated":@NO', publish)

    def test_comment_reader_continues_during_native_actions(self):
        headless = (ROOT / "Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        tick = headless.split('static void XCAH27Tick(void) {', 1)[1].split('static void XCAHeadlessReadResumeV33', 1)[0]
        self.assertIn('gH25LiveOperations.count > 0', tick)
        self.assertNotIn('XCANativeTestQueue', tick)
        self.assertNotIn('verification.busy', tick)
        self.assertNotIn('activeJobs', tick)

    def test_retry_diagnostics_are_accepted_by_the_store(self):
        store = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        self.assertIn('@"native_test_follow_state_retry_scheduled_v35"', store)
        self.assertIn('@"native_test_cached_follow_diagnostic_v35"', store)


if __name__ == "__main__":
    unittest.main()
