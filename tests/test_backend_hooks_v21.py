import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MultiPathHookABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}
        cls.source = (ROOT / "Sources" / "XCAArrivalHooksV21.inc").read_text(encoding="utf-8")

    def test_every_native_path_hook_matches_extracted_host_abi(self):
        hooks = re.findall(
            r'XCA_AI21_INSTALL\(@"([^"]+)",\s*@"([^"]+)",\s*@"([^"]+)",'
            r'\s*"([^"]+)".*?\b(YES|NO)\)',
            self.source,
            re.DOTALL,
        )
        self.assertEqual(len(hooks), 30)
        self.assertEqual(
            {hook[0] for hook in hooks},
            {"app_notification", "native_read", "native_model", "native_cache"},
        )
        for family, class_name, selector, expected, class_method in hooks:
            with self.subTest(family=family, class_name=class_name, selector=selector):
                catalog = self.classes[class_name]["class_methods" if class_method == "YES" else "methods"]
                methods = {entry["selector"]: entry["encoding"] for entry in catalog}
                self.assertEqual(methods[selector], expected)


if __name__ == "__main__":
    unittest.main()
