from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Sources/XCANativeTestQueueV33.m"
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class AckReceiptV41Tests(unittest.TestCase):
    def run_policy(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        source = SOURCE.read_text(encoding="utf-8")
        policy = source.split("// Begin portable V41 ACK policy.", 1)[1].split("// End portable V41 ACK policy.", 1)[0]
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "ack_policy.c"
            binary = Path(directory) / "ack_policy"
            test.write_text('#include <assert.h>\n#include <string.h>\n' + policy + '\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", str(test), "-o", str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_exact_identity_scope_and_terminal_retention(self):
        self.run_policy('''
            assert(XCAV41AckMatches(1,0,"account","account","account","target","target"));
            assert(!XCAV41AckMatches(0,0,"account","account","account","target","target"));
            assert(!XCAV41AckMatches(1,1,"account","account","account","target","target"));
            assert(!XCAV41AckMatches(1,0,"account","other","account","target","target"));
            assert(!XCAV41AckMatches(1,0,"account","account","other","target","target"));
            assert(!XCAV41AckMatches(1,0,"account","account","account","other","target"));
            assert(!XCAV41AckMatches(1,0,"account",0,"account","target","target"));
            assert(!XCAV41AckMatches(1,0,"","","","target","target"));
            assert(!XCAV41AckBindingMayExpire(1,100,10000));
            assert(!XCAV41AckBindingMayExpire(0,100,699.99));
            assert(XCAV41AckBindingMayExpire(0,100,700));
            assert(!XCAV41AckBindingMayExpire(0,0,10000));
            assert(!XCAV41AckTerminalBindingsOverLimit(512));
            assert(XCAV41AckTerminalBindingsOverLimit(513));
        ''')

    def test_registration_requires_saved_submitted_uuid_and_active_survives_limits(self):
        source = SOURCE.read_text(encoding="utf-8")
        persist = source.split("- (BOOL)persistJob:(XCAV33NativeJob *)job phase:", 2)[2].split("- (BOOL)persistVerification:", 1)[0]
        self.assertLess(persist.index("updateAckReceiptStateForJob"), persist.index("if (_journalBlocked"))
        self.assertIn('BOOL active = [job.status isEqual:@"running"] && job.verification.busy', persist)
        self.assertIn("if (saved) [self registerAckReceiptsForJob", persist)
        registration = source.split("- (void)registerAckReceiptsForJob:", 2)[2].split("- (void)recordAckReceipt:", 1)[0]
        self.assertIn('stringByAppendingString:@"Submitted"', registration)
        for field in ("accountID", "userID", "jobKey", "phase"):
            self.assertIn(f'known[@"{field}"]', registration)
        self.assertIn('known[@"identityConflict"] = @YES', registration)
        self.assertIn('@"submittedRunID":job.context[@"runID"]', registration)
        prune = source.split("- (void)pruneAckReceipts {", 1)[1].split("- (void)updateAckReceiptStateForJob:", 1)[0]
        self.assertIn('if ([binding[@"active"] boolValue]) continue', prune)
        self.assertIn("XCAV41AckTerminalBindingsOverLimit(terminalCount)", prune)

    def test_late_callback_is_passive_and_survives_pause_or_compaction(self):
        source = SOURCE.read_text(encoding="utf-8")
        record = source.split("- (void)recordAckReceipt:(NSDictionary *)receipt {", 1)[1].split("- (void)observeAckMessage:", 1)[0]
        self.assertIn("_ackBindings[uuid]", record)
        self.assertIn("XCAV41AckMatches", record)
        self.assertIn('@"lateAfterTerminal"', record)
        self.assertIn('@"terminalResultUnchanged"] = @YES', record)
        self.assertIn('@"recipientDeliveryConfirmed"] = @NO', record)
        self.assertIn('@"automation_message_receipt_v41"', record)
        for mutation in ("persistJob:", "saveEntry:", "processAck:", "finish:", "startPreparedJob:", "_completed++", "_failed++"):
            self.assertNotIn(mutation, record)
        self.assertNotIn("_ackBindings removeAllObjects", source)
        self.assertNotIn("_ackHistory removeAllObjects", source)
        self.assertIn("if (history.count > XCAV41AckHistoryPerUUID)", record)
        self.assertIn('[previous[@"callback"] isEqual:value]', record)
        self.assertIn('@"ackReceiptHistory":ackReceipts.copy', source)

    def test_primitive_snapshot_before_async_and_sensitive_values_absent(self):
        source = SOURCE.read_text(encoding="utf-8")
        overload = source.split("callbackSource:(NSString *)callbackSource {", 1)[1].split("- (void)observeNativeReceipt:", 1)[0]
        self.assertLess(overload.index("XCAV41NativeReceiptSnapshot"), overload.index("dispatch_async"))
        self.assertLess(overload.index("observeNativeReceipt:receipt"), overload.index("job.verification observeAckMessage"))
        sanitize = source.split("static NSDictionary *XCAV41SanitizedReceipt", 1)[1].split("// Begin portable V41 ACK policy.", 1)[0]
        for value in ("localizedDescription", "userInfo", '@"content"', "description]", "NSLog"):
            self.assertNotIn(value, sanitize)
        self.assertIn('@"nativeErrorDomain"', sanitize)
        self.assertIn('@"nativeErrorCode"', sanitize)
        self.assertIn('@"antiSpanReasonValueRecorded"] = @NO', sanitize)
        self.assertIn('![value[@"callbackSource"] isEqual:@"native_failure"]', sanitize)

    def test_actual_ios_arc_blocks_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK), "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-Wno-nullability-completeness", "-Wno-unguarded-availability-new", str(SOURCE)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
