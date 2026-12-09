from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class UpgradeV34Tests(unittest.TestCase):
    def test_version_upgrade_preserves_execution_and_inbox_state(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        store = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        version = (ROOT / "Sources/XCAVersion.h").read_text(encoding="utf-8")
        self.assertIn('#define XCAPluginVersion @"V48"', version)
        self.assertIn('#define XCA_PLUGIN_VERSION "V48"', version)
        self.assertIn('@"queueVersion":XCAPluginVersion', queue)
        master = runtime.split('- (BOOL)nativeExecutionTestEnabled {',1)[1].split('- (BOOL)automationEnabled',1)[0]
        self.assertIn('boolForKey:XCAAutomationEnabledKey',master)
        self.assertIn('XCAAutomationTestEnabledV40',version)
        self.assertNotIn("XCANativeExecutionTestEnabledV32",master)
        self.assertIn('objectForKey:@"XCANativeTestQueueJournalV32"', queue)
        self.assertIn('migrateLegacyQueue:legacyQueue verification:', queue)
        self.assertNotIn('forKey:@"XCANativeTestQueueJournalV34"', queue)
        self.assertIn('URLByAppendingPathComponent:@"XHSRequestComparisonAnalysisV33" isDirectory:YES', store)


if __name__ == "__main__":
    unittest.main()
