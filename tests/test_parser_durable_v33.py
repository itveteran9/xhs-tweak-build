from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Sources" / "XCAListIdentityV33.inc"


class DurableParserV33Tests(unittest.TestCase):
    def test_live_window_and_verified_read_policy(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        source = SOURCE.read_text(encoding="utf-8")
        core = source.split("/* XCA_LI24_PORTABLE_BEGIN */", 1)[1].split("/* XCA_LI24_PORTABLE_END */", 1)[0]
        harness = r'''
#include <assert.h>
int main(void) {
    /* The server returns twenty despite requesting fifty. */
    assert(XCAL28FullReturnedWindow(20, 50));
    assert(XCAL28FullReturnedWindow(20, 20));
    assert(XCAL28FullReturnedWindow(50, 50));
    assert(XCAL28FullReturnedWindow(1, 1));
    assert(!XCAL28FullReturnedWindow(19, 50));
    assert(!XCAL28FullReturnedWindow(0, 20));
    /* Route-bound plugin evidence does not depend on the current page. */
    assert(XCAL28IndependentRead(1, 1, 0, 1, 1, 1, 1, 1));
    assert(XCAL28IndependentRead(1, 0, 1, 1, 1, 1, 1, 1));
    assert(!XCAL28IndependentRead(1, 1, 0, 0, 1, 1, 1, 1));
    assert(!XCAL28IndependentRead(1, 0, 0, 0, 1, 1, 1, 1));
    /* Host page traffic cannot use the plugin exception. */
    assert(!XCAL28IndependentRead(0, 0, 1, 1, 0, 1, 1, 0));
    assert(!XCAL28IndependentRead(0, 0, 1, 1, 1, 0, 0, 0));
    assert(!XCAL28IndependentRead(0, 0, 1, 0, 0, 0, 0, 0));
    assert(XCAL28IndependentRead(0, 0, 1, 1, 0, 0, 0, 0));
    assert(!XCAL28IndependentRead(0, 0, 1, 1, 0, 0, 1, 0));
    /* Keep all compiled policy functions used under -Werror. */
    assert(XCAL24NormalizeTime(1791181383) == 1791181383);
    assert(XCAL24Freshness(1791181383, 1791181342, 1791181384) == XCAL24TimeAfterStartCandidate);
    assert(XCAL24OwnRootCandidate(1, 1, 0, 166, 0, 0));
    assert(XCAL24NewSinceBaseline(1, 0, 0, 0));
    assert(XCAL24IndependentEvidenceAllowed(1, 1, 0, 0, 128));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            test_source = Path(directory) / "durable_parser_policy.c"
            executable = Path(directory) / "durable_parser_policy"
            test_source.write_text("#include <math.h>\n" + core + harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", str(test_source), "-lm", "-o", str(executable)], check=True, capture_output=True)
            subprocess.run([str(executable)], check=True, capture_output=True)

    def test_durable_sink_precedes_diagnostic_retention(self):
        source = SOURCE.read_text(encoding="utf-8")
        observation = source.split("static void XCAListIdentityObservePayloadV33", 1)[1]
        sink = observation.index("observeMentionsRows:normalizedRows.copy")
        self.assertLess(observation.index("if (accepted == XCAM27ResponseRejected)"), sink)
        self.assertLess(observation.index("for (id item in messages)"), sink)
        self.assertLess(sink, observation.index('XCAL24Count(@"responseCapacityDrops", 1)'))
        self.assertLess(sink, observation.index("MIN(normalizedRows.count, XCAL27RowsPerPageLimit)"))
        self.assertLess(sink, observation.index("gLI24Rows.count >= XCAL24RowLimit"))

    def test_rotated_diagnostics_do_not_reset_durable_baseline(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn("baseline:explicitBaseline error:&durableError", source)
        self.assertNotIn("baseline:baselineResponse", source)
        self.assertIn('previousResponse ? [previousResponse[@"baselineResponse"] boolValue]', source)
        self.assertIn('durableCapture[@"projectionOrBodyTruncated"] = @(truncated)', source)
        self.assertIn('durableCapture[@"fullReturnedWindow"] = @(windowFilled)', source)
        self.assertIn('out[@"diagnosticWindowIsNotInboxLifetime"] = @YES', source)


if __name__ == "__main__":
    unittest.main()
