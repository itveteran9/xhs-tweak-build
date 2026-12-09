import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BackendHookABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}

    def test_every_backend_hook_matches_extracted_host_abi(self):
        source = (ROOT / "Sources" / "XCAArrivalHooksV20.inc").read_text(encoding="utf-8")
        hooks = re.findall(
            r'XCA_AI_INSTALL\(@"([^"]+)",\s*@"([^"]+)",\s*"([^"]+)".*?\b(YES|NO)\)',
            source,
            re.DOTALL,
        )
        self.assertGreaterEqual(len(hooks), 12)
        for class_name, selector, expected, class_method in hooks:
            with self.subTest(class_name=class_name, selector=selector):
                catalog = self.classes[class_name]["class_methods" if class_method == "YES" else "methods"]
                methods = {entry["selector"]: entry["encoding"] for entry in catalog}
                self.assertEqual(methods[selector], expected)


if __name__ == "__main__":
    unittest.main()
