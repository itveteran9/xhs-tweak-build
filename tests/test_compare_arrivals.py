"""Compare controlled traces without treating sampling artifacts as a classifier."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location("compare_arrivals", Path(__file__).parents[1] / "scripts" / "compare_arrivals.py")
COMPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPARE)


def event(kind, at, run="r1", label="arrival_own_note_root", **detail):
    return {"kind": kind, "at": at, "source": "runtime", "detail": {
        "pluginVersion": "V8", "runID": run, "scenario": label,
        "applicationState": 0, "observedScreen": COMPARE.HOME_SCREEN, **detail}}


def archive(events):
    return {"app": "xhs-comment-assistant", "events": list(events)}


class ComparisonTests(unittest.TestCase):
    def test_labels_are_taken_from_each_runtime_run(self):
        events = []
        for index, label in enumerate(COMPARE.LABELS):
            events += [event("analysis_started", 10, run=f"r{index}", label=label),
                       event("arrival_packet_observed", 11, run=f"r{index}", label=label,
                             bodyLength=80, bodyFingerprint=f"f{index}", nativePayloadFormat="native")]
        result = COMPARE.compare_exports([archive(events)])
        self.assertEqual(len(result["runs"]), 3)
        for label in COMPARE.LABELS:
            self.assertEqual(result["scenarios"][label]["packetCallbackCount"], 1)

    def test_old_unlabeled_and_imported_starts_cannot_supply_comparison(self):
        imported_start = event("analysis_started", 10)
        imported_start["source"] = "imported"
        events = [imported_start, event("arrival_packet_observed", 11),
                  event("analysis_started", 12, run="old", pluginVersion="V7"),
                  event("arrival_packet_observed", 13, run="old", pluginVersion="V7"),
                  event("analysis_started", 14, run="unlabeled", label="foreground_arrival"),
                  event("arrival_packet_observed", 15, run="unlabeled", label="foreground_arrival")]
        result = COMPARE.compare_exports([archive(events)])
        self.assertEqual(result["runs"], [])
        self.assertEqual(result["excludedInput"]["importedEvent"], 1)

    def test_no_navigation_or_outgoing_card_contamination(self):
        result = COMPARE.compare_exports([archive([
            event("analysis_started", 10), event("arrival_packet_observed", 11, bodyFingerprint="before"),
            event("interact_cell_observed", 12, observedScreen="XYMessageUIKit.InteractCommentAndATViewConroller"),
            event("ingress_identity_observed", 13, observedScreen="XYPMChatViewController", identityCandidate=1,
                  noteID="n", commentID="c", userID="u", completeIdentity=1),
            event("arrival_packet_observed", 14, bodyFingerprint="after-return-home")])])
        summary = result["scenarios"]["arrival_own_note_root"]
        self.assertEqual(summary["packetCallbackCount"], 1)
        self.assertEqual(summary["fullStructuralIdentityCountBeforeNavigation"], 0)
        self.assertTrue(result["runs"][0]["navigationObserved"])

    def test_single_packet_field_differences_are_not_classification_proof(self):
        events = [event("analysis_started", 10, run="a", label=COMPARE.LABELS[0]),
                  event("arrival_native_decoded", 11, run="a", label=COMPARE.LABELS[0],
                        snapshot={"fields": {"type": {"value": 1}, "replyTargetInfo": {"value": {"fields": {"id": {"value": "hidden"}}}}}}),
                  event("analysis_started", 10, run="b", label=COMPARE.LABELS[1]),
                  event("arrival_native_decoded", 11, run="b", label=COMPARE.LABELS[1],
                        snapshot={"fields": {"type": {"value": 2}}})]
        result = COMPARE.compare_exports([archive(events)])
        comparison = result["comparisons"][0]
        self.assertTrue(comparison["bothScenariosObserved"])
        self.assertTrue(comparison["fieldPathsOnlyOnLeft"])
        self.assertTrue(comparison["protocolOrTypeValuesOnlyOnLeft"])
        self.assertFalse(comparison["classificationProven"])
        self.assertNotIn("hidden", str(result))

    def test_candidate_triple_is_structural_evidence_only(self):
        result = COMPARE.compare_exports([archive([
            event("analysis_started", 10),
            event("ingress_identity_observed", 11, completeIdentity=1, identityCandidate=1,
                  noteID="n", commentID="c", userID="u", collectionOrigin="native_model_setter")])])
        summary = result["scenarios"]["arrival_own_note_root"]
        self.assertEqual(summary["fullStructuralIdentityCountBeforeNavigation"], 1)
        self.assertEqual(summary["nonCandidateIdentityObservationCount"], 0)
        self.assertFalse(summary["eligibilityClassifierProven"])

    def test_overlapping_exports_dont_double_count_run_payloads(self):
        events = [event("analysis_started", 10), event("arrival_packet_observed", 11, bodyFingerprint="f")]
        result = COMPARE.compare_exports([archive(events), archive(events)])
        self.assertEqual(result["scenarios"]["arrival_own_note_root"]["packetCallbackCount"], 1)

    def test_inactive_and_before_start_capture_excluded(self):
        result = COMPARE.compare_exports([archive([
            event("analysis_started", 10),
            event("arrival_packet_observed", 11, applicationState=2),
            event("arrival_packet_observed", 12, capturedAt=9),
            event("analysis_stopped", 13), event("arrival_packet_observed", 14)])])
        self.assertEqual(result["scenarios"]["arrival_own_note_root"]["payloadEventCount"], 0)

    def test_final_native_schema_and_panel_guard(self):
        result = COMPARE.compare_exports([archive([
            event("analysis_started", 10),
            event("probe_snapshot", 11, observedScreen="XCAPanelController"),
            event("arrival_transport_observed", 12, payloadClass="PushMessage", capturedAt=12,
                  bodyLength=100, fields={"domain": "notification", "topic": "interact", "ts": 123}),
            event("arrival_protobuf_observed", 13, generatedClass="RoomPushMessage", captureAt=13,
                  fields={"command": 6, "senderId": "private-id", "encoding": "json"}),
            event("arrival_transport_observed", 14, arrivalStage="after_navigation")])])
        summary = result["scenarios"]["arrival_own_note_root"]
        self.assertEqual(summary["packetCallbackCount"], 1)
        self.assertEqual(summary["decodedEventCount"], 1)
        self.assertEqual(summary["bodyLengths"], [100])
        self.assertIn("fields.senderId", summary["fieldPresenceCounts"])
        self.assertNotIn("private-id", str(result))
        self.assertTrue(result["runs"][0]["navigationObserved"])

    def test_v9_decodes_unknown_business_fields_hidden_by_v8_length_summary(self):
        events = []
        for run, label, code in [("a", COMPARE.LABELS[0], 81), ("b", COMPARE.LABELS[1], 82)]:
            events.extend([
                event("analysis_started", 10, run=run, label=label, pluginVersion="V9"),
                event("arrival_transport_observed", 11, run=run, label=label, pluginVersion="V9", bodyLength=100),
                event("arrival_payload_decoded", 12, run=run, label=label, pluginVersion="V9",
                      payload={"parsed": True, "parsedAs": "json_object",
                               "decodedFields": {"unrecognized_business_kind": code, "routing": {"level": 1}}})])
        result = COMPARE.compare_exports([archive(events)])
        comparison = result["comparisons"][0]
        self.assertTrue(comparison["bothScenariosHaveParsedJSON"])
        self.assertIn(["payload.decodedFields.unrecognized_business_kind", "81"],
                      comparison["decodedJSONNumericValuesOnlyOnLeft"])
        self.assertIn("payload.decodedFields.routing.level", result["scenarios"][COMPARE.LABELS[0]]["decodedJSONFieldPresenceCounts"])
        self.assertFalse(comparison["classificationProven"])

    def test_identical_counter_payloads_and_parse_failures_do_not_prove_hierarchy(self):
        events = []
        for index, label in enumerate(COMPARE.LABELS):
            events += [event("analysis_started", 10, run=f"r{index}", label=label, pluginVersion="V9"),
                       event("arrival_payload_decoded", 11, run=f"r{index}", label=label, pluginVersion="V9",
                             payload={"parsed": True, "parsedAs": "json_object", "decodedFields": {"unreadCount": 1}}),
                       event("arrival_payload_decoded", 12, run=f"r{index}", label=label, pluginVersion="V9",
                             payload={"parsed": False, "parsedAs": "non_json", "decodedFields": {"pretend_type": 99}})]
        result = COMPARE.compare_exports([archive(events)])
        for comparison in result["comparisons"]:
            self.assertEqual(comparison["decodedJSONNumericValuesOnlyOnLeft"], [])
            self.assertEqual(comparison["decodedJSONNumericValuesOnlyOnRight"], [])
            self.assertFalse(comparison["classificationProven"])
        self.assertNotIn("pretend_type", str(result))
        self.assertEqual(result["scenarios"][COMPARE.LABELS[0]]["invalidOrUnparsedJSONEventCount"], 1)

    def test_json_strings_credentials_and_numeric_identity_values_not_reported(self):
        result = COMPARE.compare_exports([archive([
            event("analysis_started", 10, pluginVersion="V9"),
            event("arrival_payload_decoded", 11, pluginVersion="V9", payload={
                "parsed": True, "parsedAs": "json_object", "decodedFields": {
                    "title": "private comment body", "authorization": "[已隐藏]", "sender_id": 777123456,
                    "phone": 13812345678, "secret": {"number": 987654321},
                    "business": [{"new_code": 5, "unknown_nested_name": "private name"}]}})])])
        summary = result["scenarios"][COMPARE.LABELS[1]]
        report_text = str(result)
        for private in ("private comment body", "private name", "[已隐藏]", "777123456", "13812345678", "987654321"):
            self.assertNotIn(private, report_text)
        self.assertIn({"field": "payload.decodedFields.business[].new_code", "value": "5", "count": 1},
                      summary["decodedJSONNumericValueCounts"])


if __name__ == "__main__":
    unittest.main()
