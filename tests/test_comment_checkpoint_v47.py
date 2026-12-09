"""Checkpoint logging observes existing journal writes without changing sends."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / 'Sources/XCANativeTestQueueV33.m'
THEOS = Path(os.environ.get('THEOS', '/home/root200301/theos'))
CLANG = THEOS / 'toolchain/linux/iphone/bin/clang'
SDK = THEOS / 'sdks/iPhoneOS16.5.sdk'


class CommentCheckpointV47Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = QUEUE.read_text(encoding='utf-8')
        cls.persist = cls.source.split('- (BOOL)persistVerification:(XCASingleVerification *)verification phase:(NSString *)phase result:(NSString *)result {', 1)[1].split('- (void)restoreQueuedJobs', 1)[0]
        cls.observer = cls.source.split('// BEGIN V47 DIAGNOSTIC CHECKPOINT ONLY', 1)[1].split('// END V47 DIAGNOSTIC CHECKPOINT ONLY', 1)[0]

    def test_every_existing_verifier_checkpoint_is_recorded_after_its_write_result(self):
        self.assertEqual(self.persist.count('[self persistJob:job phase:phase result:result]'), 1)
        self.assertLess(self.persist.index('BOOL saved = [self persistJob:'), self.persist.index('automation_comment_checkpoint_v47'))
        self.assertLess(self.persist.index('if (!saved) _journalBlocked = YES;'), self.persist.index('automation_comment_checkpoint_v47'))
        self.assertLess(self.persist.index('automation_comment_checkpoint_v47'), self.persist.index('return saved;'))
        for field in ('journalPhase', 'journalResult', 'persisted', 'verification'):
            self.assertIn('@"' + field + '"', self.observer)
        self.assertIn('@"persisted":@(saved)', self.observer)
        self.assertIn('@"verification":job.latest ?: @{}', self.observer)
        self.assertIn('job:job', self.observer)
        self.assertNotIn('if (saved)', self.observer)
        self.assertIn('@try {', self.observer)
        self.assertIn('@catch (__unused NSException *exception)', self.observer)

    def test_observer_does_not_reenter_persistence_or_invoke_mutations(self):
        for forbidden in ('persistJob:', 'saveEntry:', 'writeJournal:', 'drain', 'startFollow',
                          'submitPhase:', 'scheduleAccount:', 'followWithId:', 'sendTextMessage',
                          'observeAckMessage:', 'resetForRun:', 'return ', '_journalBlocked ='):
            self.assertNotIn(forbidden, self.observer)
        self.assertIn('@"checkpointObservationOnly":@YES', self.observer)
        self.assertIn('@"mutationInvokedByCheckpoint":@NO', self.observer)
        for raw in ('job.raw', 'job.text', 'rawCardRow', 'messageText'):
            self.assertNotIn(raw, self.observer)
        emit = self.source.split('- (void)emit:(NSString *)kind job:(XCAV33NativeJob *)job extra:(NSDictionary *)extra {', 1)[1].split('- (BOOL)validContext:', 1)[0]
        for identity in ('accountID', 'runID', 'enableEpoch', 'jobKey', 'sequence', 'commentID', 'noteID', 'userID'):
            self.assertIn('@"' + identity + '"', emit)

    def test_saved_and_failed_writes_keep_the_original_result_and_journal_block(self):
        # Execute the real scalar order around the observer. The separate byte
        # hash test permits only the reviewed V48 timing bindings and this observer.
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        fragment = self.persist[self.persist.index('BOOL saved = [self persistJob:'):self.persist.index('return saved;') + len('return saved;')]
        fragment = fragment.replace('BOOL', 'int').replace('[self persistJob:job phase:phase result:result]', 'persist_once(phase,result)')
        fragment = re.sub(r'\s*// BEGIN V47 DIAGNOSTIC CHECKPOINT ONLY.*?// END V47 DIAGNOSTIC CHECKPOINT ONLY\s*',
                          '\n        emit_once(phase,result,saved);\n        ', fragment, flags=re.DOTALL)
        fragment = fragment.replace('YES', '1')
        harness = r'''
#include <assert.h>
static int saves, events, desired, _journalBlocked, captured;
static int persist_once(int phase,int result) { assert(phase>0);assert(result>0);saves++;return desired; }
static void emit_once(int phase,int result,int persisted) {
    assert(phase>0);assert(result>0);events++;captured=persisted;
}
static int write_checkpoint(int phase,int result) {
''' + fragment + r'''
}
int main(void) {
    for(int phase=1;phase<=10;phase++) for(int saved=0;saved<=1;saved++) {
        saves=events=_journalBlocked=0;captured=-1;desired=saved;
        assert(write_checkpoint(phase,123)==saved);
        assert(saves==1 && events==1 && captured==saved);
        assert(_journalBlocked==!saved);
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'checkpoint.c'
            binary = Path(directory) / 'checkpoint'
            source.write_text(harness, encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_actual_ios_compile_and_preprocessed_production_observer(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        base = [str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK), '-fobjc-arc', '-fblocks']
        subprocess.run(base + ['-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                              '-Wno-nullability-completeness', '-Wno-unguarded-availability-new', str(QUEUE)],
                       check=True, capture_output=True, text=True)
        result = subprocess.run(base + ['-E', '-P', str(QUEUE)], check=True, capture_output=True, text=True).stdout
        method = result.split('- (BOOL)persistVerification:(XCASingleVerification *)verification phase:(NSString *)phase result:(NSString *)result {', 1)[1].split('- (void)restoreQueuedJobs', 1)[0]
        self.assertEqual(method.count('automation_comment_checkpoint_v47'), 1)
        self.assertIn('@"persisted":@(saved)', method)
        self.assertIn('@"journalPhase":phase', method)
        self.assertIn('@catch', method)
        self.assertLess(method.index('persistJob:job'), method.index('automation_comment_checkpoint_v47'))


if __name__ == '__main__':
    unittest.main()
