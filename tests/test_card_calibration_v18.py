import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CARD = "_TtC12XYMessageKit30ShareToMessageNoteCommentModel"


class CardCalibrationABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            classes = {item["name"]: item for item in json.load(handle)["classes"]}
        cls.methods = {item["selector"]: item["encoding"] for item in classes[CARD]["methods"]}

    def test_constructor_and_serializer_have_verified_object_abi(self):
        self.assertEqual(self.methods["init"], "@16@0:8")
        self.assertEqual(self.methods["associateCommentJsonString"], "@16@0:8")
        self.assertEqual(self.methods["initWithCommentModel:noteModel:"], "@32@0:8@16@24")

    def test_every_dry_run_setter_accepts_an_object(self):
        selectors = [
            "setCommentId:", "setNoteId:", "setComment:", "setCommentVersion:", "setChannel:",
            "setNoteType:", "setMessageTypeStr:", "setLink:", "setCover:", "setCommentContent:",
            "setRealCommentContent:", "setNoteTitle:", "setNickname:", "setCommentImageUrl:",
            "setCommentImageWidth:", "setCommentImageHeight:",
        ]
        for selector in selectors:
            with self.subTest(selector=selector):
                self.assertEqual(self.methods[selector], "v24@0:8@16")

    def test_card_snapshot_getters_have_verified_object_abi(self):
        for selector in ["commentId", "noteId", "link", "noteTitle"]:
            with self.subTest(selector=selector):
                self.assertEqual(self.methods[selector], "@16@0:8")


if __name__ == "__main__":
    unittest.main()
