from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Sources" / "XCAListIdentityV24.inc"


class ListIdentityV24Tests(unittest.TestCase):
    def test_compiled_live_boundary_and_reference_policy(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required for live policy verification")
        source = SOURCE.read_text(encoding="utf-8")
        core = source.split("/* XCA_LI24_PORTABLE_BEGIN */", 1)[1].split("/* XCA_LI24_PORTABLE_END */", 1)[0]
        harness = r'''
#include <assert.h>
#include <math.h>
int main(void) {
    double start = 1791131600.8, response = 1791131620.0;
    assert(XCAL24NormalizeTime(1791131610) == 1791131610);
    assert(XCAL24NormalizeTime(1791131610000.0) == 1791131610);
    assert(XCAL24NormalizeTime(NAN) == 0);
    assert(XCAL24NormalizeTime(INFINITY) == 0);
    assert(XCAL24NormalizeTime(123) == 0);
    assert(XCAL24NormalizeTime(1791131610000000.0) == 0);
    assert(XCAL24Freshness(1791131599, start, response) == XCAL24TimeHistorical);
    assert(XCAL24Freshness(1791131600, start, response) == XCAL24TimeStartSecondAmbiguous);
    assert(XCAL24Freshness(1791131601, start, response) == XCAL24TimeAfterStartCandidate);
    assert(XCAL24Freshness(1791131623, start, response) == XCAL24TimeFutureRejected);
    assert(XCAL24Freshness(0, start, response) == XCAL24TimeUnknown);
    assert(XCAL24Freshness(1791131601, start, start - 1) == XCAL24TimeUnknown);
    assert(XCAL24OwnRootCandidate(1, 1, 0, 166, 0, 0));
    assert(!XCAL24OwnRootCandidate(1, 1, 1, 166, 0, 0));
    assert(!XCAL24OwnRootCandidate(1, 1, -1, 166, 0, 0));
    assert(!XCAL24OwnRootCandidate(1, 1, 0, 168, 0, 0));
    assert(!XCAL24OwnRootCandidate(1, 0, 0, 166, 0, 0));
    assert(!XCAL24OwnRootCandidate(0, 1, 0, 166, 0, 0));
    assert(!XCAL24OwnRootCandidate(1, 1, 0, 166, 1, 0));
    assert(!XCAL24OwnRootCandidate(1, 1, 0, 166, 0, 1));
    assert(XCAL24NewSinceBaseline(1, 0, 0, 0));
    assert(!XCAL24NewSinceBaseline(1, 1, 0, 0));
    assert(!XCAL24NewSinceBaseline(1, 0, 1, 0));
    assert(!XCAL24NewSinceBaseline(1, 0, 0, 1));
    assert(!XCAL24NewSinceBaseline(0, 0, 0, 0));
    assert(XCAL24IndependentEvidenceAllowed(1, 1, 0, 127, 128));
    assert(!XCAL24IndependentEvidenceAllowed(1, 1, 0, 128, 128));
    assert(XCAL24IndependentEvidenceAllowed(1, 1, 1, 128, 128));
    assert(!XCAL24IndependentEvidenceAllowed(0, 1, 1, 128, 128));
    assert(!XCAL24IndependentEvidenceAllowed(1, 0, 1, 128, 128));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            test_source = Path(directory) / "identity_policy.c"
            executable = Path(directory) / "identity_policy"
            test_source.write_text("#include <math.h>\n" + core + harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", str(test_source), "-lm", "-o", str(executable)], check=True, capture_output=True)
            subprocess.run([str(executable)], check=True, capture_output=True)

    def test_parser_is_passive_and_does_not_claim_freshness_or_delivery(self):
        source = SOURCE.read_text(encoding="utf-8")
        for invocation in ("subscribeNext:", "performSelector:", "objc_msgSend", "dataTaskWith", "pushViewController:", "popViewController", "sendTextMessage", "fetchMessageCommentWithParams:"):
            self.assertNotIn(invocation, source)
        for evidence in ('@"requestIdentityJoinedWithResponse":@NO', '@"automaticExecutionReady":@NO',
                         '@"freshNewCommentProven":@NO', '@"paginationCompleteProven"] = @NO',
                         '@"timestampSemanticRoleVerified"] = @NO', '@"deliveryOrExecutionDedupProven"] = @NO'):
            self.assertIn(evidence, source)

    def test_missing_reference_is_not_proven_by_generic_budgeted_payload(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('int relation = referencePresent ? 1 : (projected ? 0 : -1)', source)
        self.assertIn('v24ProjectionFieldPresence', source)
        self.assertIn('reference_info"] != NSNull.null', source)
        self.assertIn('relation = -1', source)

    def test_no_page_claim_requires_verified_route_run_account_and_page(self):
        source = SOURCE.read_text(encoding="utf-8")
        for gate in ('@"finalResponseReadRouteVerified"', '@"/api/sns/v3/message/you/mentions"',
                     '!isfinite(capturedAt)', 'responseAt < capturedAt', '@"pageContaminated"',
                     '!\u005bcapture[@"pageContextVerified"] boolValue]', 'runtime.backendEvidenceContaminated',
                     '@"statusCode"] integerValue] == 200', '@"errorPresent"] boolValue]'):
            self.assertIn(gate, source)

    def test_native_callback_is_distinct_from_verified_http_response(self):
        source = SOURCE.read_text(encoding="utf-8")
        for gate in ('@"nativeRequestRouteVerified"', '@"nativeReadCallbackVerified"',
                     '@"pluginReadProbe"', '@"probeOriginVerified"', '@"readProbeOperationID"',
                     '@"requestedRoute"', 'observedHTTP200 ? @"http200ListResponseCount" : @"nativeCallbackListResponseCount"',
                     '@"actualHTTP200Observed"', '@"nativeCallbackDoesNotEstablishHTTPStatus"] = @YES'):
            self.assertIn(gate, source)

    def test_independent_duplicate_evidence_is_retained_before_dedup_without_freshness_promotion(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertLess(source.index("XCAL24KeepIndependentEvidence(row, capture);"), source.index("if (duplicate) { duplicates++"))
        self.assertIn('static const NSUInteger XCAL24IndependentEvidenceLimit = 128', source)
        self.assertIn('out[@"independentEvidenceDoesNotAlterBaselineOrFreshness"] = @YES', source)
        self.assertIn('evidence[@"executionReadinessChangedByIndependentEvidence"] = @NO', source)
        self.assertIn('gLI24Stats[@"pageIndependentCompleteRowCount"] = @(gLI24IndependentCommentKeys.count)', source)


if __name__ == "__main__":
    unittest.main()
