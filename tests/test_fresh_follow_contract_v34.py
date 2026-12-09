from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FreshFollowContractV34Tests(unittest.TestCase):
    def test_native_read_chain_abis_match_host_metadata(self):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            classes = {item["name"]: item for item in json.load(handle)["classes"]}
        chain = (
            ("XYUserAPIService", "userInfoWithId:", "@24@0:8@16"),
            ("_TtC12XYWorldSnake6WSRURL", "data", "@16@0:8"),
            ("_TtC12XYWorldSnake5WSURL", "asMutableURLRequest", "@16@0:8"),
            ("_TtC12XYWorldSnake21WorldSnakeDataRequest", "rac_signalForJSONResponse", "@16@0:8"),
            ("RACSignal", "subscribeNext:error:completed:", "@40@0:8@?16@?24@?32"),
        )
        for class_name, selector, expected in chain:
            with self.subTest(class_name=class_name, selector=selector):
                methods = {item["selector"]: item["encoding"] for item in classes[class_name]["methods"]}
                self.assertEqual(methods[selector], expected)

    def test_only_verified_classes_and_selector_abis_choose_an_adapter(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / "fresh_follow_contract"
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "tests/fresh_follow_contract_v34.c"), "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
