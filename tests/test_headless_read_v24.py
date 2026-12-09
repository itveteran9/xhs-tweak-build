import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HeadlessReadV24Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {entry["name"]: entry for entry in json.load(handle)["classes"]}
        cls.source = (ROOT / "Sources" / "XCAHeadlessReadV24.inc").read_text(encoding="utf-8")

    def test_passive_hook_abis_match_metadata(self):
        hooks = re.findall(r'XCA_H24_INSTALL\(@"([^"]+)",\s*@"([^"]+)",\s*"([^"]+)"', self.source)
        self.assertEqual(len(hooks), 9)
        self.assertEqual(len({(c, s) for c, s, _ in hooks}), 9)
        for class_name, selector, expected in hooks:
            with self.subTest(class_name=class_name, selector=selector):
                methods = {m["selector"]: m["encoding"] for m in self.classes[class_name]["methods"]}
                self.assertEqual(methods[selector], expected)

    def test_init_hook_and_call_preserve_arc_init_ownership(self):
        self.assertRegex(self.source, r'XCAH24InitURLIMP\)\(id __attribute__\(\(ns_consumed\)\).*ns_returns_retained')
        self.assertRegex(self.source, r'XCAH24WSRInit\(id self __attribute__\(\(ns_consumed\)\).*ns_returns_retained')
        self.assertIn('((XCAH24InitURLIMP)objc_msgSend)([urlClass alloc]', self.source)

    def test_active_read_only_uses_fresh_clean_request_and_native_data(self):
        self.assertIn('request.HTTPMethod = @"GET"', self.source)
        self.assertIn('https://edith.xiaohongshu.com/api/sns/v3/message/you/mentions?size=20', self.source)
        self.assertIn('@"cleanBoundedReadQuery"', self.source)
        self.assertIn('objc_msgSend)(urlObject, @selector(data))', self.source)
        self.assertNotIn('NSURLSession.shared', self.source)
        self.assertNotIn('allHTTPHeaderFields', self.source)
        self.assertNotIn('setValue:forHTTPHeaderField:', self.source)
        self.assertNotIn('post:queries:', self.source)

    def test_native_callback_does_not_invent_http_status(self):
        self.assertIn('metadata[@"HTTPStatusObserved"] = @NO', self.source)
        self.assertIn('metadata[@"statusCode"] = @0', self.source)
        self.assertIn('metadata[@"nativeReadCallbackVerified"] = @YES', self.source)
        self.assertIn('metadata[@"requestedRoute"]', self.source)
        self.assertNotIn('statusCode"] = @200', self.source)
        self.assertIn('@"rawValueExported":@NO', self.source)

    def test_run_account_foreground_page_and_timeout_bounds(self):
        for term in ('UIApplicationStateActive', 'XCAH24RestrictedScreen(screen)', 'gH24Operations.count >= 4',
                     'native_probe_15s_timeout', 'gH24LiveOperations = [NSMutableDictionary dictionary]',
                     'gH24LiveOperations[operation[@"operationID"]] =', 'XCAH24ScopePop(previousScope)',
                     'if (!NSThread.isMainThread) return NO', 'gH24PendingPush = context'):
            self.assertIn(term, self.source)
        self.assertIn('if (!stillLive) return', self.source)
        self.assertNotIn('if (!activeDisposable) return', self.source)

    def test_real_invocations_drive_diagnostic_flags(self):
        self.assertIn('@"nativeRequestInvocationCount"', self.source)
        self.assertIn('@"nativeSubscriptionInvocationCount"', self.source)
        self.assertIn('out[@"activeReadInvoked"] = @([gH24Counts[@"nativeRequestInvocationCount"]', self.source)
        self.assertIn('@"successfulReadCount"', self.source)


if __name__ == "__main__":
    unittest.main()
