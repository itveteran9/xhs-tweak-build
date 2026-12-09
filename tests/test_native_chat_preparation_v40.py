from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEOS = Path(os.environ.get("THEOS", "/home/root200301/theos"))
CLANG = THEOS / "toolchain/linux/iphone/bin/clang"
SDK = THEOS / "sdks/iPhoneOS16.5.sdk"


class NativeChatPreparationV40Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "native_chat.c"
            binary = Path(directory) / "native_chat"
            source.write_text('#include <assert.h>\n#include "XCANativeChatPreparationPolicyV36.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n', encoding="ascii")
            subprocess.run([compiler,"-std=c11","-Wall","-Wextra","-Werror","-I",str(ROOT / "Sources"),str(source),"-o",str(binary)],check=True,capture_output=True)
            subprocess.run([str(binary)],check=True,capture_output=True)

    def test_fetched_native_target_and_constructor_contract_required(self):
        self.run_c('''
            assert(XCAV40FetchedUserMayBuildChat(1,1,1,0,0,1,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(0,1,1,0,0,1,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,0,1,0,0,1,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,0,0,0,1,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,1,1,0,1,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,1,0,1,1,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,1,0,0,0,1,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,1,0,0,1,0,1));
            assert(!XCAV40FetchedUserMayBuildChat(1,1,1,0,0,1,1,0));
            assert(XCAV40FetchedUserMayBindChatID(1,1,1,1,1,1));
            assert(!XCAV40FetchedUserMayBindChatID(1,1,1,1,0,1));
            assert(!XCAV40FetchedUserMayBindChatID(1,1,1,1,1,0));
        ''')

    def test_callback_timeout_and_duplicate_complete_once(self):
        self.run_c('''
            int finished=0, completions=0;
            assert(!XCAV40PrepareMayFinish(finished,1,0,0,0));
            if (XCAV40PrepareMayFinish(finished,1,1,0,0)) { finished=1; completions++; }
            assert(!XCAV40PrepareMayFinish(finished,1,1,0,0));
            assert(!XCAV40PrepareMayFinish(finished,1,0,1,1));
            assert(completions==1);
            finished=0; completions=0;
            if (XCAV40PrepareMayFinish(finished,1,0,1,1)) { finished=1; completions++; }
            assert(!XCAV40PrepareMayFinish(finished,1,1,0,0));
            assert(completions==1);
            assert(XCAV40PrepareMayFinish(0,0,0,0,0));
        ''')

    def test_identity_binding_rejects_every_unverified_dependency(self):
        self.run_c('''
            int flags[6] = {1,1,1,1,1,1};
            for (int index=0; index<6; index++) {
                flags[index]=0;
                assert(!XCAV40FetchedUserMayBindChatID(flags[0],flags[1],flags[2],flags[3],flags[4],flags[5]));
                flags[index]=1;
            }
            assert(XCAV40FetchedUserMayBindChatID(flags[0],flags[1],flags[2],flags[3],flags[4],flags[5]));
        ''')
        source = (ROOT / "Sources/XCANativeChatPreparationV36.m").read_text(encoding="utf-8")
        build = source.split("- (id)chatFromFetchedUser:",1)[1]
        bind = 'objc_msgSend)(chat,NSSelectorFromString(@"setChat_id:"),nativeUserID)'
        update = 'objc_msgSend)(chat,NSSelectorFromString(@"updateWithUserModel:"),user)'
        self.assertLess(build.index("XCAV40FetchedUserMayBindChatID"),build.index(bind))
        self.assertLess(build.index(bind),build.index(update))
        self.assertIn("[nativeUserID isEqual:target]",build)
        self.assertIn("[nativeUserID isEqual:nativeUserIDAlias]",build)
        self.assertNotIn('NSSelectorFromString(@"setChat_id:"),target',build)

    def test_cache_hit_precedes_fetch_and_constructor_is_plugin_owned(self):
        source = (ROOT / "Sources/XCANativeChatPreparationV36.m").read_text(encoding="utf-8")
        prepare = source.split("- (void)prepareUserID:",1)[1].split("- (id)chatFromFetchedUser:",1)[0]
        self.assertLess(prepare.index("completion(chat,evidence.copy,nil)"),prepare.index('@"fetchUserInfoWithUserIds:completionBlock:"'))
        self.assertIn("void (^callback)(NSArray *,NSArray *,NSError *)",prepare)
        self.assertIn('NCPClass(value,@"XYPMMessageUserModel")',prepare)
        self.assertIn('NCPObject(value,@"userId")',prepare)
        self.assertIn("if (finished) return",prepare)
        self.assertIn("dispatch_async(dispatch_get_main_queue()",prepare)
        self.assertIn("10.0*NSEC_PER_SEC",prepare)
        build = source.split("- (id)chatFromFetchedUser:",1)[1]
        self.assertLess(build.index("[cls alloc]"),build.index('NSSelectorFromString(@"updateWithUserModel:")'))
        self.assertLess(build.index('NSSelectorFromString(@"updateWithUserModel:")'),build.index('NSSelectorFromString(@"setOwnerUserId:")'))
        self.assertIn('NCPObject(chat,@"userId")',build)
        self.assertIn("NCPChatValid(chat,target,account)",build)
        self.assertIn('@"nativeUserIDDerivedFromFetchedModel"] = @YES',build)
        self.assertIn('@"nativeChatIDSetterABIVerified"]',build)
        self.assertIn('@"nativeChatIDBoundFromFetchedUser"] = @YES',build)
        self.assertIn('NSSelectorFromString(@"setChat_id:")',build)
        self.assertIn('NCPObject(user,@"user_id")',build)
        self.assertIn('NCPObject(user,@"userId")',build)
        self.assertNotIn("setUserId:",source)
        self.assertNotIn("updateChatWithInsert:",source)
        self.assertNotIn("pushViewController",source)
        self.assertNotIn("sendActionsForControlEvents",source)

    def test_native_reader_errors_mismatches_and_context_changes_cannot_send(self):
        source = (ROOT / "Sources/XCANativeChatPreparationV36.m").read_text(encoding="utf-8")
        self.assertIn('if (error) { finish(nil',source)
        self.assertIn('@"native_user_info_callback_target_missing"',source)
        self.assertIn('@"native_user_info_callback_target_model_conflict"',source)
        self.assertIn('@"native_user_info_callback_timeout"',source)
        self.assertGreaterEqual(source.count("contextValidator() && NCPContext"),2)
        self.assertIn('@"nativeCacheInsertInvoked":@NO',source)
        self.assertIn('@"rawUserValuesRecorded":@NO',source)

    def test_actual_ios_arc_blocks_compile(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG),"-target","arm64-apple-ios12.0","-isysroot",str(SDK),"-fobjc-arc","-fblocks","-fsyntax-only","-Wall","-Wextra","-Werror","-Wno-nullability-completeness","-Wno-unguarded-availability-new",str(ROOT / "Sources/XCANativeChatPreparationV36.m")],check=True,capture_output=True,text=True)


if __name__ == "__main__":
    unittest.main()
