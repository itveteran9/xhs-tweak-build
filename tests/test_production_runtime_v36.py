from pathlib import Path
import os
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class ProductionRuntimeV36Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CLANG.is_file() or not SDK.is_dir():
            raise unittest.SkipTest("Actual iOS SDK required")
        cls.compiler = [str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                        "-fobjc-arc", "-fblocks", "-Wno-deprecated-declarations",
                        "-Wno-nullability-completeness", "-Wno-unguarded-availability-new"]
        result = subprocess.run(cls.compiler + ["-E", str(ROOT / "Sources/XCARuntime.m")],
                                check=True, capture_output=True, text=True)
        cls.runtime = result.stdout

    def test_production_installs_only_required_receive_and_ack_hooks(self):
        source = self.runtime
        install = source.split("- (void)install {", 1)[1].split("- (void)startAnalysis", 1)[0]
        self.assertIn("installProductionV36", install)
        self.assertNotIn("ModernCommentCardStateModel", install)
        production = source.split("- (void)installProductionV36 {", 1)[1].split("- (BOOL)startProductionV36:", 1)[0]
        for broad in ("XCAInstallListCalibration", "XCAInstallRequestConstruction", "installPassiveHooks",
                      "XCANetworkObservation", "XCASystemNotification", "XCAInstallIngress"):
            self.assertNotIn(broad, production)
        arrival = source.split("static void XCAInstallArrivalV8(XCARuntime *runtime) {", 1)[1].split("\n}", 1)[0]
        self.assertEqual(arrival.count("XCAEvidenceHook("), 4)
        self.assertNotIn("RoomPushMessage", arrival)
        self.assertNotIn("setBody:", arrival)
        evidence = source.split("static void XCAInstallEvidenceHooks(XCARuntime *r) {", 1)[1].split("\n}", 1)[0]
        version = (ROOT / "Sources/XCAVersion.h").read_text(encoding="utf-8")
        if "XCA_MANUAL_DIAGNOSTICS_V43" in version:
            self.assertEqual(evidence.count("XCAEvidenceHook("), 12)
            self.assertIn("RACSubject", evidence)
        else:
            self.assertEqual(evidence.count("XCAEvidenceHook("), 2)
            self.assertNotIn("RACSubject", evidence)
        reader = source.split("static void XCAInstallHeadlessReadV33(XCARuntime *runtime) {", 1)[1].split("\n}", 1)[0]
        self.assertNotIn("XCAH25InstallHook", reader)

    def test_durable_admission_precedes_frontier_and_compaction_requires_real_receipt(self):
        production = (ROOT / "Sources/XCAProductionRuntimeV36.inc").read_text(encoding="utf-8")
        receive = production.split("- (void)receiveProductionPayloadV36:", 1)[1].split("- (void)installProductionV36", 1)[0]
        self.assertLess(receive.index("observeMentionsRows:"), receive.index("offerCommittedRows:"))
        self.assertLess(receive.index("offerCommittedRows:"), receive.index("deferCommittedOperation:"))
        self.assertIn('scope[@"readProbeOperationID"] = capture[@"operationID"]', receive)
        compaction = production.split("- (void)compactProductionInboxV36", 1)[1].split("- (void)receiveProductionPayloadV36", 1)[0]
        self.assertIn("hasCompleteExecutionReceiptForRecord:record", compaction)
        self.assertNotIn("hasDurableReceiptForRecord:record", compaction)
        self.assertIn('record[@"ledgerKey"]', compaction)
        read = (ROOT / "Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        response = read.split("static void XCAH25ObserveNext", 1)[1].split("static void XCAH25ObserveError", 1)[0]
        self.assertLess(response.index("observer(value, metadata.copy)"), response.index("XCAH31AdaptiveResponse"))

    def test_master_upgrade_and_disable_do_not_rearm_test_preferences(self):
        source = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        master = source.split("- (BOOL)setAutomationEnabled:", 1)[1].split("- (NSDictionary *)nativeTestContext", 1)[0]
        disable = master.split("if (!enabled) {", 1)[1].split("// Upgrading", 1)[0]
        self.assertLess(disable.index('setBool:NO forKey:XCAAutomationEnabledKey'), disable.index("stopProductionV36"))
        self.assertLess(disable.index("setMonitoringEnabled:NO"), disable.index("stopProductionV36"))
        self.assertNotIn("setMonitoringEnabled:YES", disable)
        native = source.split("- (BOOL)nativeExecutionTestEnabled {", 1)[1].split("\n}", 1)[0]
        self.assertIn('boolForKey:XCAAutomationEnabledKey', native)
        self.assertNotIn("XCANativeExecutionTestEnabledV32", native)

    def test_actual_runtime_and_raw_parser_compile(self):
        for filename in ("XCARuntime.m", "XCAProductionMentionsV36.m"):
            subprocess.run(self.compiler + ["-fsyntax-only", "-Wall", "-Wextra", "-Werror",
                           "-Wno-unused-function", "-Wno-unused-parameter",
                           str(ROOT / "Sources" / filename)], check=True, capture_output=True, text=True)

    def test_raw_extra_info_json_is_decoded_without_network_diagnostics(self):
        source = (ROOT / "Sources/XCAProductionMentionsV36.m").read_text(encoding="utf-8")
        extra = source.split("static NSDictionary *P36Extra", 1)[1].split("static NSString *P36ID", 1)[0]
        self.assertIn("NSJSONSerialization JSONObjectWithData:data", extra)
        self.assertIn("lengthOfBytesUsingEncoding:NSUTF8StringEncoding] > 16384", extra)
        self.assertIn('P36Extra(raw[@"extra_info"])', source)
        self.assertNotIn("XCANetworkObservation", source)


if __name__ == "__main__":
    unittest.main()
