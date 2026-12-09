from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ReceiptContextWiringV44Tests(unittest.TestCase):
    def test_production_receipts_and_actions_share_the_same_run_scope(self):
        source = (ROOT / "Sources/XCAProductionRuntimeV36.inc").read_text(encoding="utf-8")
        receipt = source.split("XCAV33ExecutionContextValidator receiptScopeV44 =", 1)[1].split("};", 1)[0]
        for guard in ("runtime.automationEnabled", "runtime.analyzing", "isEqual:XCAAccountID()",
                      "isEqual:runtime.runAccountID", "isEqual:runtime.runID",
                      'isEqual:monitor[@"enableEpoch"]', '![monitor[@"storageFailure"] boolValue]'):
            self.assertIn(guard, receipt)
        self.assertNotIn("UIApplication", receipt)
        self.assertIn("receiptContextValidatorV44 = receiptScopeV44", source)
        action = source.split("XCANativeTestQueueV33.shared.contextValidator =", 1)[1].split("};", 1)[0]
        self.assertIn("UIApplicationStateActive && receiptScopeV44(context)", action)

    def test_diagnostic_build_wires_receipts_without_adding_a_foreground_filter(self):
        source = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        validator = source.split("XCANativeTestQueueV33.shared.contextValidator =", 1)[1].split("};", 1)[0]
        self.assertNotIn("UIApplication", validator)
        self.assertIn("runtime.nativeExecutionTestEnabled", validator)
        self.assertIn("runtime.analyzing", validator)
        self.assertIn("isEqual:runtime.runID", validator)
        self.assertIn('isEqual:monitor[@"enableEpoch"]', validator)
        self.assertIn("receiptContextValidatorV44 = XCANativeTestQueueV33.shared.contextValidator", source)


if __name__ == "__main__":
    unittest.main()
