"""Independent V44 review regressions; compiled policies run on a host C compiler.

These checks do not claim to execute the iOS private API or prove device delivery.
The setter regression covers a crash found during independent source review.
"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def compile_and_run(testcase, body):
    compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not compiler:
        testcase.skipTest("Host C compiler unavailable; run in the supplied Linux/WSL test environment")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "review.c"
        binary = Path(tmp) / ("review.exe" if os.name == "nt" else "review")
        source.write_text(body, encoding="ascii")
        subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-I", str(ROOT / "Sources"), str(source), "-lm", "-o", str(binary)],
                       check=True, capture_output=True, text=True)
        subprocess.run([str(binary)], check=True, capture_output=True, text=True)


class VerifierV44IndependentReview(unittest.TestCase):
    def test_followed_comment_still_requires_all_other_admission_conditions(self):
        compile_and_run(self, r'''
#include <assert.h>
#include "XCASingleVerificationPolicyV44.h"
int main(void) {
    XCASingleOfferInput v = {0};
    v.active=v.sameRun=v.sameAccount=v.fresh=v.ownRoot=v.identityComplete=true;
    v.chatVerified=v.cardVerified=v.textPresent=v.abiVerified=true;
    v.accountID="111111111111111111111111";
    v.userID="222222222222222222222222";
    v.followState=XCASingleFollowAlready;
    assert(XCASingleDecideOfferV44(v)==XCASingleOfferReady);
    v.followState=XCASingleFollowNone;
    assert(XCASingleDecideOfferV44(v)==XCASingleOfferReady);
    v.followState=XCASingleFollowUnknown;
    assert(XCASingleDecideOfferV44(v)==XCASingleOfferBlocked);
    v.followState=XCASingleFollowAlready;
    bool *guards[]={&v.active,&v.sameRun,&v.sameAccount,&v.fresh,&v.ownRoot,&v.identityComplete};
    for(unsigned i=0;i<sizeof(guards)/sizeof(*guards);i++) {
        *guards[i]=false; assert(XCASingleDecideOfferV44(v)==XCASingleOfferInvalid); *guards[i]=true;
    }
    bool *dependencies[]={&v.chatVerified,&v.cardVerified,&v.textPresent,&v.abiVerified};
    for(unsigned i=0;i<sizeof(dependencies)/sizeof(*dependencies);i++) {
        *dependencies[i]=false; assert(XCASingleDecideOfferV44(v)==XCASingleOfferBlocked); *dependencies[i]=true;
    }
    v.journaled=true; assert(XCASingleDecideOfferV44(v)==XCASingleOfferJournaled); v.journaled=false;
    v.consumed=true; assert(XCASingleDecideOfferV44(v)==XCASingleOfferConsumed); v.consumed=false;
    v.userID=v.accountID; assert(XCASingleDecideOfferV44(v)==XCASingleOfferInvalid);
    v.userID="invalid"; assert(XCASingleDecideOfferV44(v)==XCASingleOfferInvalid);
    return 0;
}
''')

    def test_recovery_does_not_repeat_confirmed_card_or_unknown_send(self):
        compile_and_run(self, r'''
#include <assert.h>
#include "XCAWorkflowRecoveryPolicyV44.h"
int main(void) {
    const char *phases[]={"queued","claimed","follow_intent","follow_confirmed",
        "card_intent","card_submitted","card_ack_confirmed","text_intent","text_submitted",
        "text_ack_confirmed","suspended","terminal",NULL};
    /* Exhaust every phase against all 1024 combinations of mutation evidence. */
    for(unsigned p=0;p<sizeof(phases)/sizeof(*phases);p++) {
        for(unsigned flags=0;flags<1024;flags++) {
            XCARecoveryInputV44 v={0};
            v.phase=phases[p];v.payloadComplete=true;
            v.followConfirmed=(flags&1)!=0;v.followAttempted=(flags&2)!=0;
            v.cardIntent=(flags&4)!=0;v.cardAttempted=(flags&8)!=0;
            v.cardSubmitted=(flags&16)!=0;v.cardVerified=(flags&32)!=0;
            v.textIntent=(flags&64)!=0;v.textAttempted=(flags&128)!=0;
            v.textSubmitted=(flags&256)!=0;v.textVerified=(flags&512)!=0;
            XCARecoveryDecisionV44 r=XCAWorkflowRecoveryV44(v);
            bool complete=v.followConfirmed&&v.cardVerified&&v.textVerified;
            bool uncertainText=v.textIntent||v.textAttempted||v.textSubmitted||v.textVerified||
                XCARecoveryPhaseV44(v.phase,"text_intent")||XCARecoveryPhaseV44(v.phase,"text_submitted");
            bool uncertainCard=v.cardIntent||v.cardAttempted||v.cardSubmitted||v.cardVerified||
                XCARecoveryPhaseV44(v.phase,"card_intent")||XCARecoveryPhaseV44(v.phase,"card_submitted");
            if(complete) assert(r==XCARecoveryCompleteV44);
            else if(uncertainText) assert(r==XCARecoveryNeedsReviewV44);
            else if(v.followConfirmed&&v.cardVerified) assert(r==XCARecoveryTextV44);
            else if(uncertainCard) assert(r==XCARecoveryNeedsReviewV44);
            if(r==XCARecoveryTextV44) assert(v.followConfirmed&&v.cardVerified&&!uncertainText);
            if(r==XCARecoveryCardV44) assert(v.followConfirmed&&!uncertainText&&!uncertainCard);
            if(r==XCARecoveryStartV44) assert(!v.followAttempted&&!v.followConfirmed&&!uncertainText&&!uncertainCard);
            v.payloadComplete=false;
            assert(XCAWorkflowRecoveryV44(v)==(complete?XCARecoveryCompleteV44:XCARecoveryNeedsReviewV44));
        }
    }
    return 0;
}
''')

    def test_recovery_verified_card_preserves_old_intent_evidence(self):
        compile_and_run(self, r'''
#include <assert.h>
#include "XCAWorkflowRecoveryPolicyV44.h"
int main(void) {
    XCARecoveryInputV44 v={0};
    v.payloadComplete=true;v.followConfirmed=true;
    v.phase="card_ack_confirmed";v.cardIntent=true;v.cardAttempted=true;v.cardSubmitted=true;v.cardVerified=true;
    assert(XCAWorkflowRecoveryV44(v)==XCARecoveryTextV44);
    v.phase="suspended";assert(XCAWorkflowRecoveryV44(v)==XCARecoveryTextV44);
    v.textIntent=true;assert(XCAWorkflowRecoveryV44(v)==XCARecoveryNeedsReviewV44);
    v.textIntent=false;v.phase="text_intent";assert(XCAWorkflowRecoveryV44(v)==XCARecoveryNeedsReviewV44);
    v.phase="text_ack_confirmed";v.textVerified=true;assert(XCAWorkflowRecoveryV44(v)==XCARecoveryCompleteV44);
    return 0;
}
''')

    def test_uuid_account_and_target_are_all_required_for_ack(self):
        compile_and_run(self, r'''
#include <assert.h>
#include "XCASingleVerificationPolicyV19.h"
int main(void) {
    assert(XCASingleAckMatches(true,"card-1","card-1","account-a","account-a","target-b","target-b"));
    assert(!XCASingleAckMatches(true,"card-1","card-2","account-a","account-a","target-b","target-b"));
    assert(!XCASingleAckMatches(true,"card-1","card-1","account-a","account-c","target-b","target-b"));
    assert(!XCASingleAckMatches(true,"card-1","card-1","account-a","account-a","target-b","target-c"));
    assert(!XCASingleAckMatches(false,"card-1","card-1","account-a","account-a","target-b","target-b"));
    assert(!XCASingleAckMatches(true,"","","account-a","account-a","target-b","target-b"));
    assert(!XCASingleAckSuccessful(true,true,false,false));
    assert(!XCASingleAckSuccessful(true,true,true,true));
    assert(!XCASingleAckSuccessful(true,false,false,true));
    assert(XCASingleAckSuccessful(true,true,false,true));
    return 0;
}
''')

    def test_resume_setter_does_not_recursively_send_itself(self):
        source = (ROOT / "Sources/XCASingleVerification.m").read_text(encoding="utf-8")
        setter = source.split("- (void)setResumeCheckpointV44:", 1)[1].split("\n}", 1)[0]
        self.assertIsNone(re.search(r"self\s*\.\s*resumeCheckpointV44\s*=", setter),
                          "Using the same property's setter here recurses during every reset/start")
        self.assertIn("_resumeCheckpointV44", setter)


if __name__ == "__main__":
    unittest.main()
