"""Verify the guard is wired into the production reader, not just its policy."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get('THEOS', '/home/root200301/theos'))
CLANG = THEOS / 'toolchain/linux/iphone/bin/clang'
SDK = THEOS / 'sdks/iPhoneOS16.5.sdk'


class ReaderIntegrationV47Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / 'Sources/XCAHeadlessReadV33.inc').read_text(encoding='utf-8')

    def function(self, signature, following):
        return self.source.split(signature + ' {', 1)[1].split(following, 1)[0]

    def run_c(self, body, helpers=''):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'reader.c'
            binary = Path(directory) / 'reader'
            source.write_text('#include <assert.h>\n#include "XCAHeadlessPolicyV33.h"\n'
                              '#include "XCAReadPacingPolicyV47.h"\n' + helpers + '\nint main(void) {\n' +
                              body + '\nreturn 0;\n}\n', encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I',
                            str(ROOT / 'Sources'), str(source), '-lm', '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_account_guard_blocks_forced_and_reset_reader_until_the_saved_deadline(self):
        self.run_c(r'''
            XCAReadPacingStateV47 persisted={.lastReadAt=100.0};
            /* Native binding reset can zero lastRead but cannot zero the guard. */
            for(unsigned int reset=0;reset<100;reset++) {
                double now=100.0+reset*0.099;
                assert(XCAH27ReadDue(1,1,1,0,0,1,0.0,now));
                assert(!XCAR47ReadAllowed(persisted,now));
            }
            assert(XCAH27ReadDue(1,1,1,0,0,1,0.0,110.0));
            assert(XCAR47ReadAllowed(persisted,110.0));
            assert(XCAR47SecurityFailure(&persisted,110.0,0));
            for(double now=111;now<170;now++) {
                assert(XCAH27ReadDue(1,1,1,0,1,1,0.0,now));
                assert(!XCAR47ReadAllowed(persisted,now));
            }
            assert(XCAR47ReadAllowed(persisted,170.0));
            assert(!XCAH27ReadDue(1,1,1,1,1,1,0.0,170.0));
        ''')
        tick = self.function('static void XCAH27Tick(void)', 'static void XCAHeadlessReadInitialProbeV33')
        self.assertLess(tick.index('stateForAccount:gRuntime.runAccountID'), tick.index('XCAH25OperationContext('))
        self.assertLess(tick.index('![guard[@"readAllowed"] boolValue]'), tick.index('XCAH25InvokeFresh(operation)'))
        invoke = self.function('static id XCAH25InvokeFresh(NSDictionary *operation)', 'static void XCAHeadlessReadPushTriggerV33')
        gate = invoke.index('markReadScheduledForAccount:operation[@"accountID"]')
        self.assertLess(gate, invoke.index('NSURLComponents *components'))
        self.assertLess(gate, invoke.index('@selector(xypm_data)'))
        blocked = invoke[gate:invoke.index('NSURLComponents *components')]
        self.assertIn('return nil;', blocked)
        self.assertNotIn('persistPagingState:', blocked)

    def test_security_error_owns_retry_and_cannot_fall_into_short_ordinary_retry(self):
        error = self.function('static void XCAH25ObserveError(NSDictionary *operation, id error)', 'static void XCAHeadlessReadPushTriggerV33')
        finish = self.function('static void XCAH25Finish(NSDictionary *operation)', 'static id XCAH25InvokeFresh')
        self.assertIn('[XCAReaderGuardV47 isSecurityError:error]', error)
        self.assertIn('recordSecurityError:error account:operation[@"accountID"]', error)
        self.assertIn('[@"readerRestrictionRecordedV47"] = @YES', error)
        self.assertIn('gH28ForceRead = NO', error)
        self.assertIn('gH28PostPushReads = 0', error)
        self.assertNotIn('XCAH31RetryOperation(', error)
        condition = re.search(r'if \((!\[live\[@"nextSeen"\] boolValue\].*?)\)\s*\n\s*XCAH31RetryOperation', finish)
        self.assertIsNotNone(condition)
        portable = condition.group(1).replace('[live[@"nextSeen"] boolValue]', 'nextSeen').replace('[live[@"readerRestrictionRecordedV47"] boolValue]', 'restricted')
        self.run_c('''
            for(int nextSeen=0;nextSeen<2;nextSeen++)
            for(int restricted=0;restricted<2;restricted++) {
                int ordinaryRetry=0;
                if (''' + portable + ''') ordinaryRetry++;
                assert(ordinaryRetry == (!nextSeen && !restricted));
            }
        ''')
        for writes in ('persistPagingState:', 'recordCommittedPageForAccount:', 'confirmedHeadMessageID"] =', 'nextStart"] ='):
            self.assertNotIn(writes, error + finish)

    def test_only_durably_accepted_page_clears_security_and_advances_frontier(self):
        response = self.function('static void XCAH25ObserveNext(NSDictionary *operation, id value)', 'static void XCAH25ObserveError')
        self.assertLess(response.index('observer(value, metadata.copy)'), response.index('XCAH31AdaptiveResponse(operation, value, verified)'))
        self.assertIn('if (adaptiveAccepted) [XCAReaderGuardV47.shared recordCommittedPageForAccount:', response)
        adaptive = self.function('static BOOL XCAH31AdaptiveResponse(NSDictionary *operation, id value, BOOL valid)', 'static NSString *XCAH25Screen')
        self.assertIn('hasCommittedOperation:operation[@"operationID"] forAccount:operation[@"accountID"]', adaptive)
        self.assertIn('if (!valid || !committed || malformed || responseTooLarge)', adaptive)
        reject = adaptive.split('if (!valid || !committed || malformed || responseTooLarge)', 1)[1].split('NSMutableDictionary *state =', 1)[0]
        self.assertIn('return NO;', reject)
        self.assertNotIn('XCAH31Persist(', reject)
        persist = self.function('static BOOL XCAH31Persist(NSMutableDictionary *state, NSDictionary *operation, NSString *reason)', 'static NSMutableDictionary *XCAH31State')
        self.assertLess(persist.index('persistPagingState:state.copy'), persist.index('gH31PagingState = state.copy'))
        self.assertIn('return NO;', persist[:persist.index('gH31PagingState = state.copy')])
        guard = (ROOT / 'Sources/XCAReaderGuardV47.m').read_text(encoding='utf-8')
        committed = guard.split('- (BOOL)recordCommittedPageForAccount:', 1)[1].split('- (BOOL)resumeAfterCooldownForAccount:', 1)[0]
        self.assertNotIn('row[@"lastReadAt"] =', committed)

    def test_push_and_foreground_resume_coalesce_to_one_pending_read(self):
        push = self.source.split('static void XCAHeadlessReadPushTriggerV33(NSDictionary *context, NSString *source) {', 1)[1].split('static void XCAH27Tick(void) {', 1)[0]
        restore = self.function('static void XCAH44RestoreReaderAndTick(BOOL readerBound, BOOL timerActive)', 'static void XCAHeadlessReadResumeV33')
        for flow in (push, restore):
            self.assertIn('gH28PostPushReads = 1;', flow)
            self.assertNotIn('gH28PostPushReads++', flow)
            self.assertNotIn('gH28PostPushReads = 3', flow)
        self.assertIn('gH25PendingPush = context;', push)
        self.assertIn('pendingPushCoalescedCount', push)
        self.assertRegex(self.source, r'postPushReadBurstLimit"\] = @1;')

    def test_same_run_reset_retains_totals_and_loads_saved_history_cursor(self):
        reset = self.function('static void XCAResetHeadlessReadV33(void)', 'static void XCAStopHeadlessReadV33')
        self.assertIn('[gH47CountersRunID isEqual:gRuntime.runID]', reset)
        self.assertIn('[gH47CountersAccount isEqual:gRuntime.runAccountID]', reset)
        self.assertIn('NSDictionary *previousCounts = preserveCounters ? gH25Counts.copy : nil', reset)
        self.assertIn('if (preserveCounters)', reset)
        self.assertIn('[gH25Counts addEntriesFromDictionary:previousCounts ?: @{}]', reset)
        self.assertIn('[gH40ReadDiagnostics addEntriesFromDictionary:previousDiagnostics ?: @{}]', reset)
        self.assertIn('pagingStateForAccount:gRuntime.runAccountID', reset)
        self.assertIn('gH30HistoryNextStart = gH30HistoryPending ? gH31PagingState[@"nextStart"] : nil', reset)
        for destructive in ('setMonitoringEnabled:', 'recordCommittedPageForAccount:', 'resumeAfterCooldownForAccount:', 'removePersistentDomainForName:'):
            self.assertNotIn(destructive, reset)

    def test_actual_native_error_callback_handles_duplicate_terminal_calls_once(self):
        invoke = self.function('static id XCAH25InvokeFresh(NSDictionary *operation)', 'static void XCAHeadlessReadPushTriggerV33')
        callback = invoke.split('void (^error)(NSError *) = ^(NSError *value) {', 1)[1].split('void (^completed)(void)', 1)[0]
        self.assertIn('__block BOOL nativeErrorHandledV47 = NO;', invoke)
        self.assertIn('dispatch_async(dispatch_get_main_queue(), ^{', callback)
        inner = re.search(r'dispatch_async\(dispatch_get_main_queue\(\), \^\{(.*?)\n\s*\}\);', callback, re.DOTALL)
        self.assertIsNotNone(inner)
        real_body = inner.group(1).replace('nativeErrorHandledV47', '(*handled)').replace('YES', '1')
        helpers = r'''
static int observedCount, finishedCount, recordedAccount;
static void XCAH25ObserveError(int originalAccount, int error) {
    assert(error == 461); observedCount++; recordedAccount=originalAccount;
}
static void XCAH25Finish(int originalAccount) { assert(originalAccount==11); finishedCount++; }
static void native_error_delivery(int operation,int value,int *handled) {
''' + real_body + '\n}\n'
        self.run_c(r'''
            int handled=0, currentAccount=22;
            /* Queued after the original reader/account has stopped. The
             * callback still carries account 11, never current account 22. */
            for(int callback=0;callback<100;callback++) native_error_delivery(11,461,&handled);
            assert(handled && observedCount==1 && finishedCount==1);
            assert(recordedAccount==11 && recordedAccount!=currentAccount);
        ''', helpers)

    def test_late_security_error_keeps_original_account_guard_before_current_scope_return(self):
        error = self.function('static void XCAH25ObserveError(NSDictionary *operation, id error)', 'static void XCAHeadlessReadPushTriggerV33')
        save = error.index('recordSecurityError:error account:operation[@"accountID"]')
        current_return = error.index('if (!XCAH25Current(operation)) return;')
        self.assertLess(save, current_return)
        self.assertNotIn('account:gRuntime.runAccountID', error)
        self.assertIn('diagnostic[@"originRunID"] = operation[@"runID"]', error)
        self.assertIn('diagnostic[@"lateAfterReaderStopV47"] = @(!current)', error)
        self.assertIn('if (current)', error[:current_return])
        self.assertGreater(error.index('gH25Counts[@"errorCount"]'), current_return)
        self.assertGreater(error.index('gH28ForceRead = NO'), current_return)
        self.run_c(r'''
            XCAReadPacingStateV47 stoppedAccount={.lastReadAt=100.0}, newAccount={0};
            assert(XCAR47SecurityFailure(&stoppedAccount,105.0,0));
            assert(stoppedAccount.nextSecurityRetryAt==165.0);
            assert(!XCAR47ReadAllowed(stoppedAccount,106.0));
            assert(XCAR47ReadAllowed(newAccount,106.0));
            assert(newAccount.securityFailureCount==0 && newAccount.nextSecurityRetryAt==0);
        ''')

    def test_actual_reset_scalars_keep_ordinary_and_history_backoff_for_same_scope(self):
        reset = self.function('static void XCAResetHeadlessReadV33(void)', 'static void XCAStopHeadlessReadV33')
        declarations, restoration = [], []
        fields = (
            ('NSUInteger', 'previousRetryFailures', 'gH31RetryFailures'),
            ('NSUInteger', 'previousHistoryRetryFailures', 'gH31HistoryRetryFailures'),
            ('NSTimeInterval', 'previousRetryAt', 'gH31RetryAt'),
            ('NSTimeInterval', 'previousHistoryRetryAt', 'gH31HistoryRetryAt'),
        )
        for ctype, previous, state in fields:
            declaration = re.search(r'\b' + ctype + ' ' + previous + r' = preserveCounters \? ' + state + r' : 0;', reset)
            self.assertIsNotNone(declaration)
            assignment = re.search(r'\b' + state + ' = ' + previous + ';', reset)
            self.assertIsNotNone(assignment)
            declarations.append(declaration.group(0))
            restoration.append(assignment.group(0))
        self.run_c(r'''
            typedef unsigned long NSUInteger;
            typedef double NSTimeInterval;
            for(int sameRun=0;sameRun<2;sameRun++)
            for(int sameAccount=0;sameAccount<2;sameAccount++) {
                int preserveCounters=sameRun && sameAccount;
                NSUInteger gH31RetryFailures=3,gH31HistoryRetryFailures=4;
                NSTimeInterval gH31RetryAt=120.0,gH31HistoryRetryAt=140.0;
        ''' + '\n'.join(declarations) + r'''
                /* Other volatile reader state can be rebuilt between saving
                 * and restoring these exact production scalar assignments. */
                gH31RetryFailures=gH31HistoryRetryFailures=0;
                gH31RetryAt=gH31HistoryRetryAt=0;
        ''' + '\n'.join(restoration) + r'''
                assert(gH31RetryFailures==(preserveCounters?3U:0U));
                assert(gH31HistoryRetryFailures==(preserveCounters?4U:0U));
                assert(gH31RetryAt==(preserveCounters?120.0:0.0));
                assert(gH31HistoryRetryAt==(preserveCounters?140.0:0.0));
            }
        ''')

    def test_preprocessed_production_keeps_both_guards_and_security_retry_suppression(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        result = subprocess.run([str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                                 '-fobjc-arc', '-fblocks', '-E', '-P', str(ROOT / 'Sources/XCARuntime.m')],
                                check=True, capture_output=True, text=True).stdout
        for invocation in ('[XCAReaderGuardV47.shared stateForAccount:gRuntime.runAccountID]',
                           '[XCAReaderGuardV47.shared markReadScheduledForAccount:operation[@"accountID"]]',
                           '[XCAReaderGuardV47.shared recordSecurityError:error account:operation[@"accountID"]',
                           'if (adaptiveAccepted) [XCAReaderGuardV47.shared recordCommittedPageForAccount:'):
            self.assertIn(invocation, result)
        self.assertIn('![live[@"readerRestrictionRecordedV47"] boolValue]', result)
        self.assertIn('gH28PostPushReads = 1;', result)


if __name__ == '__main__':
    unittest.main()
