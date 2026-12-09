from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FreshReaderDispatchV35Tests(unittest.TestCase):
    def test_fresh_reader_does_not_reject_arrivals_by_inflight_count(self):
        source = (ROOT / "Sources/XCAFreshFollowStateV33.m").read_text(encoding="utf-8")
        self.assertNotIn("fresh_follow_reader_busy", source)
        self.assertIsNone(re.search(r"(?:self\.)?operations\.count\s*(?:>=|>|==)", source))
        self.assertIn('@"concurrentReadLimitConfigured":@NO', source)
        self.assertIn('@"XCA_ARRIVAL_DISPATCH_V35"', source)


if __name__ == "__main__":
    unittest.main()
