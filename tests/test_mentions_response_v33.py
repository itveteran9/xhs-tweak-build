from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HEADER = ROOT / "Sources" / "XCAMentionsResponseV33.h"


class MentionsResponseV33Tests(unittest.TestCase):
    def test_live_acceptance_policy_distinguishes_native_decoding_from_server_success(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = r'''
#include <assert.h>
#include "XCAMentionsResponseV33.h"
int main(void) {
    /* Full HTTP200 envelope with server success. */
    assert(XCAM27AcceptResponse(1,0,1,0,1,0,1,1,0) == XCAM27ExplicitServerSuccess);
    /* Verified native already-unwrapped response has no server/HTTP claim. */
    assert(XCAM27AcceptResponse(1,0,0,0,0,1,0,0,0) == XCAM27NativeDecodedMessages);
    assert(XCAM27AcceptResponse(1,0,1,0,1,1,0,0,0) == XCAM27ExplicitServerSuccess);
    /* No route/scope, HTTP-only unwrapped result, explicit failure, shape
       conflict and malformed/missing headers all remain rejected. */
    assert(XCAM27AcceptResponse(1,0,0,0,0,0,0,0,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(1,0,0,0,0,0,1,1,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(1,0,1,1,1,1,1,1,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(1,1,0,0,0,1,0,0,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(0,0,0,0,0,1,0,0,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(1,0,1,0,0,1,0,0,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(1,0,1,0,1,1,1,0,0) == XCAM27ResponseRejected);
    assert(XCAM27AcceptResponse(1,0,0,0,0,1,0,0,1) == XCAM27ResponseRejected);
    assert(XCAM27NoOverlapCoverageUnknown(1,0,50,50,0));
    assert(!XCAM27NoOverlapCoverageUnknown(0,0,50,50,0)); /* same op's native/HTTP */
    assert(!XCAM27NoOverlapCoverageUnknown(1,1,50,50,0)); /* baseline */
    assert(!XCAM27NoOverlapCoverageUnknown(1,0,50,50,1));
    assert(!XCAM27NoOverlapCoverageUnknown(1,0,0,50,0));
    assert(XCAM27WindowFilled(50,50));
    assert(XCAM27WindowFilled(20,20));
    assert(!XCAM27WindowFilled(20,50));
    assert(!XCAM27WindowFilled(50,0));
    assert(!XCAM27WindowFilled(50,51));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "mentions.c"
            binary = Path(directory) / "mentions"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(HEADER.parent),
                            str(source), "-o", str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_projection_keeps_safe_paging_metadata_and_response_shape(self):
        source = (ROOT / "Sources" / "XCANetworkObservationV33.m").read_text(encoding="utf-8")
        self.assertIn("XCAMentionsMessagesV33(decoded)", source)
        self.assertIn('safeRoot[@"mentionsResponseNormalization"] = normalization', source)
        self.assertIn('for (NSString *scope in @[@"root", @"data"])', source)
        self.assertIn("NWCursorID(raw)", source)
        self.assertIn("NWExtraDictionaryV33", source)
        self.assertIn("static const NSUInteger NWMentionsRowLimit = 128", source)

    def test_parser_merges_operation_evidence_without_reclassifying_baseline(self):
        source = (ROOT / "Sources" / "XCAListIdentityV33.inc").read_text(encoding="utf-8")
        self.assertIn('previousResponse[@"baselineResponse"]', source)
        self.assertIn('gLI27ResponseSummaries[responseKey]', source)
        self.assertIn('merged[@"mergedEvidenceDoesNotAlterFreshness"] = @YES', source)
        self.assertIn('evidence[@"baselineRow"] = previous[@"baselineRow"] ?: row[@"baselineRow"]', source)
        self.assertIn('evidence[@"newOwnRootAfterBaselineCandidate"] = previous[@"newOwnRootAfterBaselineCandidate"]', source)
        self.assertIn('out[@"continuousOrCompleteCoverageProven"] = @NO', source)
        self.assertIn('out[@"nativeDecodedMessagesDoNotInventServerSuccess"] = @YES', source)


if __name__ == "__main__":
    unittest.main()
