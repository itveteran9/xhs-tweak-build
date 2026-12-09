import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class RouteCaptureABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "Sources" / "XCARouteCapture.m").read_text(encoding="utf-8")
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {item["name"]: item for item in json.load(handle)["classes"]}

    def test_every_installed_hook_matches_extracted_host_abi(self):
        names = {
            "profile": "XYPFProfileViewController",
            "chat": "XYNewMessageChatRouteContext",
            "router": "XYNewMessageRouterContext",
        }
        hooks = re.findall(r'RCInstall\((profile|chat|router),\s*@"([^"]+)",\s*"([^"]+)"', self.source)
        self.assertEqual(len(hooks), 13)
        for variable, selector, encoding in hooks:
            with self.subTest(class_name=names[variable], selector=selector):
                methods = {item["selector"]: item["encoding"] for item in self.classes[names[variable]]["methods"]}
                self.assertEqual(methods.get(selector), encoding)

    def test_all_read_only_getters_match_object_or_bool_abi(self):
        getters = {
            "XYPFProfileViewController": {
                "userId": "@16@0:8", "fromNoteID": "@16@0:8",
                "associateNoteComment": "@16@0:8", "associateNote": "@16@0:8", "parentSource": "@16@0:8",
            },
            "XYNewMessageChatRouteContext": {
                "userId": "@16@0:8", "source": "@16@0:8", "followStatus": "@16@0:8", "isFriend": "B16@0:8",
            },
            "XYNewMessageRouterContext": {
                "userId": "@16@0:8", "targetUserId": "@16@0:8", "source": "@16@0:8",
                "chatParamters": "@16@0:8", "attachment": "@16@0:8",
            },
        }
        for class_name, expected in getters.items():
            methods = {item["selector"]: item["encoding"] for item in self.classes[class_name]["methods"]}
            for selector, encoding in expected.items():
                with self.subTest(class_name=class_name, selector=selector):
                    self.assertEqual(methods.get(selector), encoding)


if __name__ == "__main__":
    unittest.main()
