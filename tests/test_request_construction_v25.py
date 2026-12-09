import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RequestConstructionV25Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}

    def test_new_hook_abis_match_host_metadata(self):
        for filename, macro, count in (
            ("XCARequestConstructionV25.inc", "XCA_Q25_INSTALL", 6),
            ("XCAHeadlessReadV25.inc", "XCA_H25_INSTALL", 10),
        ):
            source = (ROOT / "Sources" / filename).read_text(encoding="utf-8")
            hooks = re.findall(
                macro + r'\(@"([^"]+)",\s*@"([^"]+)",\s*"([^"]+)"', source
            )
            self.assertEqual(len(hooks), count)
            for class_name, selector, encoding in hooks:
                with self.subTest(class_name=class_name, selector=selector):
                    methods = {item["selector"]: item["encoding"] for item in self.classes[class_name]["methods"]}
                    self.assertEqual(methods[selector], encoding)


if __name__ == "__main__":
    unittest.main()
