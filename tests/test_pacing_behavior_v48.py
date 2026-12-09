"""Changing the pacing must preserve intake checkpoints and serial workflows."""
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


class PacingBehaviorV48Tests(unittest.TestCase):
    def run_c(self, body, helpers=''):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'pacing.c'
            binary = Path(directory) / 'pacing'
            source.write_text('#include <assert.h>\n#include "XCAHeadlessPolicyV33.h"\n'
                              '#include "XCAReadPacingPolicyV47.h"\n'
                              '#include "XCASerialWorkflowPolicyV44.h"\n' + helpers +
                              '\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I',
                            str(ROOT / 'Sources'), str(source), '-lm', '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_custom_read_boundaries_apply_to_idle_push_and_history(self):
        self.run_c(r'''
            const double seconds[]={1,5,10,300};
            for(unsigned int choice=0;choice<sizeof(seconds)/sizeof(seconds[0]);choice++) {
                double interval=seconds[choice], origin=1000.0;
                XCAReadPacingStateV47 state={.lastReadAt=origin};
                for(int baseline=0;baseline<2;baseline++) for(int pending=0;pending<2;pending++) {
                    assert(!XCAH27ReadDueWithIntervalsV48(1,1,1,0,baseline,pending,
                        origin,origin+interval-0.001,interval,interval));
                    assert(XCAH27ReadDueWithIntervalsV48(1,1,1,0,baseline,pending,
                        origin,origin+interval,interval,interval));
                    assert(!XCAH27ReadDueWithIntervalsV48(1,1,1,1,baseline,pending,
                        origin,origin+interval+1000,interval,interval));
                }
                assert(!XCAR47ReadAllowedWithIntervalV48(state,origin+interval-0.001,interval));
                assert(XCAR47ReadAllowedWithIntervalV48(state,origin+interval,interval));
                assert(XCAR47RemainingWithIntervalV48(state,origin,interval)==interval);
                assert(!XCAH27ReadDueWithIntervalsV48(0,1,1,0,1,1,origin,origin+1000,interval,interval));
                assert(!XCAH27ReadDueWithIntervalsV48(1,0,1,0,1,1,origin,origin+1000,interval,interval));
            }
            /* Legacy callers still receive their documented V47 defaults. */
            XCAReadPacingStateV47 old={.lastReadAt=100.0};
            assert(!XCAR47ReadAllowed(old,109.999) && XCAR47ReadAllowed(old,110));
            assert(!XCAH27ReadDue(1,1,1,0,1,0,100,129.999));
            assert(XCAH27ReadDue(1,1,1,0,1,0,100,130));
            assert(XCASerialWorkflowAfterTerminalV44(100)==101);
        ''')

    def test_invalid_seconds_fail_closed_in_every_policy(self):
        self.run_c(r'''
            const double invalid[]={0,-1,0.999,1.5,300.001,301,NAN,INFINITY,-INFINITY};
            XCAReadPacingStateV47 state={.lastReadAt=100.0};
            for(unsigned int i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
                double value=invalid[i];
                assert(!XCATimingSecondsValidV48(value));
                assert(!XCAR47ReadAllowedWithIntervalV48(state,1000,value));
                assert(!XCAR47ResumeAllowedWithIntervalV48(state,1000,value));
                assert(XCAR47RemainingWithIntervalV48(state,1000,value)==-1);
                assert(!XCAH27ReadDueWithIntervalsV48(1,1,1,0,1,1,100,1000,value,10));
                assert(!XCAH27ReadDueWithIntervalsV48(1,1,1,0,1,0,100,1000,10,value));
                assert(isinf(XCASerialWorkflowAfterTerminalWithIntervalV48(100,value)));
            }
            assert(isinf(XCASerialWorkflowAfterTerminalWithIntervalV48(NAN,1)));
            assert(isinf(XCASerialWorkflowAfterTerminalWithIntervalV48(-1,1)));
        ''')

    def test_shorter_settings_and_recovery_never_shorten_security_cooldown(self):
        self.run_c(r'''
            XCAReadPacingStateV47 state={.lastReadAt=1000};
            assert(XCAR47SecurityFailure(&state,1001,0));
            assert(state.nextSecurityRetryAt==1061);
            for(int second=1001;second<1061;second++) for(int interval=1;interval<=300;interval++) {
                assert(!XCAR47ReadAllowedWithIntervalV48(state,second,interval));
                assert(!XCAR47ResumeAllowedWithIntervalV48(state,second,interval));
                assert(state.nextSecurityRetryAt==1061 && state.securityFailureCount==1);
            }
            assert(XCAR47ReadAllowedWithIntervalV48(state,1061,1));
            assert(!XCAR47ReadAllowedWithIntervalV48(state,1061,300));
            assert(XCAR47ReadAllowedWithIntervalV48(state,1300,300));
            state.requiresReview=1;
            assert(!XCAR47ReadAllowedWithIntervalV48(state,10000,1));
            assert(!XCAR47ResumeAllowedWithIntervalV48(state,10000,1));
            state.requiresReview=0;state.persistenceBlocked=1;
            assert(!XCAR47ReadAllowedWithIntervalV48(state,10000,1));
        ''')

    def test_ten_comments_remain_whole_chains_for_every_selected_gap(self):
        self.run_c(r'''
            const double intervals[]={1,5,10,300};
            for(unsigned int choice=0;choice<sizeof(intervals)/sizeof(intervals[0]);choice++) {
                double interval=intervals[choice], now=100, deadline=0;
                int completed=0, active=0, actions[30], cursor=0;
                for(int comment=0;comment<10;comment++) {
                    assert(XCASerialWorkflowMayStartV44(1,1,1,active,1,now,deadline));
                    active++;
                    for(int stage=1;stage<=3;stage++) {
                        assert(!XCASerialWorkflowMayStartV44(1,1,1,active,1,now+1000,deadline));
                        actions[cursor++]=comment*10+stage;
                        now+=stage==2?3.0:0.125;
                    }
                    active--;completed++;
                    deadline=XCASerialWorkflowAfterTerminalWithIntervalV48(now,interval);
                    assert(!XCASerialWorkflowMayStartV44(1,1,1,active,1,deadline-0.001,deadline));
                    now=deadline;
                }
                assert(completed==10 && active==0 && cursor==30);
                for(int i=0;i<30;i++) assert(actions[i]==(i/3)*10+i%3+1);
            }
        ''')

    def test_actual_reader_uses_selected_seconds_for_both_poll_and_minimum(self):
        reader = (ROOT / 'Sources/XCAHeadlessReadV33.inc').read_text(encoding='utf-8')
        tick = reader.split('static void XCAH27Tick(void) {', 1)[1].split('static void XCAHeadlessReadInitialProbeV33', 1)[0]
        self.assertIn('double readInterval = XCATimingSettingsV48.shared.readIntervalSeconds;', tick)
        self.assertRegex(tick, re.compile(r'XCAH27ReadDueWithIntervalsV48\(.*?now, readInterval, readInterval\)', re.DOTALL))
        self.assertNotIn('XCAH27ReadDue(', tick)
        guard = (ROOT / 'Sources/XCAReaderGuardV47.m').read_text(encoding='utf-8')
        for method, next_method, policy in (
            ('- (NSDictionary *)stateForAccount:', '- (BOOL)markReadScheduledForAccount:', 'XCAR47ReadAllowedWithIntervalV48'),
            ('- (BOOL)markReadScheduledForAccount:', '- (BOOL)recordSecurityError:', 'XCAR47ReadAllowedWithIntervalV48'),
            ('- (BOOL)resumeAfterCooldownForAccount:', '- (NSDictionary *)diagnosticsForAccount:', 'XCAR47ResumeAllowedWithIntervalV48'),
        ):
            fragment = guard.split(method, 1)[1].split(next_method, 1)[0]
            self.assertIn(policy, fragment)
            self.assertIn('XCATimingSettingsV48.shared.readIntervalSeconds', fragment)

    def test_pending_queue_change_uses_original_finish_origin_without_restarting_wait(self):
        queue = (ROOT / 'Sources/XCANativeTestQueueV33.m').read_text(encoding='utf-8')
        changed = queue.split('- (void)timingSettingsChangedV48 {', 1)[1].split('- (void)drain {', 1)[0]
        assignment = re.search(r'if \(_lastJobCooldownOriginUptimeV48 > 0\) _nextJobNotBeforeUptime = '
                               r'XCASerialWorkflowAfterTerminalWithIntervalV48\(\s*'
                               r'_lastJobCooldownOriginUptimeV48,XCATimingSettingsV48.shared.workflowIntervalSeconds\);', changed)
        self.assertIsNotNone(assignment)
        portable = assignment.group(0).replace('XCATimingSettingsV48.shared.workflowIntervalSeconds', 'selectedSeconds')
        self.assertNotIn('NSProcessInfo', changed)
        self.assertNotIn('_lastJobCooldownOriginUptimeV48 =', changed)
        self.assertIn('if (_enabled) [self drain];', changed)
        for destructive in ('[self stop]', 'removeAllObjects', 'restoreQueuedJobs', 'resetForRun:', '_active =', '_context ='):
            self.assertNotIn(destructive, changed)
        self.run_c(r'''
            double _lastJobCooldownOriginUptimeV48=100;
            double _nextJobNotBeforeUptime=110, selectedSeconds=5;
        ''' + portable + r'''
            assert(_nextJobNotBeforeUptime==105);
            assert(XCASerialWorkflowMayStartV44(1,1,1,0,1,107,_nextJobNotBeforeUptime));
            assert(!XCASerialWorkflowMayStartV44(1,1,1,1,1,107,_nextJobNotBeforeUptime));
            selectedSeconds=300;
        ''' + portable + r'''
            assert(_nextJobNotBeforeUptime==400);
            assert(!XCASerialWorkflowMayStartV44(1,1,1,0,1,107,_nextJobNotBeforeUptime));
            for(int save=0;save<100;save++) {
        ''' + portable + r'''
                assert(_nextJobNotBeforeUptime==400 && _lastJobCooldownOriginUptimeV48==100);
            }
            _lastJobCooldownOriginUptimeV48=0;_nextJobNotBeforeUptime=0;selectedSeconds=1;
        ''' + portable + r'''
            assert(_nextJobNotBeforeUptime==0);
        ''')

    def test_all_terminal_paths_bind_new_gap_without_changing_whole_chain_gate(self):
        queue = (ROOT / 'Sources/XCANativeTestQueueV33.m').read_text(encoding='utf-8')
        for signature, following in (
            ('- (BOOL)startWithContext:', '- (void)stop {'),
            ('- (void)detachPendingJobsV44:(NSString *)reason {', '- (void)setTemplates:'),
            ('- (void)poll {', '- (void)compactTerminalJobs {'),
            ('- (void)finishPreflight:(XCAV33NativeJob *)job reason:(NSString *)reason {', '- (void)preflightAndStart:'),
        ):
            fragment = queue.split(signature, 1)[1].split(following, 1)[0]
            self.assertIn('_lastJobCooldownOriginUptimeV48 = NSProcessInfo.processInfo.systemUptime;', fragment)
            self.assertIn('XCASerialWorkflowAfterTerminalWithIntervalV48(', fragment)
            self.assertIn('XCATimingSettingsV48.shared.workflowIntervalSeconds', fragment)
            self.assertNotIn('XCASerialWorkflowAfterTerminalV44(', fragment)
        drain = queue.split('- (void)drain {', 1)[1].split('- (void)schedulePoll', 1)[0]
        self.assertIn('job.queuedIntentPersisted, _active', drain)
        self.assertIn('[self preflightAndStart:job];\n        break;', drain)
        gate = drain.split('if (!XCASerialWorkflowMayStartV44(', 1)[1].split(')) break;', 1)[0]
        self.assertNotIn('workflowIntervalSeconds', gate)
        runtime = (ROOT / 'Sources/XCAProductionRuntimeV36.inc').read_text(encoding='utf-8')
        changed = runtime.split('- (void)timingSettingsChangedV48 {', 1)[1].split('- (BOOL)resumeCommentReadingV47:', 1)[0]
        self.assertIn('[XCANativeTestQueueV33.shared timingSettingsChangedV48]', changed)
        for preserve in ('@"cutoffPreserved":@YES', '@"executionQueueRetained":@YES', '@"securityCooldownBypassed":@NO'):
            self.assertIn(preserve, changed)
        for reset in ('startProductionV36:', 'stopProductionV36', 'setAutomationEnabled:', 'XCAHeadlessReadResumeV33', 'self.runStart ='):
            self.assertNotIn(reset, changed)

    def test_preprocessed_production_uses_the_same_read_and_queue_settings(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        command = [str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                   '-fobjc-arc', '-fblocks', '-E', '-P']
        reader = subprocess.run(command + [str(ROOT / 'Sources/XCARuntime.m')],
                                check=True, capture_output=True, text=True).stdout
        self.assertTrue('now, readInterval, readInterval)' in reader, 'Preprocessed reader must use the selected interval for idle and forced reads')
        queue = subprocess.run(command + [str(ROOT / 'Sources/XCANativeTestQueueV33.m')],
                               check=True, capture_output=True, text=True).stdout
        self.assertTrue('XCASerialWorkflowAfterTerminalWithIntervalV48' in queue, 'Preprocessed queue must use the selected terminal gap')
        self.assertTrue('XCATimingSettingsV48.shared.workflowIntervalSeconds' in queue, 'Preprocessed queue must bind to persisted settings')
        self.assertTrue('timingSettingsChangedV48' in reader, 'Production runtime must apply setting changes to the queue')


if __name__ == '__main__':
    unittest.main()
