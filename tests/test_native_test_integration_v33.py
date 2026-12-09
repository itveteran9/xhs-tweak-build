from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTestIntegrationV33Tests(unittest.TestCase):
    def test_raw_rows_enter_execution_after_comment_commit(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        observer = runtime.split("XCAHeadlessReadSetPayloadObserverV33", 1)[1].split("__weak XCARuntime", 1)[0]
        self.assertLess(observer.index("XCAListIdentityObservePayloadV33"), observer.index("committedRecordsForMessageIDs"))
        self.assertLess(observer.index("offerCommittedRows:records rawMessages:messages"), observer.index("hasDurableReceiptForRecord"))
        self.assertIn("deferCommittedOperation", observer)
        headless = (ROOT / "Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        response = headless.split("static void XCAH25ObserveNext", 1)[1].split("static void XCAH25ObserveError", 1)[0]
        self.assertLess(response.index("observer(value, metadata.copy)"), response.index("XCAH31AdaptiveResponse"))

    def test_failed_execution_admission_cannot_commit_paging(self):
        durable = (ROOT / "Sources/XCADurableInboxV33.m").read_text(encoding="utf-8")
        method = durable.split("- (BOOL)deferCommittedOperation:", 1)[1].split("- (BOOL)persistPagingState:", 1)[0]
        self.assertIn('[entry[@"completeReadReceipts"] removeObjectForKey:operation]', method)
        self.assertIn('if (!saved)', method)
        self.assertIn('self->_state[@"accounts"][account][@"completeReadReceipts"]', method)

    def test_admission_and_stop_are_persisted_before_mutation(self):
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        offer = queue.split("- (void)offerCommittedCandidate:", 1)[1].split("- (void)drain", 1)[0]
        self.assertLess(offer.index('persistJob:job phase:@"queued"'), offer.index('[self drain]'))
        self.assertIn('if (NSThread.isMainThread) work();', offer)
        stop = queue.split("- (void)stop", 1)[1].split("- (void)setTemplates:", 1)[0]
        self.assertIn('persistJob:job phase:@"suspended"', stop)
        self.assertLess(stop.index('job.latest = checkpoint'), stop.index('[job.verification resetForRun:nil]'))

    def test_ack_path_is_independent_of_suppressed_generic_snapshots(self):
        evidence = (ROOT / "Sources/XCAEvidence.inc").read_text(encoding="utf-8")
        callback = evidence.split("static void XCAObserveNativeResult", 1)[1].split("static void XCANativeAck", 1)[0]
        self.assertLess(callback.index("observeAckMessage:message"), callback.index('XCASnapshot(message, @"message")'))
        self.assertIn('if (gRuntime.lightweightIntakeEnabled) return;', callback)


if __name__ == "__main__":
    unittest.main()
