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


class InboxCompactionV36Tests(unittest.TestCase):
    def test_pending_and_unresolved_records_never_disappear_without_durable_owner(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if not compiler:
            self.skipTest("Host C compiler required")
        harness = '''#include <assert.h>
#include "XCAInboxCompactionPolicyV36.h"
int main(void) {
    assert(XCAI36CompactionMayRemove("pending_analysis",1,1,0,1));
    assert(!XCAI36CompactionMayRemove("pending_analysis",1,1,0,0));
    const char *resolved[] = {"historical", "baseline_known", "structure_excluded"};
    for (int i = 0; i < 3; i++) {
        assert(XCAI36CompactionMayRemove(resolved[i],1,1,0,0));
        assert(!XCAI36CompactionMayRemove(resolved[i],0,1,0,1));
        assert(!XCAI36CompactionMayRemove(resolved[i],1,0,0,1));
        assert(!XCAI36CompactionMayRemove(resolved[i],1,1,1,1));
    }
    assert(!XCAI36CompactionMayRemove("identity_unresolved",1,1,0,1));
    assert(!XCAI36CompactionMayRemove("freshness_unresolved",1,1,0,1));
    assert(!XCAI36CompactionMayRemove("pending_analysis",1,0,0,1));
    assert(!XCAI36CompactionMayRemove("pending_analysis",1,1,1,1));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "compaction.c"
            binary = Path(directory) / "compaction"
            source.write_text(harness, encoding="ascii")
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I",
                            str(ROOT / "Sources"), str(source), "-o", str(binary)],
                           check=True, capture_output=True)
            subprocess.run([str(binary)], check=True, capture_output=True)

    def test_real_compaction_requires_identity_checkpoint_and_explicit_receipt_keys(self):
        source = (ROOT / "Sources/XCADurableInboxV33.m").read_text(encoding="utf-8")
        method = source.split("- (BOOL)compactLedgerKeys:", 1)[1].split("- (NSDictionary *)snapshot", 1)[0]
        self.assertIn("[acknowledged containsObject:key]", method)
        self.assertIn("XCAD36ResolvedIdentity(record, account)", method)
        self.assertIn("XCAD36CheckpointSaved(entry, record)", method)
        self.assertIn("XCAD36ProtectedRecord(record, window, paging)", method)
        self.assertIn("saved = [self writeState:candidate error:&failure]", method)
        self.assertNotIn("self->_state = candidate", method)
        self.assertNotIn("XCAExecutionLedger", method)
        identity = source.split("static BOOL XCAD36ResolvedIdentity", 1)[1].split("static BOOL XCAD36CheckpointSaved", 1)[0]
        for required in ("interactionID", "commentID", "noteID", "userID", "ownerID", "parentCommentIDCandidate",
                         "referenceFieldPresenceVerified", "timestampSecondsCandidate", "diagnosticOnly"):
            self.assertIn(required, identity)
        protected = source.split("static BOOL XCAD36ProtectedRecord", 1)[1].split("@implementation XCADurableInboxV33", 1)[0]
        for field in ("confirmedHeadMessageID", "targetBoundaryMessageID", "headMessageID", "nextStart",
                      "unresolvedBoundaryMessageID"):
            self.assertIn(field, protected)

    def test_inbox_compiles_against_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest("Theos compiler and iOS SDK required")
        subprocess.run([str(CLANG), "-target", "arm64-apple-ios12.0", "-isysroot", str(SDK),
                        "-fobjc-arc", "-fblocks", "-fsyntax-only", "-Wall", "-Wextra",
                        "-Wno-unused-parameter", "-Wno-deprecated-declarations", "-Wno-nullability-completeness",
                        "-Wno-unguarded-availability-new", str(ROOT / "Sources/XCADurableInboxV33.m")],
                       check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
