import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostNetworkCalibrationABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}
        cls.source = (ROOT / "Sources" / "XCAHostNetworkCalibrationV23.inc").read_text(encoding="utf-8")

    def test_each_installed_host_selector_matches_supplied_native_abi(self):
        hooks = re.findall(r'XCA_H23_INSTALL\(@"([^"]+)", @"([^"]+)", "([^"]+)"', self.source)
        self.assertEqual(len(hooks), 4)
        for name, selector, encoding in hooks:
            with self.subTest(name=name, selector=selector):
                actual = {m["selector"]: m["encoding"] for m in self.classes[name]["methods"]}
                self.assertEqual(actual[selector], encoding)

    def test_preprocessors_pass_options_as_unsigned_arm64_word(self):
        for name in ["_TtC10XYAPIRoute31XYAPIEdithRouteJsonPreprocessor", "_TtC10XYAPIRoute26XYAPIRouteJsonPreprocessor"]:
            with self.subTest(name=name):
                method = next(m for m in self.classes[name]["methods"] if m["selector"].startswith("preprocess:"))
                self.assertIn("Q24", method["encoding"])
                self.assertTrue(method["encoding"].endswith("^@72"))

    def test_af_serializer_has_no_request_argument_and_needs_enclosing_scope(self):
        methods = {m["selector"]: m["encoding"] for m in self.classes["AFJSONResponseSerializer"]["methods"]}
        self.assertEqual(methods["responseObjectForResponse:data:error:"], "@40@0:8@16@24^@32")


if __name__ == "__main__":
    unittest.main()
