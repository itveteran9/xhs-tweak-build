from pathlib import Path
import os
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[1]
THEOS=Path(os.environ.get("THEOS","/home/root200301/theos"))
CLANG=THEOS/"toolchain/linux/iphone/bin/clang"
SDK=THEOS/"sdks/iPhoneOS16.5.sdk"

class AutomationTestV40Tests(unittest.TestCase):
    def test_reader_keeps_durable_admission_and_exact_native_route(self):
        source=(ROOT/"Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        record=source.split("static void XCAH25Record(NSDictionary *operation",1)[1].split("static NSDictionary *XCAH25ResponsePayload",1)[0]
        self.assertLess(record.index("#if XCA_AUTOMATION_TEST_V40"),record.index("#if XCA_PRODUCTION_AUTOMATION"))
        self.assertIn("XCAH31AdaptiveResponse(operation, value, verified)",source)
        self.assertIn("hasCommittedOperation:",source)
        self.assertIn("persistPagingState:",source)
        self.assertIn("attachedRouter != dedicatedRouter",source)
        self.assertIn('@"subscribeNext:error:completed:", "@40@0:8@?16@?24@?32"',source)
        self.assertNotIn("target_bound_passive_capture_only",source)
        self.assertIn("BOOL screenUnavailable = NO",source)
        self.assertIn("BOOL pageAllowed = YES",source)

    def test_full_reader_and_task_results_bypass_legacy_count_and_compact_bounds(self):
        read=(ROOT/"Sources/XCAHeadlessReadV33.inc").read_text(encoding="utf-8")
        self.assertIn("gH40ReadFailureEvents >= 128",read)
        self.assertIn("gH40ReadEvents >= 160",read)
        self.assertIn('#if !XCA_FULL_COMMENT_AUDIT_V47',read)
        self.assertIn('@"automation_test_read_"',read)
        summary=read.split("static NSDictionary *XCAHeadlessReadDiagnosticsV33(void) {",1)[1].split("#endif",1)[0]
        self.assertIn('@"observerRegistered"',summary)
        self.assertIn('@"readiness"',summary)
        self.assertNotIn("XCADurableInbox",summary)
        store=(ROOT/"Sources/XCAStore.m").read_text(encoding="utf-8")
        self.assertIn("if(!XCAT40Kind(kind))return;",store)
        kinds=store.split("static BOOL XCAT40Kind",1)[1].split("static id XCAT40Project",1)[0]
        for kind in ("native_test_","verification_","automation_","message_ack_observed",
                     "inbox_comment_candidate", "comment_observed", "backend_adaptive_paging_state_v33",
                     "profile_follow_observed", "comment_card_send_observed"):
            self.assertIn(kind,kinds)
        self.assertIn('@"XHSAutomationTestV40"',store)
        self.assertIn('previousDirectory=@"XHSAutomationTestV40"',store)
        export=store.split("- (NSURL *)exportArchiveWithError:",1)[1].split("- (BOOL)importArchiveAtURL:",1)[0]
        self.assertIn('@"automation_v47_full"',export)
        self.assertIn('@"runtimeDiagnostics":runtimeDiagnostics',export)
        self.assertIn("XCAFullDetailV47(runtime[key])",export)
        self.assertIn('loadAllEventsWithError:&failure',export)
        self.assertIn('commentTimelinesForEvents:allEvents receipts:allReceipts',export)
        self.assertIn('@"automation"',export)

    def test_test_ui_retains_one_master_and_templates(self):
        ui=(ROOT/"Sources/XCAUI.m").read_text(encoding="utf-8")
        self.assertIn('setTitle:@"自动化 V48"',ui)
        self.assertIn('initWithTitle:@"导出执行日志"',ui)
        self.assertIn('cell.textLabel.text = @"自动执行总开关"',ui)
        self.assertIn('cell.textLabel.text = @"文字话术"',ui)
        self.assertNotIn("logButton",ui)

    def test_modules_compile_for_actual_ios(self):
        if not CLANG.is_file() or not SDK.is_dir():self.skipTest("Actual iOS SDK required")
        for name in ("XCARuntime.m","XCAStore.m","XCAUI.m"):
            result=subprocess.run([str(CLANG),"-target","arm64-apple-ios12.0","-isysroot",str(SDK),
                "-fobjc-arc","-fblocks","-fsyntax-only","-Wall","-Wextra","-Werror",
                "-Wno-unused-function","-Wno-unused-parameter","-Wno-deprecated-declarations",
                "-Wno-nullability-completeness","-Wno-unguarded-availability-new",str(ROOT/"Sources"/name)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
