from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Sources/XCASingleVerification.m"
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class AckGraceV41Tests(unittest.TestCase):
    def run_policy(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "ack_grace.c"
            binary = Path(directory) / "ack_grace"
            test.write_text('#include <assert.h>\n#include "XCAAckGracePolicyV41.h"\n#include "XCASingleVerificationPolicyV19.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "Sources"), str(test), "-o", str(binary)], check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_failure_then_confirmed_success_and_failure_after_success(self):
        self.run_policy('''
            int hasPrevious=0, previousConfirmed=0;
            assert(XCAAckPreferIncomingV41(hasPrevious,previousConfirmed,1,0));
            hasPrevious=1;
            assert(XCAAckPreferIncomingV41(hasPrevious,previousConfirmed,0,1));
            previousConfirmed=1;
            assert(!XCAAckPreferIncomingV41(hasPrevious,previousConfirmed,0,0));
            assert(XCAAckPreferIncomingV41(hasPrevious,previousConfirmed,1,0));
            previousConfirmed=0;
            assert(XCAAckPreferIncomingV41(hasPrevious,previousConfirmed,0,1));
            assert(XCASingleAckSuccessful(1,1,0,1));
            assert(!XCASingleAckSuccessful(1,1,1,1));
            assert(!XCASingleAckSuccessful(1,0,0,1));
            assert(!XCASingleAckSuccessful(1,1,0,0));
        ''')

    def test_wrong_uuid_account_receiver_never_recovers(self):
        self.run_policy('''
            assert(XCASingleAckMatches(1,"uuid","uuid","account","account","target","target"));
            assert(!XCASingleAckMatches(1,"uuid","other","account","account","target","target"));
            assert(!XCASingleAckMatches(1,"uuid","uuid","account","other","target","target"));
            assert(!XCASingleAckMatches(1,"uuid","uuid","account","account","target","other"));
            assert(!XCASingleAckMatches(0,"uuid","uuid","account","account","target","target"));
            assert(!XCASingleAckSuccessful(0,1,0,1));
        ''')

    def test_timeout_does_not_override_failure_grace_or_settling(self):
        self.run_policy('''
            assert(XCAAckTimeoutMayFinishV41(0,0,0));
            assert(!XCAAckTimeoutMayFinishV41(1,0,0));
            assert(!XCAAckTimeoutMayFinishV41(0,1,0));
            assert(!XCAAckTimeoutMayFinishV41(0,0,1));
            assert(!XCAAckTimeoutMayFinishV41(1,1,1));
            assert(XCAAckGraceMayExpireV41(1,1,1,1,1,1));
            assert(!XCAAckTimeoutMayFinishV41(0,1,1));
        ''')

    def test_stale_grace_timer_and_wrong_phase_cannot_finish(self):
        self.run_policy('''
            int flags[6]={1,1,1,1,1,1};
            for (int index=0; index<6; index++) {
                flags[index]=0;
                assert(!XCAAckGraceMayExpireV41(flags[0],flags[1],flags[2],flags[3],flags[4],flags[5]));
                flags[index]=1;
            }
            assert(XCAAckGraceMayExpireV41(flags[0],flags[1],flags[2],flags[3],flags[4],flags[5]));
        ''')

    def test_active_source_uses_policy_without_resending(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('#import "XCAAckGracePolicyV41.h"', source)
        observe = source.split("- (void)observeAckMessage:", 1)[1].split("- (void)processAck:", 1)[0]
        self.assertIn("XCAAckPreferIncomingV41", observe)
        process = source.split("- (void)processAck:(NSDictionary *)ack generation:", 1)[1]
        self.assertLess(process.index("if (!matches) return"), process.index("same_uuid_recovered_native_success"))
        self.assertLess(process.index('stringByAppendingString:@"TransportVerified"'), process.index("self.ackFailurePending = YES"))
        self.assertIn("XCAAckGraceMayExpireV41", process)
        self.assertIn("self.ackFailureSequence", process)
        failure = process.split("if (!self.ackFailurePending)", 1)[1].split("#else", 1)[0]
        self.assertIn('@"resendInvoked":@NO', failure)
        self.assertNotIn("submitPhase:", failure)
        self.assertNotIn("invokeSendV41:", failure)
        self.assertNotIn("scheduleAccount:", failure)
        self.assertIn("self.ackFailurePending = NO; self.ackFailureSequence++", process)
        send = source.split("- (void)invokeSendV41:(NSString *)phase {", 1)[1].split("- (void)observeAckMessage:", 1)[0]
        self.assertIn("XCAAckTimeoutMayFinishV41", send)
        self.assertLess(send.index("self.latest[[phase stringByAppendingString:@\"Submitted\"]]"), send.index("15 * NSEC_PER_SEC"))

    def test_actual_ios_arc_blocks_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK), "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-Wno-deprecated-declarations", "-Wno-nullability-completeness", "-Wno-unguarded-availability-new", str(SOURCE)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
