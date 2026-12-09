from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LightIntakeV33Tests(unittest.TestCase):
    def test_exact_route_and_mode_policy_keeps_intake_and_action_receipts(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "light_intake"
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "tests/light_intake_policy_v33.c"), "-o", str(output)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(output)], check=True)

    def test_failure_append_filters_normal_events_and_does_not_wait_for_disk(self):
        source = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        method = source.split("- (void)appendEvent:", 1)[1].split("- (void)scheduleDiagnosticFlushV33", 1)[0]
        self.assertNotIn("[self sync:", method)
        self.assertNotIn("[self persist:", method)
        self.assertIn("XCAF36FailureDetail(kind, detail)", method)
        # V46 can enqueue a suppression counter before projection. Actual event
        # storage must still occur only after a valid redacted detail exists.
        event_dispatch = method.index("dispatch_async(_queue", method.index("NSTimeInterval observedAt"))
        self.assertLess(method.index("if (!capturedDetail) return;"), event_dispatch)
        self.assertLess(event_dispatch, method.index("[self->_events addObject:"))
        self.assertIn("@(observedAt)", method)
        self.assertIn("[self flushDiagnosticEventsV33]", source.split("exportArchiveWithError:", 1)[1])

    def test_light_push_keeps_native_decode_and_existing_trigger(self):
        source = (ROOT / "Sources/XCAArrivalV8.inc").read_text(encoding="utf-8")
        self.assertIn("lightweightMessageCenterProjection", source)
        self.assertIn('decoded[@"you"]', source)
        self.assertIn('you[@"total"]', source)
        self.assertIn("XCAHeadlessReadPushTriggerV33(trigger", source)
        mode = source.split("if (gRuntime.lightweightIntakeEnabled) {", 2)[2].split("BOOL protobuf", 1)[0]
        self.assertIn('isEqual:@"PushMessage"', mode)
        self.assertIn('isEqual:@"PushOneMessage"', mode)
        self.assertNotIn("XCAScanIngressTree", mode)

    def test_scoped_heavy_diagnostics_guards_and_exact_network_early_filter(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        self.assertIn("XCA_LIGHT_INTAKE_V33", runtime)
        for method in ("XCARecordMediaContext", "XCARecordExplicitVideoFlag", "XCAObserveNoteOwner",
                       "XCAProbeEvent", "XCACollectIngressIdentity"):
            body = runtime.split("static void " + method + "(", 1)[1].split("\n}", 1)[0]
            self.assertIn("lightweightIntakeEnabled", body)
        network = (ROOT / "Sources/XCANetworkObservationV33.m").read_text(encoding="utf-8")
        capture = network.split("- (NSMutableDictionary *)captureRequest:", 2)[-1]
        self.assertLess(capture.index("XCALightIntakeRouteV33"), capture.index("NWCatalogRequestShape"))
        scan = (ROOT / "Sources/XCAIngressScan.inc").read_text(encoding="utf-8")
        self.assertIn("if (gRuntime.lightweightIntakeEnabled) return;", scan)


if __name__ == "__main__":
    unittest.main()
