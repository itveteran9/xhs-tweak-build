import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ReadResponseHookABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}
        cls.source = (ROOT / "Sources" / "XCAReadResponseV22.inc").read_text(encoding="utf-8")

    def test_every_host_read_hook_matches_metadata(self):
        hooks = re.findall(
            r'XCA_R22_INSTALL\(@"([^"]+)",\s*@"([^"]+)",\s*"([^"]+)".*?\b(YES|NO)\)',
            self.source,
            re.DOTALL,
        )
        self.assertEqual(len(hooks), 16)
        for class_name, selector, expected, class_method in hooks:
            with self.subTest(class_name=class_name, selector=selector):
                catalog = self.classes[class_name]["class_methods" if class_method == "YES" else "methods"]
                methods = {entry["selector"]: entry["encoding"] for entry in catalog}
                self.assertEqual(methods[selector], expected)


if __name__ == "__main__":
    unittest.main()
