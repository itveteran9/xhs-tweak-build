from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get('THEOS', '/home/root200301/theos'))
CLANG = THEOS / 'toolchain/linux/iphone/bin/clang'
SDK = THEOS / 'sdks/iPhoneOS16.5.sdk'


class ReaderGuardV47Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        source_text = ('#include <assert.h>\n#include <float.h>\n'
                       '#include "XCAReadPacingPolicyV47.h"\n'
                       'int main(void) {\n' + body + '\nreturn 0;\n}\n')
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'reader_guard.c'
            binary = Path(directory) / 'reader_guard'
            source.write_text(source_text, encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-I', str(ROOT / 'Sources'), str(source), '-lm', '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_each_read_obeys_spacing_including_foreground_reset_and_clock_rollback(self):
        self.run_c(r'''
            XCAReadPacingStateV47 account = {0};
            assert(XCAR47ReadAllowed(account, 1000));
            account.lastReadAt = 1000;
            for (unsigned int reset = 0; reset < 100; reset++) {
                assert(!XCAR47ReadAllowed(account, 1001));
                assert(XCAR47Remaining(account, 1001) == 9);
            }
            assert(!XCAR47ReadAllowed(account, 1009.999));
            assert(XCAR47ReadAllowed(account, 1010));
            assert(!XCAR47ReadAllowed(account, 999));
            assert(XCAR47Remaining(account, 999) == 11);
            account.lastReadAt = 1010;
            assert(!XCAR47ReadAllowed(account, 1010));
        ''')

    def test_security_pause_persists_across_reader_reset_and_process_state_reload(self):
        self.run_c(r'''
            XCAReadPacingStateV47 account = {.lastReadAt=1000};
            assert(XCAR47SecurityFailure(&account, 1002, 0));
            assert(account.securityFailureCount == 1);
            assert(account.nextSecurityRetryAt == 1062);
            XCAReadPacingStateV47 persisted = account;
            for (unsigned int reset = 0; reset < 100; reset++) {
                account = persisted;
                assert(!XCAR47ReadAllowed(account, 1061));
                assert(!XCAR47ResumeAllowed(account, 1061));
            }
            assert(XCAR47ReadAllowed(account, 1062));
            assert(XCAR47SecurityFailure(&account, 1062, 0));
            assert(account.securityFailureCount == 2);
            assert(account.nextSecurityRetryAt == 1182);
            assert(!XCAR47ReadAllowed(account, 1122));
        ''')

    def test_exponential_security_backoff_caps_and_never_shortens_existing_pause(self):
        self.run_c(r'''
            double expected[] = {60, 120, 240, 480, 900, 900, 900};
            for (unsigned int i=0; i<sizeof(expected)/sizeof(expected[0]); i++)
                assert(XCAR47SecurityDelay(i+1, 0) == expected[i]);
            assert(XCAR47SecurityDelay(UINT_MAX, 0) == 900);
            XCAReadPacingStateV47 account = {0};
            assert(XCAR47SecurityFailure(&account, 1000, 500));
            assert(account.nextSecurityRetryAt == 1500);
            assert(XCAR47SecurityFailure(&account, 1002, 0));
            assert(account.nextSecurityRetryAt == 1500);
            assert(account.securityFailureCount == 2);
        ''')

    def test_retry_after_numeric_hint_can_extend_pause_and_unsafe_deadline_blocks(self):
        self.run_c(r'''
            assert(XCAR47SecurityDelay(1, 2) == 60);
            assert(XCAR47SecurityDelay(1, 600) == 600);
            assert(XCAR47SecurityDelay(1, 9000) == 9000);
            assert(XCAR47SecurityDelay(1, -1) == 60);
            assert(XCAR47SecurityDelay(1, NAN) == 60);
            assert(XCAR47SecurityDelay(1, INFINITY) == 60);
            XCAReadPacingStateV47 account = {0};
            assert(!XCAR47SecurityFailure(&account, 1000, DBL_MAX));
            assert(account.requiresReview);
            assert(!XCAR47ReadAllowed(account, 2000));
            assert(!XCAR47ResumeAllowed(account, XCAR47_MAX_EPOCH_SECONDS));
        ''')

    def test_persistence_failure_blocks_reads_and_cannot_resume_before_cooldown(self):
        self.run_c(r'''
            XCAReadPacingStateV47 account = {.lastReadAt=1000};
            assert(XCAR47SecurityFailure(&account, 1002, 0));
            account.persistenceBlocked = 1;
            assert(!XCAR47ReadAllowed(account, 1100));
            assert(!XCAR47ResumeAllowed(account, 1061));
            assert(XCAR47ResumeAllowed(account, 1062));
            account.persistenceBlocked = 0;
            assert(XCAR47ReadAllowed(account, 1062));
            assert(account.securityFailureCount == 1);
            assert(account.nextSecurityRetryAt == 1062);
            assert(account.lastReadAt == 1000);
            account.requiresReview = 1;
            assert(!XCAR47ReadAllowed(account, 1100));
            assert(!XCAR47ResumeAllowed(account, 1100));
        ''')

    def test_unrelated_account_and_unknown_errors_are_not_mapped_to_security_pause(self):
        self.run_c(r'''
            XCAReadPacingStateV47 first = {0}, second = {0};
            assert(XCAR47SecurityFailure(&first, 1000, 0));
            assert(!XCAR47ReadAllowed(first, 1001));
            assert(XCAR47ReadAllowed(second, 1001));
            assert(second.securityFailureCount == 0);
            assert(XCAR47RestrictedReadError("com.xingin.security.httperr", 461, 0));
            assert(XCAR47RestrictedReadError("com.xingin.security.httperr", 429, 0));
            assert(XCAR47RestrictedReadError("HTTP", 429, 0));
            assert(XCAR47RestrictedReadError("unknown", 0, 429));
            assert(!XCAR47RestrictedReadError("unknown", 461, 0));
            assert(!XCAR47RestrictedReadError("unknown", 429, 0));
            assert(!XCAR47RestrictedReadError("NSURLErrorDomain", -1001, 0));
            assert(!XCAR47RestrictedReadError("NSURLErrorDomain", 429, 0));
            assert(!XCAR47RestrictedReadError(NULL, 461, 0));
        ''')

    def test_invalid_clock_and_stored_state_fail_closed(self):
        self.run_c(r'''
            XCAReadPacingStateV47 account = {0};
            assert(!XCAR47ReadAllowed(account, 0));
            assert(!XCAR47ReadAllowed(account, NAN));
            assert(!XCAR47ReadAllowed(account, INFINITY));
            assert(!XCAR47ReadAllowed(account, -1));
            account.lastReadAt = NAN;
            assert(!XCAR47ReadAllowed(account, 1000));
            assert(!XCAR47ResumeAllowed(account, 1000));
            assert(!XCAR47SecurityFailure(&account, 1000, 0));
            account.lastReadAt = 1000;
            account.nextSecurityRetryAt = -1;
            assert(!XCAR47ReadAllowed(account, 2000));
        ''')

    def test_guard_is_passive_and_preserves_error_only_as_domain_code_scope(self):
        source = (ROOT / 'Sources/XCAReaderGuardV47.m').read_text(encoding='utf-8')
        self.assertIn('[self.defaults synchronize]', source)
        self.assertIn('row[@"persistenceBlocked"] = @YES;', source)
        self.assertNotIn('removeObjectForKey:', source)
        self.assertNotIn('NSURLSession', source)
        self.assertNotIn('UIApplication', source)
        self.assertNotIn('localizedDescription', source)
        self.assertNotIn('@"userInfo"', source)
        committed = source.split('- (BOOL)recordCommittedPageForAccount:', 1)[1].split('- (BOOL)resumeAfterCooldownForAccount:', 1)[0]
        self.assertNotIn('row[@"lastReadAt"] =', committed)
        resume = source.split('- (BOOL)resumeAfterCooldownForAccount:', 1)[1].split('- (NSDictionary *)diagnosticsForAccount:', 1)[0]
        self.assertIn('XCAR47ResumeAllowed', resume)
        self.assertNotIn('row[@"securityFailureCount"] =', resume)
        self.assertNotIn('row[@"nextSecurityRetryAt"] =', resume)

    def test_guard_compiles_with_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        subprocess.run([str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                        '-fobjc-arc', '-fblocks', '-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                        '-Wno-nullability-completeness', '-Wno-unguarded-availability-new',
                        str(ROOT / 'Sources/XCAReaderGuardV47.m')],
                       check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
