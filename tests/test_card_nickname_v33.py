from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CardNicknameV33Tests(unittest.TestCase):
    def run_c(self, body):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("C compiler required")
        harness = '#include <assert.h>\n#include "XCACardNicknamePolicyV33.h"\nint main(void) {\n' + body + '\nreturn 0;\n}\n'
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "nickname.c"
            binary = Path(directory) / "nickname"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_raw_nickname_has_priority_without_native_lookup(self):
        self.run_c('''
            assert(XCACardNicknameSelectV33(12, 20, 1, 1) == XCACardNicknameRawV33);
            assert(XCACardNicknameSelectV33(12, 0, 1, 0) == XCACardNicknameRawV33);
        ''')

    def test_v32_missing_nickname_resolves_same_user_chat(self):
        self.run_c('''
            assert(XCACardNicknameSelectV33(0, 12, 1, 1) == XCACardNicknameVerifiedChatV33);
            assert(XCACardNicknameSelectV33(257, 12, 1, 1) == XCACardNicknameVerifiedChatV33);
        ''')

    def test_wrong_user_or_wrong_owner_cannot_supply_nickname(self):
        self.run_c('''
            assert(XCACardNicknameSelectV33(0, 12, 1, 0) == XCACardNicknameMissingV33);
            assert(XCACardNicknameSelectV33(12, 12, 0, 1) == XCACardNicknameMissingV33);
            assert(XCACardNicknameSelectV33(0, 12, 0, 1) == XCACardNicknameMissingV33);
        ''')

    def test_no_empty_or_overlong_nickname_is_silently_accepted(self):
        self.run_c('''
            assert(XCACardNicknameSelectV33(0, 0, 1, 1) == XCACardNicknameMissingV33);
            assert(XCACardNicknameSelectV33(0, 257, 1, 1) == XCACardNicknameMissingV33);
            assert(XCACardNicknameSelectV33(256, 0, 1, 0) == XCACardNicknameRawV33);
            assert(XCACardNicknameSelectV33(0, 256, 1, 1) == XCACardNicknameVerifiedChatV33);
        ''')

    def test_native_getter_and_persistence_keep_identity_guards(self):
        source = (ROOT / "Sources" / "XCANativeTestQueueV33.m").read_text(encoding="utf-8")
        self.assertIn('[self rawMatches:candidate raw:raw reason:reason]', source)
        self.assertIn('verifiedChatForUser:candidate[@"userID"] account:_context[@"accountID"]', source)
        self.assertIn('XCAV33Object(nicknameChat, @"nickname")', source)
        self.assertIn('XCAV33Object(nicknameChat, @"ownerUserId")', source)
        self.assertIn('@"nicknameValueRecorded":@NO', source)
        self.assertIn('@"rawUserFieldTypes":fieldTypes.copy', source)
        self.assertIn('@"XCANativeTestQueueJournalV32"', source)
        self.assertNotIn('@"XCANativeTestQueueJournalV33"', source)
        self.assertNotIn('user[@"name"]', source)
        self.assertNotIn('user[@"nickName"]', source)


if __name__ == "__main__":
    unittest.main()
