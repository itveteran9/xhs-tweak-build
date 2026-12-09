"""Reader recovery and adjustable pacing preserve the reviewed execution core."""
from pathlib import Path
import hashlib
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

# Exact hashes are from delivered V46. V47 adds one diagnostic checkpoint.
# V48 permits only the specific timing bindings inverted below. All other
# queue, persistence, identity and stranger-account execution bytes stay exact.
V46_EXECUTION_HASHES = {
    'XCANativeTestQueueV33.m': 'e6d020fcfb0c7a4a8d39784712c4489949c5390270e8ca006760f8bfdce193de',
    'XCANativeTestQueueV33.h': '79976f5e30717fbc3864f8dc89bbfae4c08b22e167f9361555cf0613d6cd8f66',
    'XCASingleVerification.m': '9f2aa29452061dd7423b8b2f3a0d12ab6f1cc380f57926921d932a09167ff2b8',
    'XCASingleVerification.h': '3e34747fbb10d2a81d7dfac22a05b53360398a5f838e9e1d9d49d0ccfd8a58c0',
    'XCASerialWorkflowPolicyV44.h': 'f342448d4f15756847af55257cada370f825ec05e2174fcfc15235750f6a5dc7',
    'XCAWorkflowRecoveryPolicyV44.h': '38fbb1061237de6574c8cf9d82b035f529bcd1c35f392faf0b5e0f7bc4e0b305',
    'XCAActionSchedulerV41.m': '00c38cfbb3c84cf143cdc0311052a083bf5a725bdee00e41e53570c86d7f76a1',
    'XCAActionSchedulerPolicyV41.h': 'b6bfaf187fa9b9be5bcf33086a4cc7fa11a40586921b514c0c762ab97e5d1e90',
    'XCANativeChatPreparationV36.m': 'a0ed9b869858f30aeadf36e98503f40d670af672d5b6a9c3212445ad3aab8b97',
    'XCANativeChatPreparationPolicyV36.h': 'a357711acdfe063d870cb523236cbb4d73e1cde50e4ee25104bdfbf911fbe2f0',
    'XCAFollowRelationshipPolicyV46.h': '5c4f98d3c019307965c709247f9f32e495950ae15a2e62fd3642ccbb9f70a72c',
    'XCAFreshFollowPolicyV33.h': 'f1c662899d428104f82293d3e703dbe77e51ed2df3503d0d0d2ff9edd8294d78',
    'XCAFreshFollowStateV33.m': 'd064fc5d819e2840a3740997997f3713a76fa809ded177ff4d5d03c9261d77ec',
}


class ResumeReadingV47Tests(unittest.TestCase):
    def undo_reviewed_timing_edits_v48(self, filename, source):
        def undo(new, old, count=1):
            nonlocal source
            new, old = new.encode('utf-8'), old.encode('utf-8')
            self.assertEqual(source.count(new), count, f'{filename}: exact reviewed timing edit required')
            source = source.replace(new, old)

        if filename == 'XCANativeTestQueueV33.m':
            undo('#import "XCATimingSettingsV48.h"\n', '')
            undo('    NSTimeInterval _lastJobCooldownOriginUptimeV48;\n', '')
            undo('@"interJobDelaySeconds":@(XCATimingSettingsV48.shared.workflowIntervalSeconds)',
                 '@"interJobDelaySeconds":@1', 3)
            undo('        self->_lastJobCooldownOriginUptimeV48 = NSProcessInfo.processInfo.systemUptime;\n'
                 '        self->_nextJobNotBeforeUptime = XCASerialWorkflowAfterTerminalWithIntervalV48(\n'
                 '            self->_lastJobCooldownOriginUptimeV48,XCATimingSettingsV48.shared.workflowIntervalSeconds);',
                 '        self->_nextJobNotBeforeUptime = MAX(self->_nextJobNotBeforeUptime,\n'
                 '            XCASerialWorkflowAfterTerminalV44(NSProcessInfo.processInfo.systemUptime));')
            undo('        if ([job.status isEqual:@"running"]) {\n'
                 '            _lastJobCooldownOriginUptimeV48 = NSProcessInfo.processInfo.systemUptime;\n'
                 '            _nextJobNotBeforeUptime = XCASerialWorkflowAfterTerminalWithIntervalV48(\n'
                 '                _lastJobCooldownOriginUptimeV48,XCATimingSettingsV48.shared.workflowIntervalSeconds);\n'
                 '        }',
                 '        if ([job.status isEqual:@"running"]) _nextJobNotBeforeUptime = MAX(_nextJobNotBeforeUptime,\n'
                 '            XCASerialWorkflowAfterTerminalV44(NSProcessInfo.processInfo.systemUptime));')
            undo('- (void)timingSettingsChangedV48 {\n'
                 '    if (!NSThread.isMainThread) { dispatch_async(dispatch_get_main_queue(), ^{ [self timingSettingsChangedV48]; }); return; }\n'
                 '    if (_lastJobCooldownOriginUptimeV48 > 0) _nextJobNotBeforeUptime = XCASerialWorkflowAfterTerminalWithIntervalV48(\n'
                 '        _lastJobCooldownOriginUptimeV48,XCATimingSettingsV48.shared.workflowIntervalSeconds);\n'
                 '    if (_enabled) [self drain];\n'
                 '    [self publish];\n'
                 '}\n\n', '')
            for indent in ('        ', '    '):
                undo(indent + '_lastJobCooldownOriginUptimeV48 = NSProcessInfo.processInfo.systemUptime;\n' +
                     indent + '_nextJobNotBeforeUptime = XCASerialWorkflowAfterTerminalWithIntervalV48(\n' +
                     indent + '    _lastJobCooldownOriginUptimeV48,XCATimingSettingsV48.shared.workflowIntervalSeconds);',
                     indent + '_nextJobNotBeforeUptime = XCASerialWorkflowAfterTerminalV44(NSProcessInfo.processInfo.systemUptime);')
            undo('persisted_fifo_follow_card_text_then_configured_seconds_v48',
                 'persisted_fifo_follow_card_text_then_one_second')
        elif filename == 'XCANativeTestQueueV33.h':
            undo('- (void)timingSettingsChangedV48;\n', '')
        elif filename == 'XCASerialWorkflowPolicyV44.h':
            undo('#include "XCATimingPolicyV48.h"\n', '')
            undo('static inline double XCASerialWorkflowAfterTerminalWithIntervalV48(double monotonicNow, double interval) {\n'
                 '    return isfinite(monotonicNow) && monotonicNow >= 0.0 && XCATimingSecondsValidV48(interval) ?\n'
                 '        monotonicNow + interval : INFINITY;\n'
                 '}\n\n', '')
        return source

    def run_c(self, body):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        harness = ('#include <assert.h>\n#include "XCADurableInboxPolicyV33.h"\n'
                   '#include "XCABoundedNativeTestPolicyV33.h"\n'
                   '#include "XCASerialWorkflowPolicyV44.h"\n'
                   '#include "XCAFreshFollowPolicyV33.h"\n'
                   '#include "XCAReadPacingPolicyV47.h"\nint main(void) {\n' +
                   body + '\nreturn 0;\n}\n')
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'resume.c'
            binary = Path(directory) / 'resume'
            source.write_text(harness, encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I',
                            str(ROOT / 'Sources'), str(source), '-lm', '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_only_reviewed_timing_and_checkpoint_edits_differ_from_delivered_executor(self):
        for filename, expected in V46_EXECUTION_HASHES.items():
            with self.subTest(file=filename):
                original = (ROOT / 'Sources' / filename).read_bytes()
                original = self.undo_reviewed_timing_edits_v48(filename, original)
                if filename == 'XCANativeTestQueueV33.m':
                    marker = (rb'        // BEGIN V47 DIAGNOSTIC CHECKPOINT ONLY\r?\n'
                              rb'.*?        // END V47 DIAGNOSTIC CHECKPOINT ONLY\r?\n')
                    original, count = re.subn(marker, b'', original, flags=re.DOTALL)
                    self.assertEqual(count, 1, 'Only the reviewed checkpoint observer may differ from V46')
                self.assertEqual(hashlib.sha256(original).hexdigest(), expected)
        version = (ROOT / 'Sources/XCAVersion.h').read_text(encoding='utf-8')
        self.assertRegex(version, r'#define XCAAutomationSendIntervalV41 0\.0\b')
        self.assertRegex(version, r'#define XCAWorkflowIntervalV44 1\.0\b')

    def test_real_off_on_log_window_reproduces_historical_exclusion(self):
        # automation-20261009-101349-E4E55290.json:
        # epoch 3/start event 2 -> epoch 4/start event 19; restart event 27
        # kept epoch 4's cutoff. No personal IDs or raw comments are needed.
        old_cutoff, new_cutoff = 1791540767.3787951, 1791540800.949256
        self.run_c(f'''
            const double oldCutoff={old_cutoff:.7f}, newCutoff={new_cutoff:.7f};
            const double missedComment=1791540780.0, now=1791540830.0;
            assert(newCutoff-oldCutoff>33.57 && newCutoff-oldCutoff<33.58);
            assert(XCAD28Classify(1,missedComment,oldCutoff,now)==XCAD28PendingAnalysis);
            assert(XCAD28Classify(1,missedComment,newCutoff,now)==XCAD28Historical);
            assert(XCAV33NativeFreshCandidate(missedComment,oldCutoff,now,1,1,1,1,1,1));
            assert(!XCAV33NativeFreshCandidate(missedComment,newCutoff,now,1,1,1,1,1,1));
            assert(!XCAV33NativeFreshCandidate(newCutoff,newCutoff,now,1,1,1,1,1,1));
            assert(XCAV33NativeFreshCandidate(newCutoff+0.001,newCutoff,now,1,1,1,1,1,1));
            /* Resuming the same saved scope still admits the delayed comment. */
            for(int resume=0;resume<20;resume++) {{
                assert(XCAV33NativeFreshCandidate(missedComment,oldCutoff,now+resume,1,1,1,1,1,1));
                assert(XCAV33NativeMayRestore("queued",1,1,1,1));
            }}
            /* A reader fix must not authorize a different epoch or account. */
            assert(!XCAV33NativeMayRestore("queued",1,0,0,1));
            assert(!XCAV33NativeMayRestore("queued",0,1,1,1));
            assert(!XCAV33NativeMayRestore("card_submitted",1,1,1,1));
        ''')

    def test_one_second_serial_and_four_state_canonical_boundaries_are_unchanged(self):
        self.run_c(r'''
            double deadline=XCASerialWorkflowAfterTerminalV44(10.0);
            assert(deadline==11.0);
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,10.999,deadline));
            assert(XCASerialWorkflowMayStartV44(1,1,1,0,1,11.0,deadline));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,1,1,100.0,deadline));
            assert(XCAFreshFollowCandidateV33("target","target","fans",0,0)==XCAFreshFollowNoneV33);
            assert(XCAFreshFollowCandidateV33("target","target","both",0,0)==XCAFreshFollowFollowsV33);
            assert(XCAFreshFollowCandidateV33("target","target","none",0,0)==XCAFreshFollowNoneV33);
            assert(XCAFreshFollowCandidateV33("target","target","follows",0,0)==XCAFreshFollowFollowsV33);
            assert(XCAFreshFollowCandidateV33("target","wrong","both",0,0)==XCAFreshFollowUnknownV33);
        ''')

    def test_repeated_recovery_clicks_cannot_bypass_saved_cooldown(self):
        self.run_c(r'''
            XCAReadPacingStateV47 accountA={.lastReadAt=100.0};
            XCAReadPacingStateV47 accountB={0};
            assert(XCAR47RestrictedReadError("com.xingin.security.httperr",461,0));
            assert(XCAR47SecurityFailure(&accountA,101.0,0));
            assert(accountA.nextSecurityRetryAt==161.0);
            for(int click=0;click<100;click++) {
                assert(!XCAR47ResumeAllowed(accountA,101.0+click*0.5));
                assert(accountA.nextSecurityRetryAt==161.0 && accountA.securityFailureCount==1);
                assert(XCAR47ResumeAllowed(accountB,101.0+click*0.5));
            }
            assert(!XCAR47ResumeAllowed(accountA,160.999));
            assert(XCAR47ResumeAllowed(accountA,161.0));
            assert(XCAR47SecurityFailure(&accountA,162.0,0));
            assert(accountA.nextSecurityRetryAt==282.0);
            assert(!XCAR47ResumeAllowed(accountA,200.0));
            assert(XCAR47ResumeAllowed(accountA,282.0));
            accountA.requiresReview=1;
            assert(!XCAR47ResumeAllowed(accountA,1000.0));
            accountA.requiresReview=0;accountA.nextSecurityRetryAt=NAN;
            assert(!XCAR47ResumeAllowed(accountA,1000.0));
        ''')

    @staticmethod
    def method(source, signature):
        start = source.index(signature + ' {')
        following = re.search(r'\n[-+] \(', source[start + len(signature) + 2:])
        end = start + len(signature) + 2 + following.start() if following else len(source)
        return source[start:end]

    def assert_resume_contract(self, method):
        for guard in ('NSThread.isMainThread', 'self.automationEnabled', 'self.analyzing',
                      'UIApplicationStateActive', 'self.runAccountID.length',
                      '[self.runAccountID isEqual:XCAAccountID()]'):
            self.assertIn(guard, method)
        self.assertEqual(method.count('XCAHeadlessReadResumeV33();'), 1)
        gate = method.index('resumeAfterCooldownForAccount:self.runAccountID')
        wake = method.index('XCAHeadlessReadResumeV33();')
        self.assertLess(gate, wake)
        denied = method[gate:wake]
        self.assertIn('return NO;', denied)
        self.assertIn('remainingSeconds', denied)
        self.assertIn('persistenceBlocked', denied)
        for mutation in ('setMonitoringEnabled:', 'setAutomationEnabled:', 'startProductionV36:',
                         'stopProductionV36', 'beginAccount:', 'setBool:',
                         'resetForRun:', 'self.runID =', 'self.runStart =', 'self.runAccountID ='):
            self.assertNotIn(mutation, method)
        self.assertIn('@"cutoffPreserved":@YES', method)
        self.assertIn('@"securityCooldownBypassed":@NO', method)
        self.assertIn('@"executionQueueRetained":@YES', method)

    def test_resume_runtime_retains_scope_and_wakes_only_after_guard_accepts(self):
        source = (ROOT / 'Sources/XCAProductionRuntimeV36.inc').read_text(encoding='utf-8')
        resume = self.method(source, '- (BOOL)resumeCommentReadingV47:(NSError **)error')
        self.assert_resume_contract(resume)
        header = (ROOT / 'Sources/XCARuntime.h').read_text(encoding='utf-8')
        self.assertIn('- (BOOL)resumeCommentReadingV47:(NSError **)error;', header)
        status = self.method(source, '- (NSDictionary *)readingStatusV47')
        self.assertIn('diagnosticsForAccount:', status)
        self.assertIn('XCAHeadlessReadDiagnosticsV33()', status)
        self.assertNotIn('setMonitoringEnabled:', status)
        self.assertNotIn('XCAHeadlessReadResumeV33();', status)
        self.assertNotIn('startProductionV36:', status)
        guard = (ROOT / 'Sources/XCAReaderGuardV47.m').read_text(encoding='utf-8')
        guard_resume = self.method(guard, '- (BOOL)resumeAfterCooldownForAccount:(NSString *)account')
        self.assertIn('XCAR47ResumeAllowedWithIntervalV48(R47Policy(row)', guard_resume)
        self.assertLess(guard_resume.index('XCAR47ResumeAllowedWithIntervalV48'), guard_resume.index('persistRow:row'))
        for erased in ('row[@"securityFailureCount"] = @0', 'row[@"nextSecurityRetryAt"] = @0', 'removeObjectForKey:'):
            self.assertNotIn(erased, guard_resume)

    def test_ui_recovery_reports_real_error_without_toggling_master_switch(self):
        source = (ROOT / 'Sources/XCAUI.m').read_text(encoding='utf-8')
        start = source.index('if (indexPath.row == 3) {')
        action = source[start:source.index('- (void)masterChanged:', start)]
        self.assertEqual(action.count('resumeCommentReadingV47:&error'), 1)
        self.assertIn('error.localizedDescription', action)
        self.assertNotIn('setAutomationEnabled:', action)
        self.assertNotIn('masterChanged:', action)
        self.assertNotIn('setMonitoringEnabled:', action)
        self.assertIn('@"恢复评论读取"', source)

    def test_actual_ios_preprocessed_production_contains_same_resume_contract(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        command = [str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                   '-fobjc-arc', '-fblocks', '-E', '-P', str(ROOT / 'Sources/XCARuntime.m')]
        preprocessed = subprocess.run(command, check=True, capture_output=True, text=True).stdout
        method = self.method(preprocessed, '- (BOOL)resumeCommentReadingV47:(NSError **)error')
        # Objective-C YES macros become __objc_yes in the compiler's output.
        self.assert_resume_contract(method.replace('__objc_yes', 'YES').replace('__objc_no', 'NO'))


if __name__ == '__main__':
    unittest.main()
