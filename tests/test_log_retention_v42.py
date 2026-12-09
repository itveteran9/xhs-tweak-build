"""Static and SDK checks for the V42 durable log-retention contract.

The production store writes the event stream asynchronously, so these checks
focus on the boundaries that must hold even when a device is under load:
the event cap is no longer the old 2,000-record cap, state and archive limits
can carry that cap, and clearing the log is an explicit, reversible UI action.
"""

from __future__ import annotations

import ast
import operator
import os
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "Sources" / "XCAStore.m"
STORE_HEADER = ROOT / "Sources" / "XCAStore.h"
UI = ROOT / "Sources" / "XCAUI.m"
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
}


def _integer_expression(expression: str) -> int:
    """Evaluate the small integer expressions used by XCAStore constants."""

    tree = ast.parse(expression.strip(), mode="eval")

    def visit(node: ast.AST) -> int:
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError(f"unsupported integer expression: {expression!r}")

    value = visit(tree)
    if value < 0:
        raise ValueError(f"negative constant: {expression!r}")
    return value


def _constant(source: str, name: str) -> int:
    match = re.search(
        rf"(?:static\s+)?const\s+NSUInteger\s+{re.escape(name)}\s*=\s*([^;]+);",
        source,
    )
    if not match:
        raise AssertionError(f"missing XCAStore constant {name}")
    return _integer_expression(match.group(1))


class LogRetentionV42Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = STORE.read_text(encoding="utf-8")
        self.ui = UI.read_text(encoding="utf-8")
        self.header = STORE_HEADER.read_text(encoding="utf-8")

    def test_event_capacity_and_storage_limits_support_ten_thousand_records(self):
        max_events = _constant(self.store, "XCAMaxEvents")
        max_state = _constant(self.store, "XCAMaxStateBytes")
        max_archive = _constant(self.store, "XCAMaxArchiveBytes")
        max_export = _constant(self.store, "XCAMaxExportBytes")

        self.assertTrue(max_events == 0 or max_events >= 10_000)
        # The serialized state must have room for the requested event count;
        # otherwise a larger logical cap would still silently discard records.
        self.assertGreaterEqual(max_state, 16 * 1024 * 1024)
        self.assertGreaterEqual(max_archive, max_state)
        self.assertGreaterEqual(max_export, max_state)

        archive_method = self.store.split(
            "- (NSDictionary *)archiveDictionary", 1
        )[1].split("- (NSData *)serializedStateWithError:", 1)[0]
        for field in (
            'maxComments":@(XCAMaxComments)',
            'maxEvents":@(XCAMaxEvents)',
            'maxStateBytes":@(XCAMaxStateBytes)',
            'maxImportBytes":@(XCAMaxArchiveBytes)',
            'maxExportBytes":@(XCAMaxExportBytes)',
        ):
            self.assertIn(field, archive_method)

    def test_all_event_paths_use_shared_capacity_and_have_no_legacy_2000_cap(self):
        # Append, state serialization, import validation, and import merge must
        # all use the same capacity constant. A single stale literal would make
        # the UI count differ from what survives a reload or import.
        serialized = self.store.split(
            "- (NSData *)serializedStateWithError:", 1
        )[1].split("- (BOOL)prepareDirectoryWithError:", 1)[0]
        validated = self.store.split(
            "- (NSDictionary *)validatedArchive:", 1
        )[1].split("- (void)loadState", 1)[0]
        append = self.store.split("- (void)appendEvent:", 1)[1].split(
            "- (void)scheduleDiagnosticFlushV33", 1
        )[0]
        imported_merge = self.store.split("- (BOOL)importArchiveAtURL:", 1)[1].split(
            "- (void)clearEvents", 1
        )[0]
        for section in (serialized, validated, append):
            self.assertIn("XCAMaxEvents", section)
        self.assertNotIn("10 MiB", validated)
        # Import merges through persist/serializedStateWithError:, so it must
        # retain that durable path instead of maintaining a second cap.
        self.assertIn("[self persist:&writeError]", imported_merge)
        self.assertIn("XCAMaxArchiveBytes", imported_merge)
        self.assertNotIn("10 MiB", imported_merge)
        self.assertNotIn("2000", imported_merge)

        stale_lines = [
            line.strip()
            for line in self.store.splitlines()
            if re.search(r"(?<!\d)2000(?!\d)", line)
            and re.search(r"event|事件|日志|log", line, re.IGNORECASE)
        ]
        self.assertEqual([], stale_lines, "legacy 2,000 event cap remains: " + repr(stale_lines))
        self.assertNotRegex(self.store, r"XCAMaxEvents\s*=\s*2000\b")
        self.assertNotRegex(self.store, r"(?<!\d)2000 条事件")

    def test_clear_events_is_public_and_rolls_back_when_persistence_fails(self):
        self.assertRegex(self.header, r"- \(void\)clearEvents\s*;")
        clear_method = self.store.split("- (void)clearEvents", 1)[1].split("@end", 1)[0]
        self.assertIn("NSArray *old", clear_method)
        self.assertIn("removeAllObjects", clear_method)
        self.assertIn("[self persist:&error]", clear_method)
        self.assertRegex(clear_method, r"_events\s*=\s*\[old\s+mutableCopy\]")
        self.assertIn("reportPersistenceFailure:error", clear_method)
        self.assertIn("notifyError:nil", clear_method)

    def test_log_ui_exposes_destructive_clear_only_after_confirmation(self):
        records = self.ui.split("@implementation XCARecordsController", 1)[1].split(
            "@end", 1
        )[0]
        self.assertIn("clearEvents", records)
        self.assertRegex(records, r'initWithTitle:@"清空[^" ]*日志?[^" ]*"')
        self.assertIn("UIAlertController", records)
        self.assertIn("UIAlertActionStyleDestructive", records)
        self.assertIn("UIAlertActionStyleCancel", records)
        self.assertLess(records.index("UIAlertController"), records.index("clearEvents"))
        self.assertLess(records.index("UIAlertActionStyleDestructive"), records.index("clearEvents"))

    def test_store_and_ui_compile_against_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        for filename in ("XCAStore.m", "XCAUI.m"):
            result = subprocess.run(
                [
                    str(CLANG),
                    "-target",
                    "arm64-apple-ios12.0",
                    "-isysroot",
                    str(SDK),
                    "-fobjc-arc",
                    "-fblocks",
                    "-fsyntax-only",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-Wno-unused-parameter",
                    "-Wno-deprecated-declarations",
                    "-Wno-nullability-completeness",
                    "-Wno-unguarded-availability-new",
                    str(ROOT / "Sources" / filename),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
