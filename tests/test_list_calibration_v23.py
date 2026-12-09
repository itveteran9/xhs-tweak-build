import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ListCalibrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}
        cls.source = (ROOT / "Sources" / "XCAListCalibrationV23.inc").read_text(encoding="utf-8")

    def test_every_new_hook_matches_exact_metadata_abi(self):
        hooks = re.findall(
            r'XCA_L23_INSTALL\(@"([^"]+)",\s*@"([^"]+)",\s*"([^"]+)"',
            self.source,
        )
        self.assertEqual(len(hooks), 27)
        self.assertEqual(len(hooks), len({(c, s) for c, s, _ in hooks}))
        for class_name, selector, expected in hooks:
            with self.subTest(class_name=class_name, selector=selector):
                methods = {item["selector"]: item["encoding"] for item in self.classes[class_name]["methods"]}
                self.assertEqual(methods[selector], expected)

    def test_existing_selector_hooks_are_not_reinstalled(self):
        for selector in ("raw", "setRaw:", "setRawJSONDictionary:", "toDictionary", "mapContentToPHNoteComment",
                         "willCreateCellModelWith:scene:", "afterCreatedCellModel:interactMessage:scene:"):
            self.assertNotRegex(self.source, rf'XCA_L23_INSTALL\([^\n]*@"{re.escape(selector)}"')

    def test_calibration_cannot_claim_page_independent_evidence(self):
        self.assertIn('@"pageIndependentIdentityProven"] = @NO', self.source)
        self.assertIn('@"calibrationEvidenceOnly"] = @YES', self.source)
        self.assertIn('@"page_present"]', self.source)
        self.assertIn('@"page_presence_known"]', self.source)
        self.assertIn('@"responseTimingAnchorOnly":@YES', self.source)
        self.assertIn('@"decodedResponseAvailable":@NO', self.source)

    def test_calibration_retains_full_coverage_outside_store_events(self):
        self.assertIn('out[@"coverage"] = gL23Coverage.copy', self.source)
        self.assertIn('out[@"externalCoverage"] = gL23ExternalCoverage.copy', self.source)
        for key in ("installedHookCount", "requestCount", "responseCount", "modelCount"):
            self.assertIn(f'@"{key}"', self.source)

    def test_no_active_request_subscription_navigation_or_swift_ivar_access(self):
        for invocation in ("subscribeNext:", "performSelector:", "object_getIvar(", "ivar_getOffset(",
                           "pushViewController:", "popViewController", "sendTextMessage", "fetchMessageCommentWithParams:"):
            self.assertNotIn(invocation, self.source)
        self.assertIn('gL23ReadingDepth++', self.source)
        self.assertIn('@finally { gL23ReadingDepth--; }', self.source)
        self.assertIn('@"maxObservationsPerRun"] = @512', self.source)


if __name__ == "__main__":
    unittest.main()
