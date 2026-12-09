from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class AutomationRestoreV44Tests(unittest.TestCase):
    def compile_and_run(self, source):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "restore.c"
            binary = Path(directory) / "restore"
            path.write_text(source, encoding="utf-8")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(path), "-lm", "-o", str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_restore_waits_for_scene_and_login_then_rebinds_or_restarts(self):
        self.compile_and_run(r'''
#include <assert.h>
#include "XCAAutomationRestorePolicyV44.h"
int main(void) {
    for (int enabled = 0; enabled <= 1; ++enabled)
    for (int running = 0; running <= 1; ++running)
    for (int active = 0; active <= 1; ++active)
    for (int present = 0; present <= 1; ++present)
    for (int matches = 0; matches <= 1; ++matches) {
        XCAR44RestoreAction result = XCAR44RestoreDecision(enabled, running, active, present, matches);
        if (!enabled || !active || !present) assert(result == XCAR44RestoreWait);
        else if (!matches) assert(result == XCAR44RestoreRebind);
        else if (running) assert(result == XCAR44RestoreWait);
        else assert(result == XCAR44RestoreStart);
    }
    // A transient start failure leaves the same enabled/nonrunning scope, so
    // the next foreground timer tick retries without another switch toggle.
    assert(XCAR44RestoreDecision(1, 0, 1, 1, 1) == XCAR44RestoreStart);
    assert(XCAR44RestoreDecision(1, 0, 0, 1, 1) == XCAR44RestoreWait);
    assert(XCAR44RestoreDecision(1, 0, 1, 1, 1) == XCAR44RestoreStart);
    // An account change remains a rebind, even if an old run still says active.
    assert(XCAR44RestoreDecision(1, 1, 1, 1, 0) == XCAR44RestoreRebind);
    return 0;
}
''')

    def test_production_accepts_all_pages_even_without_test_mode(self):
        source = (ROOT / "Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        fragments = []
        for declaration in ("BOOL screenUnavailable", "BOOL pageAllowed"):
            fragment = re.search(r"#if[^\n]+\n" + declaration + r".*?#endif", source, re.DOTALL)
            # Declarations are indented inside the real functions.
            if fragment is None:
                fragment = re.search(r"#if[^\n]+\n\s+" + declaration + r".*?#endif", source, re.DOTALL)
            self.assertIsNotNone(fragment)
            fragments.append(fragment.group(0))
        for test_mode in (0, 1):
            self.compile_and_run(
                "#include <assert.h>\n#define XCA_PRODUCTION_AUTOMATION 1\n"
                f"#define XCA_AUTOMATION_TEST_V40 {test_mode}\n"
                "#define YES 1\n#define NO 0\ntypedef int BOOL;\nint main(void) {\n"
                + "\n".join(fragments)
                + "\nassert(!screenUnavailable && pageAllowed); return 0;\n}\n"
            )

    def test_readiness_wait_keeps_comments_after_saved_enable_time(self):
        self.compile_and_run(r'''
#include <assert.h>
#include "XCADurableInboxPolicyV33.h"
int main(void) {
    const double enabledAt = 100.2, readyAt = 120.0;
    // There may be other accounts in the archive; an unclaimed new enable
    // epoch still starts at the switch timestamp, not the delayed bind time.
    double cutoff = XCAD44NewAccountCutoff(enabledAt, readyAt, 0);
    assert(cutoff == enabledAt);
    assert(XCAD28Classify(1, 105.0, cutoff, readyAt) == XCAD28PendingAnalysis);
    assert(XCAD28Classify(1, 119.0, cutoff, readyAt) == XCAD28PendingAnalysis);
    assert(XCAD28Classify(1, 99.0, cutoff, readyAt) == XCAD28Historical);
    // A different account appearing in an already claimed epoch does not
    // inherit the old account's earlier monitoring window.
    cutoff = XCAD44NewAccountCutoff(enabledAt, readyAt, 1);
    assert(cutoff == readyAt);
    assert(XCAD28Classify(1, 105.0, cutoff, readyAt + 1.0) == XCAD28Historical);
    assert(XCAD28Classify(1, 121.0, cutoff, readyAt + 1.0) == XCAD28PendingAnalysis);
    return 0;
}
''')
        source = (ROOT / "Sources/XCADurableInboxV33.m").read_text(encoding="utf-8")
        method = source.split("- (NSMutableDictionary *)newAccount:", 1)[1].split("- (BOOL)beginAccount:", 1)[0]
        self.assertIn('isEqual:candidate[@"enableEpoch"]', method)
        self.assertIn("XCAD44NewAccountCutoff", method)
        self.assertNotIn("firstAccount", method)

    def test_restore_and_transient_start_failure_cannot_disable_saved_switch(self):
        production = (ROOT / "Sources/XCAProductionRuntimeV36.inc").read_text(encoding="utf-8")
        timer = production.split("self.durableRestoreTimer =", 1)[1].split("- (BOOL)startProductionV36:", 1)[0]
        self.assertIn("XCAR44RestoreDecision", timer)
        self.assertIn("boolForKey:XCAAutomationEnabledKey", timer)
        self.assertIn("rebindAutomationToAccountV43:account", timer)
        self.assertIn("setMonitoringEnabled:YES", timer)
        self.assertIn("recordProductionPendingV44:error", timer)
        self.assertNotIn("setAutomationEnabled:NO", production)
        self.assertNotIn("setBool:NO forKey:XCAAutomationEnabledKey", production)
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        setter = runtime.split("- (BOOL)setAutomationEnabled:", 1)[1].split("- (NSDictionary *)nativeTestContext", 1)[0]
        start = setter.split("if (enabled) {", 1)[1]
        self.assertIn("recordProductionPendingV44:startError", start)
        self.assertNotIn("setBool:NO", start)
        self.assertNotIn("setMonitoringEnabled:NO", start)
        disable = setter.split("if (!enabled) {", 1)[1].split("// Upgrading", 1)[0]
        self.assertIn("setBool:NO forKey:XCAAutomationEnabledKey", disable)
        self.assertIn("stopProductionV36", disable)


if __name__ == "__main__":
    unittest.main()
