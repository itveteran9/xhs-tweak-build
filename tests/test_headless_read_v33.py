import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HeadlessReadV33Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "objc_metadata.json").open(encoding="utf-8") as handle:
            cls.classes = {entry["name"]: entry for entry in json.load(handle)["classes"]}
        cls.source = (ROOT / "Sources" / "XCAHeadlessReadV33.inc").read_text(encoding="utf-8")

    def test_passive_hook_abis_match_metadata(self):
        hooks = re.findall(r'XCA_H25_INSTALL\(@"([^"]+)",\s*@"([^"]+)",\s*"([^"]+)"', self.source)
        self.assertEqual(len(hooks), 10)
        self.assertEqual(len({(c, s) for c, s, _ in hooks}), 10)
        for class_name, selector, expected in hooks:
            with self.subTest(class_name=class_name, selector=selector):
                methods = {m["selector"]: m["encoding"] for m in self.classes[class_name]["methods"]}
                self.assertEqual(methods[selector], expected)

    def test_init_hook_and_call_preserve_arc_init_ownership(self):
        self.assertRegex(self.source, r'XCAH25InitURLIMP\)\(id __attribute__\(\(ns_consumed\)\).*ns_returns_retained')
        self.assertRegex(self.source, r'XCAH25WSRInit\(id self __attribute__\(\(ns_consumed\)\).*ns_returns_retained')

    def test_active_read_only_uses_fresh_clean_request_and_native_data(self):
        self.assertIn('request.HTTPMethod = @"GET"', self.source)
        self.assertIn('https://edith.xiaohongshu.com', self.source)
        self.assertIn('/api/sns/v3/message/you/mentions', self.source)
        self.assertIn('NSURLQueryItem queryItemWithName:@"size"', self.source)
        self.assertIn('@"cleanBoundedReadQuery"', self.source)
        self.assertIn('objc_msgSend)(urlObject, @selector(xypm_data))', self.source)
        self.assertIn('objc_msgSend)(dedicatedRouter,@selector(buildURLWithURLRequest:),request)', self.source)
        self.assertIn('attachedRouter != dedicatedRouter', self.source)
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
        helper = (ROOT / "Sources" / "XCAMentionsResponseV33.h").read_text(encoding="utf-8")
        self.assertIn('@"rawValueExported":@NO', helper)

    def test_run_account_foreground_page_and_timeout_bounds(self):
        for term in ('UIApplicationStateActive', 'XCAH25RestrictedScreen(screen)', 'XCAH27BudgetAvailable(gH25Operations.count',
                     'native_probe_15s_timeout', 'gH25LiveOperations = [NSMutableDictionary dictionary]',
                     'gH25LiveOperations[operation[@"operationID"]] =', 'XCAH25ScopePop(previousScope)',
                     'if (!NSThread.isMainThread) return NO', 'gH25PendingPush = context'):
            self.assertIn(term, self.source)
        self.assertIn('if (!stillLive) return', self.source)
        self.assertNotIn('if (!activeDisposable) return', self.source)
        self.assertIn('!XCAH25Scenario() || !gRuntime.runID.length', self.source)
        self.assertIn('[gH27PollTimer invalidate]; gH27PollTimer = nil', self.source)

    def test_real_invocations_drive_diagnostic_flags(self):
        self.assertIn('@"nativeRequestInvocationCount"', self.source)
        self.assertIn('@"nativeSubscriptionInvocationCount"', self.source)
        self.assertIn('out[@"activeReadInvoked"] = @([gH25Counts[@"nativeRequestInvocationCount"]', self.source)
        self.assertIn('@"successfulReadCount"', self.source)

    def test_shared_router_class_methods_have_exact_abi(self):
        router = self.classes['_TtC10XYAPIRoute16XYAPIEdithRouter']
        methods = {item['selector']: item['encoding'] for item in router['class_methods']}
        self.assertEqual(methods['shared'], '@16@0:8')
        self.assertEqual(methods['configurationHost'], '@16@0:8')
        builder = {item['selector']: item['encoding'] for item in self.classes['WorldSnakeRouter']['methods']}
        self.assertEqual(builder['buildURLWithURLRequest:'], '@24@0:8@16')


if __name__ == "__main__":
    unittest.main()
