import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


def descendants(node):
    yield node
    for child in node.get("inner", []):
        yield from descendants(child)


def ast_declarations(source, name_filter):
    result = subprocess.run(
        [str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
         "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wno-nullability-completeness",
         "-Xclang", "-ast-dump=json", "-Xclang", "-ast-dump-filter", "-Xclang",
         name_filter, str(source)],
        check=True, text=True, capture_output=True,
    )
    return [json.loads(part) for part in re.split(r"^Dumping [^\n]+:\n", result.stdout,
                                                flags=re.MULTILINE) if part.strip()]


class DurableReloadV33Tests(unittest.TestCase):
    def test_compiled_legacy_conversion_rejects_invalid_values_and_shapes(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "boolean_policy"
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(ROOT / "tests/durable_boolean_policy_v29.c"),
                            "-lm", "-o", str(executable)], check=True, capture_output=True)
            subprocess.run([str(executable)], check=True, capture_output=True)

    def test_actual_ios_compiler_reproduces_v28_integer_boxing(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos cross-compiler and iOS SDK required")
        declarations = ast_declarations(ROOT / "tests/durable_boxing_v29.m", "probe")
        by_name = {node["name"]: node for node in declarations}
        legacy = [node["selector"] for node in descendants(by_name["probe_legacy_comparison"])
                  if node.get("kind") == "ObjCBoxedExpr"]
        canonical = [node["selector"] for node in descendants(by_name["probe_canonical_comparison"])
                     if node.get("kind") == "ObjCBoxedExpr"]
        self.assertEqual(legacy, ["numberWithInt:"])
        self.assertEqual(canonical, ["numberWithBool:", "numberWithBool:"])

    def test_production_eligible_after_cutoff_writer_uses_boolean_constructor(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos cross-compiler and iOS SDK required")
        declarations = ast_declarations(ROOT / "Sources/XCADurableInboxV33.m",
                                        "observeMentionsRows")
        values = []
        seen_literals = set()
        for declaration in declarations:
            for node in descendants(declaration):
                if node.get("kind") != "ObjCDictionaryLiteral":
                    continue
                if node["id"] in seen_literals:
                    continue
                seen_literals.add(node["id"])
                children = node.get("inner", [])
                for index in range(0, len(children) - 1, 2):
                    keys = [child.get("value") for child in descendants(children[index])
                            if child.get("kind") == "StringLiteral"]
                    if '"eligibleAfterCutoff"' in keys:
                        values.append(children[index + 1])
        self.assertEqual(len(values), 1, "Find the actual persisted record flag writer")
        selectors = [node["selector"] for node in descendants(values[0])
                     if node.get("kind") == "ObjCBoxedExpr"]
        self.assertEqual(selectors, ["numberWithBool:", "numberWithBool:"])


if __name__ == "__main__":
    unittest.main()
