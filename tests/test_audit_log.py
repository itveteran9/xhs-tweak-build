"""Evidence regression cases: prevent unsafe conclusions from realistic traces."""
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).parents[1] / "scripts" / "audit_log.py"
SPEC = importlib.util.spec_from_file_location("audit_log", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def event(kind, at, run="r1", **detail):
    return {"kind": kind, "at": at, "source": "runtime",
            "detail": {"runID": run, "applicationState": 0, **detail}}


def report(*events):
    archive = {"app": "xhs-comment-assistant", "pluginVersion": "V6", "events": list(events)}
    return AUDIT.audit_archive(archive)["runs"][0]


class EvidenceTests(unittest.TestCase):
    def test_inbox_identity_does_not_prove_no_page_arrival(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("message_arrival_candidate", 11, applicationState=0),
            event("inbox_comment_candidate", 12, noteID="n", commentID="c", userID="u",
                  observedScreen="XYMessageUIKit.InteractCommentAndATViewConroller"),
            event("ingress_identity_observed", 13, completeIdentity=True, applicationState=0,
                  noteID="n", commentID="c", userID="u", authorID="me", ownershipVerified=True))
        self.assertEqual(result["foregroundArrival"]["uniqueCompleteExplicitIdentitiesBeforeInbox"], 0)

    def test_wrong_owner_and_self_comment_are_not_own_comment_evidence(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("ingress_identity_observed", 11, completeIdentity=True, applicationState=0,
                  noteID="n", commentID="c", userID="u", authorID="other", ownershipVerified=True),
            event("ingress_identity_observed", 12, completeIdentity=True, applicationState=0,
                  noteID="n", commentID="d", userID="me", authorID="me", ownershipVerified=True))
        self.assertEqual(result["foregroundArrival"]["uniqueCompleteExplicitIdentitiesBeforeInbox"], 2)
        self.assertEqual(result["foregroundArrival"]["uniqueOwnCommentIdentitiesBeforeInbox"], 0)

    def test_missing_ids_and_background_or_stopped_events_are_not_arrival_proof(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("ingress_identity_observed", 11, completeIdentity=True, applicationState=0,
                  noteID="n", commentID="c"),
            event("ingress_identity_observed", 12, completeIdentity=True, applicationState=2,
                  noteID="n", commentID="c", userID="u"),
            event("analysis_stopped", 13),
            event("ingress_identity_observed", 14, completeIdentity=True, applicationState=0,
                  noteID="n", commentID="c", userID="u"))
        self.assertEqual(result["foregroundArrival"]["uniqueCompleteExplicitIdentitiesBeforeInbox"], 0)

    def test_same_user_two_comments_requires_exact_selection(self):
        initial = [event("analysis_started", 10, accountID="me"),
            event("inbox_comment_candidate", 11, noteID="n", commentID="c1", userID="u"),
            event("inbox_comment_candidate", 12, noteID="n", commentID="c2", userID="u")]
        unresolved = report(*initial, event("analysis_chain_observed", 13, observationComplete=True))
        self.assertTrue(unresolved["target"]["unresolvedAmbiguity"])
        self.assertFalse(unresolved["manualObservation"]["chainObserved"])
        selected = report(*initial, event("candidate_selected", 13, noteID="n", commentID="c2", userID="u"),
            event("analysis_chain_observed", 14, observationComplete=True, authorID="me", ownershipVerified=True))
        self.assertTrue(selected["target"]["selectedByExactIdentity"])
        self.assertFalse(selected["target"]["unresolvedAmbiguity"])
        self.assertTrue(selected["manualObservation"]["chainObserved"])

    def test_rac_completion_and_unknown_numeric_states_do_not_prove_success(self):
        result = report(event("analysis_started", 10),
            event("profile_follow_call", 11, operationID="f", operation="follow"),
            event("native_signal_event", 12, operationID="f", signalEvent="completed"),
            event("message_status_observed", 13, rawSendStatus=2),
            event("message_status_observed", 14, rawSendStatus=999))
        self.assertEqual(result["nativeFollow"]["signalEvents"]["bound_completed"], 1)
        self.assertFalse(result["nativeFollow"]["completionAloneProvesSuccess"])
        self.assertFalse(result["nativeSend"]["recipientDeliveryProven"])
        self.assertFalse(result["automaticExecutionProven"])

    def test_ack_needs_same_run_prior_operation_and_message_key(self):
        result = report(event("analysis_started", 10),
            event("message_ack_observed", 11, operationID="s", messageKey="m", success=True, matchedOperation=True, serverMessageID="server:m"),
            event("send_call_snapshot", 12, operationID="s", operation="text", messageKeys=["m"]),
            event("message_ack_observed", 13, operationID="s", messageKey="wrong", success=True, matchedOperation=True, serverMessageID="server:m"),
            event("message_ack_observed", 14, operationID="s", messageKey="m", success=True, matchedOperation=True, serverMessageID="server:m"),
            event("message_ack_observed", 15, operationID="s", messageKey="m", success=False, matchedOperation=True))
        self.assertEqual(result["nativeSend"]["acknowledgments"],
                         {"boundFailure": 1, "boundSuccess": 1, "unboundSuccess": 2})
        self.assertFalse(result["nativeSend"]["recipientDeliveryProven"])

    def test_legacy_complete_flag_is_only_manual_observation(self):
        result = report(event("analysis_started", 10, pluginVersion="V5", accountID="me"),
                        event("analysis_finished", 11, complete=1, noteID="n", commentID="c",
                              userID="u", authorID="me", ownershipVerified=True))
        self.assertTrue(result["manualObservation"]["chainObserved"])
        self.assertFalse(result["automaticExecutionProven"])

    def test_complete_claim_without_ids_or_with_foreign_owner_is_rejected(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("analysis_chain_observed", 11, observationComplete=True, ownershipVerified=True),
            event("analysis_chain_observed", 12, observationComplete=True, ownershipVerified=True,
                  noteID="n", commentID="c", userID="u", authorID="other"))
        self.assertFalse(result["manualObservation"]["chainObserved"])
        self.assertEqual(result["manualObservation"]["rejectedCompleteClaims"], 2)

    def test_full_own_identity_with_old_comment_time_is_not_fresh(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("ingress_identity_observed", 11, completeIdentity=True, applicationState=0,
                  noteID="n", commentID="c", userID="u", authorID="me", ownershipVerified=True,
                  serverTimestamp=9))
        self.assertEqual(result["foregroundArrival"]["uniqueOwnCommentIdentitiesBeforeInbox"], 1)
        self.assertEqual(result["foregroundArrival"]["uniqueFreshOwnCommentIdentitiesBeforeInbox"], 0)

    def test_imported_events_never_create_runtime_evidence(self):
        imported = event("ingress_identity_observed", 11, completeIdentity=True, applicationState=0,
            noteID="n", commentID="c", userID="u", accountID="me", authorID="me", ownershipVerified=True)
        imported["source"] = "imported"
        result = report(event("analysis_started", 10, accountID="me"), imported)
        self.assertEqual(result["foregroundArrival"]["uniqueOwnCommentIdentitiesBeforeInbox"], 0)

    def test_previous_run_message_key_does_not_bind_later_run_ack(self):
        archive = {"app": "xhs-comment-assistant", "pluginVersion": "V6", "events": [
            event("analysis_started", 10, run="r1"),
            event("send_call_snapshot", 11, run="r1", operationID="s", operation="text", messageKeys=["m"]),
            event("analysis_stopped", 12, run="r1"),
            event("analysis_started", 20, run="r2"),
            event("message_ack_observed", 21, run="r2", operationID="s", messageKey="m",
                  success=True, matchedOperation=True, serverMessageID="server:m")]}
        later = AUDIT.audit_archive(archive)["runs"][1]
        self.assertEqual(later["nativeSend"]["acknowledgments"], {"unboundSuccess": 1})

    def test_imported_start_cannot_establish_runtime_run_or_account(self):
        imported_start = event("analysis_started", 10, accountID="me")
        imported_start["source"] = "imported"
        result = report(imported_start,
            event("ingress_identity_observed", 11, completeIdentity=True, noteID="n", commentID="c",
                  userID="u", authorID="me", ownershipVerified=True),
            event("send_call_snapshot", 12, operationID="s", operation="text", messageKeys=["m"]),
            event("message_ack_observed", 13, operationID="s", messageKey="m", success=True, matchedOperation=True))
        self.assertFalse(result["hasStartEvent"])
        self.assertEqual(result["foregroundArrival"]["uniqueOwnCommentIdentitiesBeforeInbox"], 0)
        self.assertEqual(result["manualObservation"]["trackedOperations"], 0)
        self.assertEqual(result["nativeSend"]["acknowledgments"], {})

    def test_all_outcomes_after_stop_or_inactive_are_excluded(self):
        for state, end in [(2, None), (0, "analysis_stopped"), (0, "analysis_background_stopped"),
                           (0, "analysis_account_changed")]:
            with self.subTest(state=state, end=end):
                initial = [event("analysis_started", 10, accountID="me"),
                    event("send_call_snapshot", 11, operationID="s", operation="text", messageKeys=["m"])]
                if end:
                    initial.append(event(end, 12))
                result = report(*initial,
                    event("message_ack_observed", 13, applicationState=state, operationID="s", messageKey="m",
                          success=True, matchedOperation=True),
                    event("native_signal_event", 14, applicationState=state, operationID="s", signalEvent="completed"),
                    event("follow_state_changed", 15, applicationState=state, beforeState=False, afterState=True),
                    event("message_status_observed", 16, applicationState=state, rawSendStatus=2),
                    event("analysis_chain_observed", 17, applicationState=state, observationComplete=True,
                          noteID="n", commentID="c", userID="u", authorID="me", ownershipVerified=True))
                self.assertEqual(result["nativeSend"]["acknowledgments"], {})
                self.assertEqual(result["nativeFollow"]["signalEvents"], {})
                self.assertEqual(result["nativeFollow"]["stateChanges"], 0)
                self.assertEqual(result["nativeSend"]["rawStatusCounts"], {})
                self.assertFalse(result["manualObservation"]["chainObserved"])

    def test_old_capture_and_wrong_account_cannot_bind_current_outcome(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("send_call_snapshot", 11, operationID="s", operation="text", messageKeys=["m"]),
            event("message_ack_observed", 12, capturedAt=9, operationID="s", messageKey="m",
                  success=True, matchedOperation=True),
            event("message_ack_observed", 13, accountID="other", operationID="s", messageKey="m",
                  success=True, matchedOperation=True))
        self.assertEqual(result["nativeSend"]["acknowledgments"], {})

    def test_later_owner_conflict_invalidates_earlier_own_note_claim(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("ingress_identity_observed", 11, completeIdentity=True, noteID="n", commentID="c",
                  userID="u", authorID="me", ownershipVerified=True, timestamp=11),
            event("analysis_chain_observed", 12, observationComplete=True, noteID="n", commentID="c",
                  userID="u", authorID="me", ownershipVerified=True),
            event("note_owner_conflict", 13, noteID="n", previousOwnerID="me", ownerID="other"))
        self.assertEqual(result["foregroundArrival"]["uniqueOwnCommentIdentitiesBeforeInbox"], 0)
        self.assertFalse(result["manualObservation"]["chainObserved"])
        self.assertEqual(result["target"]["conflictingOwnerNoteCount"], 1)

    def test_absent_before_state_is_not_a_change(self):
        after = {"fields": {"isFollowed": {"value": True}}}
        before = {"fields": {"isFollowed": {"value": False}}}
        result = report(event("analysis_started", 10),
            event("follow_state_changed", 11, beforeState={}, afterState=after),
            event("follow_state_changed", 12, beforeState=before, afterState=after))
        self.assertEqual(result["nativeFollow"]["stateChanges"], 1)
        self.assertEqual(result["nativeFollow"]["stateObservationsWithoutComparableBeforeAndAfter"], 1)

    def test_impossible_future_comment_timestamp_is_not_fresh(self):
        result = report(event("analysis_started", 10, accountID="me"),
            event("ingress_identity_observed", 11, completeIdentity=True, noteID="n", commentID="c",
                  userID="u", authorID="me", ownershipVerified=True, timestamp=1000))
        self.assertEqual(result["foregroundArrival"]["uniqueFreshOwnCommentIdentitiesBeforeInbox"], 0)

    def test_nsnumber_bool_matches_and_error_overrides_success_flag(self):
        result = report(event("analysis_started", 10),
            event("send_call_snapshot", 11, operationID="s", operation="comment_card", messageKeys=["uuid:m"]),
            event("message_ack_observed", 12, operationID="s", messageKey="uuid:m", rawSuccess=1,
                  matchedOperation=1, rawError={"domain": "XYSocketErrorDomain", "code": 30001},
                  resultClassification="native_success"),
            event("message_ack_observed", 13, operationID="s", messageKey="uuid:m", rawSuccess=1,
                  matchedOperation=1, rawError={"domain": "XYSocketErrorDomain", "code": 30001}),
            event("message_ack_observed", 14, operationID="s", messageKey="uuid:m", rawSuccess=1,
                  matchedOperation=1, rawError={"domain": "XYSocketErrorDomain", "code": 30001}))
        send = result["nativeSend"]
        self.assertEqual(send["acknowledgments"], {"boundFailure": 1})
        self.assertEqual(send["acknowledgmentCallbackCounts"], {"boundFailure": 3})
        self.assertEqual(send["uniqueOperationsWithAcknowledgment"], 1)
        self.assertEqual(send["uniqueMessagesWithSuccessFlagAndError"], 1)
        self.assertEqual(send["repeatedAcknowledgmentResults"], 2)

    def test_true_flag_without_server_id_stays_unconfirmed(self):
        result = report(event("analysis_started", 10),
            event("send_call_snapshot", 11, operationID="s", operation="text", messageKeys=["uuid:m"]),
            event("message_ack_observed", 12, operationID="s", messageKey="uuid:m", matchedOperation=1,
                  rawSuccess=1, rawError={"class": "nil"}, resultClassification="native_success"))
        self.assertEqual(result["nativeSend"]["acknowledgments"], {"boundUnconfirmed": 1})

    def test_successful_server_id_and_noerror_three_distinct_messages(self):
        trace = [event("analysis_started", 10)]
        for index, operation in enumerate(["comment_card", "text", "text"]):
            key, operation_id = f"uuid:m{index}", f"s{index}"
            trace.append(event("send_call_snapshot", 11 + index * 2, operationID=operation_id,
                               operation=operation, messageKeys=[key]))
            trace.append(event("message_ack_observed", 12 + index * 2, operationID=operation_id,
                               messageKey=key, matchedOperation=1, rawSuccess=1,
                               rawError={"class": "nil"}, snapshot={"fields": {"message_id": {"value": f"server:{index}"}}}))
        send = report(*trace)["nativeSend"]
        self.assertEqual(send["acknowledgments"], {"boundSuccess": 3})
        self.assertEqual(send["uniqueOperationsWithAcknowledgment"], 3)
        self.assertFalse(send["recipientDeliveryProven"])

    def test_status_histogram_excludes_history_and_unbound_setters(self):
        result = report(event("analysis_started", 10),
            event("send_call_snapshot", 11, operationID="s", operation="text", messageKeys=["uuid:m"]),
            event("message_status_observed", 12, operationID="s", messageKey="uuid:m", matchedOperation=1, rawSendStatus=1),
            event("message_status_observed", 13, messageKey="uuid:history", matchedOperation=0, rawSendStatus=1),
            event("message_status_observed", 14, operationID="s", messageKey="uuid:wrong", matchedOperation=1, rawSendStatus=2))
        self.assertEqual(result["nativeSend"]["rawStatusCounts"], {"1": 1})
        self.assertEqual(result["nativeSend"]["unmatchedStatusEvents"], 2)

    def test_two_messages_in_same_operation_are_not_collapsed(self):
        result = report(event("analysis_started", 10),
            event("send_call_snapshot", 11, operationID="s", operation="comment_card", messageKeys=["uuid:m1", "uuid:m2"]),
            event("message_ack_observed", 12, operationID="s", messageKey="uuid:m1", matchedOperation=1,
                  rawSuccess=1, serverMessageID="server1"),
            event("message_ack_observed", 13, operationID="s", messageKey="uuid:m2", matchedOperation=1,
                  rawSuccess=1, serverMessageID="server2"))
        self.assertEqual(result["nativeSend"]["acknowledgments"], {"boundSuccess": 2})
        self.assertEqual(result["nativeSend"]["uniqueOperationsWithAcknowledgment"], 1)

    def test_noncanonical_bool_and_candidate_identity_never_confirm(self):
        self.assertIsNone(AUDIT.canonical_bool(2))
        result = report(event("analysis_started", 10, accountID="me"),
            event("ingress_identity_observed", 11, completeIdentity=1, identityCandidate=1,
                  collectionOrigin="native_model_setter", noteID="n", commentID="c", userID="u",
                  authorID="me", ownershipVerified=1))
        self.assertEqual(result["foregroundArrival"]["uniqueCompleteExplicitIdentitiesBeforeInbox"], 0)
        self.assertEqual(result["foregroundArrival"]["uniqueCompleteStructuralCandidatesBeforeInbox"], 1)
        self.assertEqual(result["foregroundArrival"]["structuralCandidateOriginsBeforeInbox"], {"native_model_setter": 1})


if __name__ == "__main__":
    unittest.main()
