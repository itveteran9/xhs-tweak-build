from pathlib import Path
import os
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get('THEOS', '/home/root200301/theos'))
CLANG = THEOS / 'toolchain/linux/iphone/bin/clang'
SDK = THEOS / 'sdks/iPhoneOS16.5.sdk'


class FullAuditV47Tests(unittest.TestCase):
    def setUp(self):
        self.header = (ROOT / 'Sources/XCAFullAuditV47.h').read_text(encoding='utf-8')
        self.source = (ROOT / 'Sources/XCAFullAuditV47.m').read_text(encoding='utf-8')

    def test_public_api_is_explicitly_readonly_and_export_aggregates_without_queue_coupling(self):
        for signature in (
            '- (nullable NSDictionary *)appendEvent:(NSDictionary *)event error:(NSError **)error',
            '- (nullable NSArray<NSDictionary *> *)loadAllEventsWithError:(NSError **)error',
            '- (BOOL)clearWithError:(NSError **)error',
            '+ (NSArray<NSDictionary *> *)commentTimelinesForEvents:(NSArray<NSDictionary *> *)events',
        ):
            self.assertIn(signature, self.header)
        self.assertNotIn('XCAExecutionLedgerV36', self.source)
        self.assertNotIn('XCANativeTestQueueV33', self.source)
        self.assertIn('receipts:(NSArray<NSDictionary *> *)receipts', self.header)

    def test_journal_is_append_only_unbounded_and_clear_does_not_touch_ledger(self):
        self.assertIn('@"phase-events.jsonl"', self.source)
        self.assertIn('@"XHSAutomationV47Audit"', self.source)
        self.assertIn('@"format":@"append_only_jsonl"', self.source)
        self.assertIn('@"eventCountLimit":@0', self.source)
        self.assertIn('@"agePruningEnabled":@NO', self.source)
        self.assertIn('@"ledgerModified":@NO', self.source)
        clear = self.source.split('- (BOOL)clearWithError:', 1)[1].split('- (NSDictionary *)diagnostics', 1)[0]
        self.assertNotIn('XCAExecutionLedger', clear)
        self.assertNotIn('removeItemAtURL:', clear)

    def test_write_failure_blocks_future_appends_and_does_not_report_by_recursive_append(self):
        self.assertIn('self.readOnlyBlocked = YES;', self.source)
        self.assertIn('if (self.readOnlyBlocked)', self.source)
        self.assertIn('self.writeFailureCount++', self.source)
        self.assertIn('self.lastError = error', self.source)
        self.assertNotIn('appendEvent:', self.source.split('- (void)blockWithError:', 1)[1].split('- (BOOL)prepareDirectory:', 1)[0])
        self.assertIn('full_audit_partial_tail_preserved', self.source)
        self.assertIn('full_audit_file_changed_requires_review', self.source)

    def test_sanitized_event_only_and_no_raw_auth_or_content_capture(self):
        self.assertIn('The caller supplies its already sanitized event', self.header)
        self.assertIn('@"rawContentCaptured":@NO', self.source)
        self.assertIn('@"credentialsCaptured":@NO', self.source)
        self.assertNotIn('messageText', self.source)
        self.assertNotIn('authToken', self.source)
        self.assertNotIn('HTTPBody', self.source)
        self.assertNotIn('NSLog', self.source)

    def test_timeline_groups_only_exact_account_and_comment_identity_and_retains_all_scopes(self):
        self.assertIn('NSString *account = F47IdentityValue(detail, @"accountID")', self.source)
        self.assertIn('NSString *comment = F47IdentityValue(detail, @"commentID")', self.source)
        self.assertIn('timeline[@"olderEpochEventsIncluded"] = @YES', self.source)
        self.assertIn('timeline[@"currentScopeInferred"] = @NO', self.source)
        self.assertIn('@"receiptScopes"', self.source)
        self.assertIn('@"eventScopes"', self.source)
        self.assertIn('@"identityConflicts"', self.source)
        self.assertIn('@"receiptPresent"', self.source)
        self.assertIn('timeline[@"recipientDeliveryProven"] = @NO', self.source)
        self.assertIn('@"auditEventIndex"', self.source)
        self.assertIn('@"auditEventID"', self.source)

    def test_malformed_lines_fail_closed_instead_of_silently_skipping(self):
        self.assertIn('full_audit_invalid_or_oversized_line', self.source)
        self.assertIn('full_audit_event_schema_invalid', self.source)
        self.assertIn('if (!success && error) *error = failure;', self.source)
        self.assertIn('[self blockWithError:failure writeFailure:NO]', self.source)
        self.assertIn('if (success && pending.length)', self.source)

    def test_compiles_with_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        subprocess.run([str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                        '-fobjc-arc', '-fblocks', '-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                        '-Wno-nullability-completeness', '-Wno-unguarded-availability-new',
                        str(ROOT / 'Sources/XCAFullAuditV47.m')],
                       check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
