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


class TimingSettingsV48Tests(unittest.TestCase):
    def test_actual_shared_validation_rejects_nonintegers_and_unsafe_values(self):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        source_text = '''#include <assert.h>
#include <float.h>
#include "XCATimingPolicyV48.h"
int main(void) {
    for (int seconds = 1; seconds <= 300; seconds++)
        assert(XCATimingSecondsValidV48(seconds));
    double invalid[] = {0, -1, 301, 1.5, 299.999, NAN, INFINITY, -INFINITY, DBL_MAX};
    for (unsigned i = 0; i < sizeof(invalid)/sizeof(invalid[0]); i++)
        assert(!XCATimingSecondsValidV48(invalid[i]));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'timing.c'
            binary = Path(directory) / 'timing'
            source.write_text(source_text, encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I',
                            str(ROOT / 'Sources'), str(source), '-lm', '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_defaults_load_with_invalid_value_diagnostics_without_touching_comment_state(self):
        source = (ROOT / 'Sources/XCATimingSettingsV48.m').read_text(encoding='utf-8')
        self.assertIn('XCATimingSettingsV48', source)
        self.assertIn('CFBooleanGetTypeID()', source)
        self.assertIn('XCATimingSecondsValidV48([value doubleValue])', source)
        self.assertIn('[read doubleValue] : 10.0', source)
        self.assertIn('[workflow doubleValue] : 1.0', source)
        self.assertIn('@"invalidStoredFields"', source)
        for forbidden in ('XCARuntime', 'XCADurableInbox', 'epoch', 'cutoff', 'setMonitoringEnabled',
                          'XCAHeadlessRead', 'XCANativeTestQueue'):
            self.assertNotIn(forbidden, source)

    def test_save_failure_restores_persisted_value_and_only_success_publishes_new_values(self):
        source = (ROOT / 'Sources/XCATimingSettingsV48.m').read_text(encoding='utf-8')
        save = source.split('- (BOOL)saveSeconds:', 1)[1].split('- (NSDictionary *)diagnostics', 1)[0]
        self.assertIn('!NSThread.isMainThread', save)
        self.assertIn('XCATimingSecondsValidV48(seconds)', save)
        self.assertIn('@synchronized(self)', save)
        rollback = save.split('if (![self.defaults synchronize]) {', 1)[1].split('changed =', 1)[0]
        self.assertIn('setObject:previous forKey:XCATimingDefaultsKeyV48', rollback)
        self.assertIn('removeObjectForKey:XCATimingDefaultsKeyV48', rollback)
        self.assertIn('if (error) *error =', rollback)
        self.assertIn('return NO;', rollback)
        self.assertNotIn('savedReadSeconds =', rollback)
        self.assertNotIn('savedWorkflowSeconds =', rollback)
        self.assertNotIn('postNotificationName:', rollback)
        self.assertLess(save.index('return NO;', save.index('if (![self.defaults synchronize])')),
                        save.index('self.savedReadSeconds = read'))
        self.assertLess(save.index('self.savedWorkflowSeconds = workflow'), save.index('postNotificationName:'))
        self.assertIn('@"previousReadIntervalSeconds"', save)
        self.assertIn('@"previousWorkflowIntervalSeconds"', save)

    def test_panel_wires_both_settings_numeric_editor_and_failed_save_feedback(self):
        source = (ROOT / 'Sources/XCAUI.m').read_text(encoding='utf-8')
        panel = source.split('@implementation XCAPanelController', 1)[1].split('@interface XCAUI ()', 1)[0]
        self.assertIn('return 6;', panel)
        self.assertIn('name:XCATimingSettingsDidChangeV48Notification', panel)
        self.assertIn('stepper.minimumValue = 1; stepper.maximumValue = 300; stepper.stepValue = 1;', panel)
        self.assertIn('indexPath.row == 4 || indexPath.row == 5', panel)
        self.assertIn('UIKeyboardTypeNumberPad', panel)
        self.assertIn('characterSetWithCharactersInString:@"0123456789"', panel)
        self.assertIn('text.length > 3', panel)
        self.assertIn('actionWithTitle:@"取消"', panel)
        self.assertIn('actionWithTitle:@"保存"', panel)
        self.assertIn('setReadIntervalSeconds:seconds error:&error', panel)
        self.assertIn('setWorkflowIntervalSeconds:seconds error:&error', panel)
        self.assertIn('if (!saved) [XCAUI.shared showNotice:error.localizedDescription', panel)
        self.assertIn('stepper.value = forRead ? XCATimingSettingsV48.shared.readIntervalSeconds', panel)
        self.assertNotIn('最短间隔 10 秒', panel)
        self.assertNotIn('本条结束后等 1 秒', panel)
        timing = panel.split('- (BOOL)saveTimingSeconds:', 1)[1].split('- (void)masterChanged:', 1)[0]
        self.assertNotIn('setAutomationEnabled:', timing)
        self.assertNotIn('resumeCommentReadingV47:', timing)

    def test_settings_and_panel_compile_against_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        for filename in ('XCATimingSettingsV48.m', 'XCAUI.m'):
            subprocess.run([str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                            '-fobjc-arc', '-fblocks', '-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                            '-Wno-unused-parameter', '-Wno-deprecated-declarations',
                            '-Wno-nullability-completeness', '-Wno-unguarded-availability-new',
                            str(ROOT / 'Sources' / filename)],
                           check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
