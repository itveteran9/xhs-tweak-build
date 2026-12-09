from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UpgradeV33Tests(unittest.TestCase):
    def test_production_master_does_not_inherit_analysis_arm_and_receipts_survive_upgrade(self):
        runtime = (ROOT / "Sources/XCARuntime.m").read_text(encoding="utf-8")
        queue = (ROOT / "Sources/XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        master = runtime.split('- (BOOL)nativeExecutionTestEnabled {',1)[1].split('- (BOOL)automationEnabled',1)[0]
        self.assertIn('boolForKey:XCAAutomationEnabledKey',master)
        self.assertNotIn("XCANativeExecutionTestEnabledV32",master)
        self.assertIn('if (enabled && !prior && XCADurableInboxV33.shared.monitoringEnabled',runtime)
        self.assertIn('objectForKey:@"XCANativeTestQueueJournalV32"', queue)
        self.assertIn('migrateLegacyQueue:legacyQueue verification:', queue)
        self.assertNotIn('forKey:@"XCANativeTestQueueJournalV33"', queue)

    def test_template_upgrade_imports_only_validated_templates(self):
        store = (ROOT / "Sources/XCAStore.m").read_text(encoding="utf-8")
        migration = store.split('NSURL *previous = [[support URLByAppendingPathComponent:previousDirectory', 1)[1].split("return self;", 1)[0]
        self.assertIn('<= XCAMaxStateBytes', migration)
        self.assertIn('[decoded isKindOfClass:NSDictionary.class]', migration)
        self.assertIn('XCANormalizeTemplates(old[@"templates"], nil)', migration)
        self.assertNotIn('self->_events =', migration)
        self.assertNotIn('self->_comments =', migration)


if __name__ == "__main__":
    unittest.main()
