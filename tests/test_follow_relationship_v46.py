from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/follow_relationship_v46.json'
THEOS = Path(os.environ.get('THEOS', '/home/root200301/theos'))
CLANG = THEOS / 'toolchain/linux/iphone/bin/clang'
SDK = THEOS / 'sdks/iPhoneOS16.5.sdk'


class FollowRelationshipV46Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(FIXTURE.read_text(encoding='utf-8'))['cases']

    def run_c(self, body):
        compiler = shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not compiler:
            self.skipTest('Host C compiler required')
        harness = ('#include <assert.h>\n#include <string.h>\n'
                   '#include "XCAFreshFollowPolicyV33.h"\n'
                   '#include "XCAWorkflowRecoveryPolicyV44.h"\n'
                   'int main(void) {\n' + body + '\nreturn 0;\n}\n')
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'relationships.c'
            binary = Path(directory) / 'relationships'
            source.write_text(harness, encoding='ascii')
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I',
                            str(ROOT / 'Sources'), str(source), '-o', str(binary)],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True, capture_output=True, text=True)

    def test_four_states_keep_original_canonical_api_and_reject_unknown_values(self):
        self.run_c(r'''
            const char *states[]={"none","fans","follows","both"};
            for(unsigned int i=0;i<4;i++) {
                assert(XCAFollowRelationKnownV46(states[i]));
                assert(XCAFollowRelationNeedsFollowV46(states[i])==(i<2));
                assert(XCAFollowRelationAlreadyFollowingV46(states[i])==(i>=2));
                assert(strcmp(XCAFollowRelationCanonicalV46(states[i]),i<2?"none":"follows")==0);
                assert(XCAFreshFollowCandidateV33("target","target",states[i],0,0)==
                    (i<2?XCAFreshFollowNoneV33:XCAFreshFollowFollowsV33));
            }
            const char *unknowns[]={NULL,"","Fans","BOTH","fans "," both","followed","friend","mutual","1","0"};
            for(unsigned int i=0;i<sizeof(unknowns)/sizeof(unknowns[0]);i++) {
                assert(!XCAFollowRelationKnownV46(unknowns[i]));
                assert(!XCAFollowRelationNeedsFollowV46(unknowns[i]));
                assert(!XCAFollowRelationAlreadyFollowingV46(unknowns[i]));
                assert(strcmp(XCAFollowRelationCanonicalV46(unknowns[i]),"")==0);
                assert(XCAFreshFollowCandidateV33("target","target",unknowns[i],0,0)==XCAFreshFollowUnknownV33);
            }
        ''')

    def test_identity_conflict_error_and_signal_completion_guards_still_apply(self):
        self.run_c(r'''
            const char *states[]={"none","fans","follows","both"};
            for(unsigned int i=0;i<4;i++) {
                assert(XCAFreshFollowCandidateV33("target","other",states[i],0,0)==XCAFreshFollowUnknownV33);
                assert(XCAFreshFollowCandidateV33("target","target",states[i],1,0)==XCAFreshFollowUnknownV33);
                assert(XCAFreshFollowCandidateV33("target","target",states[i],0,1)==XCAFreshFollowUnknownV33);
                assert(XCAFreshFollowCandidateV33("target","",states[i],0,0)==XCAFreshFollowUnknownV33);
                XCAFreshFollowValueV33 v=XCAFreshFollowCandidateV33("target","target",states[i],0,0);
                assert(!XCAFreshFollowMayResolveV33(0,1,0,v));
                assert(!XCAFreshFollowMayResolveV33(1,0,0,v));
                assert(!XCAFreshFollowMayResolveV33(1,1,1,v));
                assert(XCAFreshFollowMayResolveV33(1,1,0,v));
            }
            assert(XCAFreshFollowMergeV33(XCAFreshFollowNoneV33,XCAFreshFollowFollowsV33)==XCAFreshFollowConflictV33);
            assert(!XCAFreshFollowMayResolveV33(1,1,0,XCAFreshFollowConflictV33));
            /* A valid follow relation cannot make an uncertain message safe to resend. */
            XCARecoveryInputV44 receipt={.phase="card_intent",.payloadComplete=1,.followConfirmed=1,.cardIntent=1};
            assert(XCAFollowRelationAlreadyFollowingV46("both"));
            assert(XCAWorkflowRecoveryV44(receipt)==XCARecoveryNeedsReviewV44);
            receipt.phase="card_ack_confirmed";receipt.cardVerified=1;
            assert(XCAWorkflowRecoveryV44(receipt)==XCARecoveryTextV44);
            receipt.phase="text_submitted";receipt.textSubmitted=1;
            assert(XCAWorkflowRecoveryV44(receipt)==XCARecoveryNeedsReviewV44);
        ''')

    def test_two_real_traces_establish_fans_false_then_both_next_and_completed(self):
        self.assertEqual({c['sourceEventCount'] for c in self.cases}, {138, 136})
        body = []
        for case in self.cases:
            self.assertTrue(case['identitiesAnonymized'])
            self.assertEqual(len(case['sourceSHA256']), 64)
            before = [r for r in case['reads'] if not r['followObservedAtRequest']]
            after = [r for r in case['reads'] if r['followObservedAtRequest']]
            profile = case['profileBefore'][0]
            call = case['followCalls'][0]
            next_event = next(e for e in case['followCallbacks'] if e['callbackKind'] == 'next')
            completed = next(e for e in case['followCallbacks'] if e['callbackKind'] == 'completed')
            self.assertFalse(any(e['callbackKind'] == 'error' for e in case['followCallbacks']))
            self.assertEqual(profile['rawState'], 'fans')
            self.assertIs(profile['isFollowed'], False)
            self.assertIs(profile['isFollowedKnown'], True)
            self.assertEqual(profile['isFollowedABI'], 'B16@0:8')
            self.assertEqual(next_event['rawState'], 'both')
            self.assertEqual(next_event['callID'], completed['callID'])
            self.assertEqual(next_event['subscriptionID'], completed['subscriptionID'])
            for item in [profile, call, next_event, completed, *before, *after]:
                self.assertEqual(item['accountID'], call['accountID'])
                self.assertEqual(item['runID'], call['runID'])
                self.assertEqual(item['userID'], call['userID'])
            self.assertLess(before[-1]['responseAt'], call['at'])
            self.assertLess(call['at'], next_event['callbackAt'])
            self.assertLess(next_event['callbackAt'], completed['callbackAt'])
            self.assertLess(completed['callbackAt'], after[0]['requestAt'])
            self.assertTrue(any(e.get('isFollowed') is True or e.get('followed') is True for e in case['stateChanges']))
            for read in [*before, *after]:
                self.assertTrue(read['identityMatched'])
                self.assertFalse(read['identityConflict'])
                self.assertFalse(read['stateConflict'])
                self.assertFalse(read['schemaRejected'])
                self.assertTrue(read['nativeRouteVerified'])
                self.assertTrue(read['nativeRouteUserBound'])
                self.assertFalse(read['cacheUsed'])
            for read in before:
                body.append(f'assert(XCAFollowRelationNeedsFollowV46({json.dumps(read["rawState"])}));')
            for read in after:
                body.append(f'assert(XCAFollowRelationAlreadyFollowingV46({json.dumps(read["rawState"])}));')
            body.append(f'assert(XCAFollowRelationAlreadyFollowingV46({json.dumps(next_event["rawState"])}));')
        self.run_c('\n'.join(body))

    def test_first_chat_has_no_cache_and_both_messages_have_matching_native_success(self):
        case = next(c for c in self.cases if c['case'] == 'first_chat_fan_followback')
        first = case['reads'][0]
        self.assertEqual(first['cacheClass'], 'nil')
        self.assertFalse(first['cacheIdentityBound'])
        self.assertEqual(first['rawState'], 'fans')
        acked = {a['operation']: a for a in case['messageAcks']}
        sent = {s['operation']: s for s in case['messageSubmissions']}
        self.assertEqual(set(acked), {'comment_card', 'text'})
        for operation, ack in acked.items():
            self.assertEqual(ack['operationID'], sent[operation]['operationID'])
            self.assertTrue(set(ack['messageKeys']) & set(sent[operation]['messageKeys']))
            self.assertEqual(ack['senderID'], ack['accountID'])
            self.assertEqual(ack['receiverID'], ack['userID'])
            self.assertTrue(ack['matchedOperation'])
            self.assertTrue(ack['success'])
            self.assertEqual(ack['classification'], 'native_success')
            self.assertFalse(ack['errorPresent'])
            self.assertTrue(ack['serverMessageIDPresent'])
            self.assertFalse(ack['recipientDeliveryConfirmed'])
        self.assertLess(acked['comment_card']['at'], acked['text']['at'])

    def test_stale_fans_cache_does_not_override_fresh_both_and_raw_diagnostics_survive(self):
        disagreed = [r for c in self.cases for r in c['reads'] if r['cacheRawState'] == 'fans' and r['rawState'] == 'both']
        self.assertTrue(disagreed)
        self.run_c(r'''
            const char *cached="fans", *fresh="both";
            assert(XCAFollowRelationNeedsFollowV46(cached));
            assert(XCAFreshFollowCandidateV33("target","target",fresh,0,0)==XCAFreshFollowFollowsV33);
        ''')
        source = (ROOT / 'Sources/XCAFreshFollowStateV33.m').read_text(encoding='utf-8')
        inspect = source.split('static XCAFreshFollowValueV33 FFInspect', 1)[1].split('@interface XCAFreshFollowOperationV33', 1)[0]
        self.assertNotIn('cachedFollow', inspect)
        self.assertIn('@"cachedFollowStatusUsed":@NO', source)
        self.assertIn('@"cachedFollowStatusIsFreshProof":@NO', source)
        self.assertIn('relationObservationsV46', source)
        self.assertIn('cachedFollowStateRawV46', source)
        self.assertIn('@"rawValueTruncated"', source)
        self.assertIn('@"canonicalFollowStateV46"', source)
        self.assertIn('CFGetTypeID((__bridge CFTypeRef)value) == CFBooleanGetTypeID()', source)
        self.assertNotIn('XCA_ANALYSIS_ONLY_V45', source)

    def test_reader_compiles_with_actual_ios_sdk(self):
        if not CLANG.is_file() or not SDK.is_dir():
            self.skipTest('Theos compiler and iOS SDK required')
        subprocess.run([str(CLANG), '-target', 'arm64-apple-ios12.0', '-isysroot', str(SDK),
                        '-fobjc-arc', '-fblocks', '-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                        '-Wno-nullability-completeness', '-Wno-unguarded-availability-new',
                        str(ROOT / 'Sources/XCAFreshFollowStateV33.m')],
                       check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
