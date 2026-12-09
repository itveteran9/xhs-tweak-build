import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MessagePagingV33Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "Sources" / "XCAMessagePagingV33.inc").read_text(encoding="utf-8")
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}

    def test_every_static_hook_matches_metadata(self):
        hooks = re.findall(r'XCA_MP30_INSTALL\(@"([^"]+)",@"([^"]+)","([^"]+)"', self.source)
        self.assertEqual(len(hooks), 23)
        for class_name, selector, encoding in hooks:
            methods = {item["selector"]: item["encoding"] for item in self.classes[class_name]["methods"]}
            with self.subTest(class_name=class_name, selector=selector):
                self.assertEqual(methods[selector], encoding)

    def test_portable_evidence_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = str(Path(directory) / "message-paging-policy")
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "tests" / "message_paging_policy_v33.c"), "-o", binary], check=True)
            subprocess.run([binary], check=True)

    def test_class_factories_match_metadata(self):
        methods = {item["selector"]: item["encoding"]
                   for item in self.classes["XYPHMessageAPIRouter"]["class_methods"]}
        self.assertEqual(methods["fetchMessageBoxList:num:startId:"], "@40@0:8q16q24@32")
        self.assertEqual(methods["fetchMessageCommentWithParams:"], "@24@0:8@16")

    def test_observer_does_not_subscribe_or_send(self):
        for forbidden in ("subscribeNext:", "dataTaskWithRequest:", "sendAction:", "setContentOffset:",
                          "performSelector:", "valueForKey:", "$__lazy_storage_"):
            self.assertNotIn(forbidden, self.source)
        self.assertIn('@"observerCallsNativePagingMethods":@NO', self.source)
        self.assertIn('@"arrivalCaptureCompletenessProven":@NO', self.source)

    def test_dynamic_hooks_are_observed_class_and_exact_abi_only(self):
        self.assertIn('class_copyMethodList(cls,&count)', self.source)
        self.assertIn('strcmp(encoding,"v16@0:8")', self.source)
        self.assertIn('gMP30DynamicHookCount<20', self.source)
        self.assertIn('XCAMP30Discover(table.dataSource', self.source)
        self.assertIn('XCAMP30Discover(table.delegate', self.source)

    def test_tls_always_restored_after_original(self):
        self.assertIn('@finally { XCAMP30Leave(previous,context); }', self.source)
        self.assertIn('@"XCAMessagePagingScopeV33"', self.source)
        self.assertIn('@"nativeLoadMoreObserved":@(nativeMore ||', self.source)
        self.assertIn('@"XYMessageUIKit.InteractCommentAndATViewConroller"', self.source)

    def test_paging_projection_rejects_opaque_strings_and_overlimit(self):
        self.assertIn('bytes.length <= 4096', self.source)
        self.assertIn('NSJSONSerialization JSONObjectWithData:bytes', self.source)
        self.assertIn('XCAMP30PositionID(value) ? value : nil', self.source)
        self.assertIn('@"opaqueCursorValuesExported":@NO', self.source)


if __name__ == "__main__":
    unittest.main()
