from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CommentPaginationV33Tests(unittest.TestCase):
    def test_cursor_policy_rejects_partial_and_untrusted_values(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = r'''
#include <assert.h>
#include "XCACommentPaginationV33.h"
int main(void) {
    assert(XCAPaginationIntegerV33(0, 0, 0, 1000000));
    assert(XCAPaginationIntegerV33(2, 0, 0, 1000000));
    assert(XCAPaginationIntegerV33(1000000, 0, 0, 1000000));
    assert(!XCAPaginationIntegerV33(1, 1, 0, 1000000));
    assert(!XCAPaginationIntegerV33(2.5, 0, 0, 1000000));
    assert(!XCAPaginationIntegerV33(-1, 0, 0, 1000000));
    assert(!XCAPaginationIntegerV33(1000001, 0, 0, 1000000));
    assert(!XCAPaginationIntegerV33(INFINITY, 0, 0, 1000000));
    assert(!XCAPaginationIntegerV33(NAN, 0, 0, 1000000));
    assert(XCAPaginationCursorCompleteV33(1, 1, 1, 0));
    assert(!XCAPaginationCursorCompleteV33(0, 1, 1, 0));
    assert(!XCAPaginationCursorCompleteV33(1, 0, 1, 0));
    assert(!XCAPaginationCursorCompleteV33(1, 1, 0, 0));
    assert(!XCAPaginationCursorCompleteV33(1, 1, 1, 1));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "pagination.c"
            binary = Path(directory) / "pagination"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_dedicated_projection_is_selected_before_generic_truncation(self):
        source = (ROOT / "Sources" / "XCANetworkObservationV33.m").read_text(encoding="utf-8")
        self.assertIn('[@"path"] isEqual:@"/api/sns/v5/note/comment/list"', source)
        self.assertIn('NWExactCommentListRoute(capture[@"request"])', source)
        self.assertIn('!exactMentions && !exactCommentList', source)
        self.assertIn('NWCommentListProjection(source, projectionMeta)', source)
        self.assertIn('if (contextCount > 1)', source)
        self.assertIn('bytes.length > 4096', source)
        self.assertIn('conflict ? @"" : (values.firstObject', source)
        self.assertIn('completeCommentPaginationClaimed', source)

    def test_persistent_capture_does_not_stop_after_256_completed_reads(self):
        source = (ROOT / "Sources" / "XCANetworkObservationV33.m").read_text(encoding="utf-8")
        self.assertIn('self.inFlightCaptureIDs.count >= NWTaskLimit', source)
        self.assertNotIn('self.candidateReadRoutes >= NWTaskLimit', source)
        self.assertIn('removeObject:capture[@"captureID"]', source)
        self.assertIn('self.responseRetentionEvictions++', source)
        self.assertIn('self.commentPaginationRetentionEvictions++', source)

    def test_rotated_window_rejects_prior_generation_and_leases_only_metadata(self):
        source = (ROOT / "Sources" / "XCANetworkObservationV33.m").read_text(encoding="utf-8")
        self.assertIn('@"captureGeneration":NSUUID.UUID.UUIDString', source)
        self.assertIn('![capture[@"captureGeneration"] isEqual:self.context[@"captureGeneration"]]', source)
        self.assertIn('leaseNow - started >= 120.0', source)
        self.assertIn('self.expiredCaptureLeaseCount++', source)
        self.assertIn('@"captureLeaseExpiresMetadataOnly":@YES', source)
        self.assertNotIn('cancel]', source)
        self.assertIn('payloadObserverDeliveredOnMainWithGenerationRecheck', source)
        self.assertIn('if (NSThread.isMainThread) deliver(); else dispatch_async(dispatch_get_main_queue(), deliver)', source)
        self.assertIn('[metadata[@"captureGeneration"] isEqual:self.context[@"captureGeneration"]]', source)


if __name__ == "__main__":
    unittest.main()
