#!/usr/bin/env python3
"""Summarize passive exports without treating calls or numeric states as success.

No dependencies. Usage: python scripts/audit_log.py analysis.json [more.json]
The report contains counts and run/scenario labels; it does not copy comments,
private message text, account identifiers, URLs, or full diagnostic snapshots.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys


INBOX_MARKERS = ("interactcomment", "commentandat", "messageboxcomment",
                 "interactfollow", "messagenotification")
END_KINDS = {"analysis_stopped", "analysis_account_changed",
             "analysis_background_stopped"}
ARRIVAL_KINDS = {"ingress_identity_observed", "message_arrival_candidate",
                 "message_arrival_source_candidate", "message_arrival_unparsed",
                 "message_center_observed", "push_arrival_candidate"}


def identifier(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def finite_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def canonical_bool(value):
    """Objective-C NSNumber BOOLs may serialize as 0/1 rather than JSON bool."""
    if isinstance(value, bool):
        return value
    if finite_number(value) and value in (0, 1):
        return value == 1
    return None


def snapshot_field(snapshot, key):
    if not isinstance(snapshot, dict):
        return None
    fields = snapshot.get("fields", snapshot.get("identityAndState", {}))
    entry = fields.get(key) if isinstance(fields, dict) else None
    return entry.get("value") if isinstance(entry, dict) else entry


def has_native_error(error):
    if error is None:
        return False
    if isinstance(error, dict):
        if identifier(error.get("domain")) or "code" in error:
            return True
        return identifier(error.get("class")) not in (None, "nil", "NSNull")
    return bool(error)


def send_result(detail, kind):
    """Derive evidence independently of the plugin's resultClassification label."""
    success = canonical_bool(detail.get("rawSuccess", detail.get("success")))
    error = detail.get("rawError", detail.get("error"))
    server_id = (identifier(detail.get("serverMessageID"))
                 or identifier(snapshot_field(detail.get("snapshot"), "message_id")))
    if kind == "message_failure_observed" or has_native_error(error) or success is False:
        return "Failure", bool(success is True and has_native_error(error))
    if success is True and server_id:
        return "Success", False
    return "Unconfirmed", False


def triple(detail):
    values = tuple(identifier(detail.get(k)) for k in
                   ("noteID", "commentID", "userID"))
    return values if all(values) else None


def on_inbox_screen(detail):
    screen = str(detail.get("observedScreen", "")).lower()
    return any(marker in screen for marker in INBOX_MARKERS)


def account_from(detail):
    result = identifier(detail.get("accountID")) or identifier(detail.get("currentAccountID"))
    diagnostics = detail.get("diagnostics")
    if not result and isinstance(diagnostics, dict):
        result = (identifier(diagnostics.get("accountID"))
                  or identifier(diagnostics.get("currentAccountID")))
    return result


def state_fields(snapshot):
    if not isinstance(snapshot, dict):
        return {}
    fields = snapshot.get("fields", snapshot.get("identityAndState", {}))
    if not isinstance(fields, dict):
        return {}
    result = {}
    for key in ("followed", "isFollowed", "notFollowing", "followStatus"):
        entry = fields.get(key)
        if isinstance(entry, dict):
            if "value" in entry:
                result[key] = entry["value"]
        elif isinstance(entry, (bool, int, str)):
            result[key] = entry
    return result


def summarize_run(run_id, events):
    """Use only same-run evidence and bind native results to prior manual calls."""
    events = sorted(events, key=lambda e: e["at"])
    counts = Counter(e["kind"] for e in events)
    started = next((e for e in events if e["kind"] == "analysis_started"
                    and e.get("source") != "imported"), None)
    start_detail = started["detail"] if started else {}
    run_start = start_detail.get("runStart")
    start = ((run_start if finite_number(run_start) and 0 <= run_start <= started["at"]
              else started["at"]) if started else None)
    account = account_from(start_detail)
    scenario = identifier(start_detail.get("scenario")) or "unlabeled"
    version = identifier(start_detail.get("pluginVersion")) or "unknown"
    end_at = next((e["at"] for e in events if e.get("source") != "imported"
                   and e["kind"] in END_KINDS and (start is None or e["at"] >= start)), math.inf)
    observed_owners = defaultdict(set)
    conflicted_notes = set()
    for event in events:
        detail = event["detail"]
        if (event.get("source") == "imported" or start is None
                or not start <= event["at"] < end_at
                or not finite_number(detail.get("applicationState"))
                or detail["applicationState"] != 0):
            continue
        note = identifier(detail.get("noteID"))
        if not note:
            continue
        if event["kind"] == "note_owner_conflict":
            conflicted_notes.add(note)
        if event["kind"] in {"note_owner_observed", "note_ownership_verified", "ingress_identity_observed"}:
            owner = identifier(detail.get("ownerID")) or identifier(detail.get("authorID"))
            if owner:
                observed_owners[note].add(owner)
    conflicted_notes.update(note for note, owners in observed_owners.items() if len(owners) > 1)
    arrivals = Counter()
    before_inbox_candidates = set()
    before_inbox_candidate_origins = Counter()
    before_inbox = set()
    own_arrivals = set()
    fresh_own_arrivals = set()
    inbox_seen = False
    ended = False
    ambiguous = False
    rejected_selections = 0
    selected = None
    candidates = set()
    operations = {}
    ack = Counter()
    ack_callbacks = Counter()
    unique_ack_results = set()
    ack_operations = set()
    ack_error_conflicts = set()
    repeated_ack = 0
    signals = Counter()
    raw_states = Counter()
    unmatched_status = 0
    native_failures = 0
    state_changes = 0
    incomparable_states = 0
    manual_chain = False
    chain_claims = 0
    rejected_claims = 0
    selected_foreign = False
    owner_by_note = {}
    excluded = Counter()

    for event in events:
        kind, detail = event["kind"], event["detail"]
        if event.get("source") == "imported":
            # Imported events are review material, never live runtime evidence.
            continue
        if kind in END_KINDS:
            ended = True
        captured_at = detail.get("capturedAt", detail.get("arrivedAt", event["at"]))
        captured_current = finite_number(captured_at) and start is not None and captured_at >= start
        foreground = finite_number(detail.get("applicationState")) and detail.get("applicationState") == 0
        event_account = account_from(detail)
        account_current = not (account and event_account and account != event_account)
        active = bool(start is not None and event["at"] >= start and not ended
                      and foreground and captured_current and account_current)
        if not scenario or scenario == "unlabeled":
            scenario = identifier(detail.get("scenario")) or scenario
        if active:
            account = account or event_account
        if active and kind in {"note_owner_observed", "note_ownership_verified"}:
            note = identifier(detail.get("noteID"))
            owner = identifier(detail.get("ownerID"))
            if note and owner:
                owner_by_note[note] = owner
        if kind in ARRIVAL_KINDS:
            arrivals["totalEvents"] += 1
            identity = triple(detail)
            # V5 fields are inbox/link candidates. Only V6's explicit same-model
            # identity event provides the stronger observation classification.
            explicit = (kind == "ingress_identity_observed"
                        and canonical_bool(detail.get("completeIdentity")) is True
                        and canonical_bool(detail.get("identityCandidate")) is not True
                        and identity is not None)
            candidate = (kind == "ingress_identity_observed" and identity is not None
                         and canonical_bool(detail.get("completeIdentity")) is True)
            origin = identifier(detail.get("collectionOrigin")) or "unknown"
            if candidate and active and not inbox_seen and not on_inbox_screen(detail) and origin != "visible_list":
                if identity not in before_inbox_candidates:
                    before_inbox_candidate_origins[origin] += 1
                before_inbox_candidates.add(identity)
            if not explicit:
                arrivals["incompleteOrCandidateEvents"] += 1
            elif ended or start is None or event["at"] < start or not captured_current or not account_current:
                arrivals["outsideActiveRunEvents"] += 1
            elif not foreground:
                arrivals["nonForegroundOrUnknownEvents"] += 1
            elif inbox_seen or on_inbox_screen(detail) or origin == "visible_list":
                arrivals["afterInboxOrOnInboxEvents"] += 1
            else:
                before_inbox.add(identity)
                author = identifier(detail.get("authorID"))
                own = (account is not None and author == account
                       and identity[2] != account
                       and identity[0] not in conflicted_notes
                       and canonical_bool(detail.get("ownershipVerified")) is True)
                if own:
                    own_arrivals.add(identity)
                    timestamp = detail.get("serverTimestamp", detail.get("timestamp"))
                    if finite_number(timestamp):
                        timestamp = timestamp / 1000 if timestamp > 100000000000 else timestamp
                        if start <= timestamp <= event["at"] + 300:
                            fresh_own_arrivals.add(identity)
                        elif timestamp > event["at"] + 300:
                            arrivals["futureCommentTimestampEvents"] += 1
                        else:
                            arrivals["preRunCommentTimestampEvents"] += 1
                    else:
                        arrivals["commentFreshnessUnknownEvents"] += 1
                elif account is not None and author and author != account:
                    arrivals["foreignOwnerEvents"] += 1
                else:
                    arrivals["ownerOrAccountUnprovenEvents"] += 1
        if not active:
            if kind not in ARRIVAL_KINDS and kind not in END_KINDS and kind != "analysis_started":
                excluded[kind] += 1
            if kind in {"analysis_finished", "analysis_chain_observed"}:
                claimed = canonical_bool(detail.get("observationComplete", detail.get("complete"))) is True
                chain_claims += bool(claimed)
                rejected_claims += bool(claimed)
            continue
        if kind == "comment_page_visible" or on_inbox_screen(detail):
            inbox_seen = True
        if kind == "inbox_comment_candidate":
            identity = triple(detail)
            if identity:
                candidates.add(identity)
                if len(candidates) > 1 and selected is None:
                    ambiguous = True
        if kind == "ambiguous_inbox_candidates" or detail.get("reason") == "ambiguous_inbox_candidates":
            ambiguous = True
        if kind == "candidate_selected":
            identity = triple(detail)
            if identity is None or identity not in candidates:
                rejected_selections += 1
            else:
                selected = identity
                ambiguous = False
                owner = identifier(detail.get("authorID")) or owner_by_note.get(identity[0])
                selected_foreign = bool(account and owner and owner != account)
        if kind in {"profile_follow_call", "send_call_snapshot"}:
            operation_id = identifier(detail.get("operationID"))
            operation = detail.get("operation", "follow" if kind == "profile_follow_call" else None)
            if operation_id and operation in {"follow", "text", "comment_card"}:
                operations[operation_id] = {"operation": operation,
                    "at": event["at"], "targetMatched": canonical_bool(detail.get("targetMatched")) is True,
                    "messageKeys": set(k for k in detail.get("messageKeys", []) if identifier(k))}
        if kind == "native_signal_event":
            operation_id = identifier(detail.get("operationID"))
            bound = operation_id in operations and operations[operation_id]["at"] <= event["at"]
            name = detail.get("signalEvent")
            if name in {"next", "error", "completed"}:
                signals[("bound_" if bound else "unbound_") + name] += 1
        if kind == "follow_state_changed":
            before, after = state_fields(detail.get("beforeState")), state_fields(detail.get("afterState"))
            shared = before.keys() & after.keys()
            if not shared:
                incomparable_states += 1
            elif any(before[key] != after[key] for key in shared):
                state_changes += 1
        if kind == "message_status_observed":
            state = detail.get("rawSendStatus")
            operation = operations.get(identifier(detail.get("operationID")))
            key = identifier(detail.get("messageKey"))
            status_bound = bool(operation and operation["operation"] in {"text", "comment_card"}
                                and operation["at"] <= event["at"]
                                and canonical_bool(detail.get("matchedOperation")) is True
                                and key in operation["messageKeys"])
            if status_bound and finite_number(state):
                raw_states[str(state)] += 1
            else:
                unmatched_status += 1
        if kind in {"message_ack_observed", "message_failure_observed"}:
            operation_id = identifier(detail.get("operationID"))
            operation = operations.get(operation_id)
            message_key = identifier(detail.get("messageKey"))
            bound = bool(operation and operation["operation"] in {"text", "comment_card"}
                         and operation["at"] <= event["at"]
                         and canonical_bool(detail.get("matchedOperation")) is True
                         and message_key in operation["messageKeys"])
            outcome, contradiction = send_result(detail, kind)
            label = ("bound" if bound else "unbound") + outcome
            ack_callbacks[label] += 1
            # Prefer the registered operation's stable UUID key. The app can
            # replace local/server IDs as a message moves through its states.
            callback_keys = detail.get("messageKeys", [])
            callback_keys = callback_keys if isinstance(callback_keys, list) else []
            if message_key:
                callback_keys = [*callback_keys, message_key]
            stable_keys = sorted(k for k in callback_keys if identifier(k) and k.startswith("uuid:")
                                 and (not bound or k in operation["messageKeys"]))
            identity = (operation_id, stable_keys[0] if stable_keys else message_key) if bound else (
                "unbound", stable_keys[0] if stable_keys else message_key or f"event:{event['at']}")
            result_key = (*identity, outcome)
            if result_key in unique_ack_results:
                repeated_ack += 1
            else:
                unique_ack_results.add(result_key)
                ack[label] += 1
            if bound:
                ack_operations.add(operation_id)
            if contradiction:
                ack_error_conflicts.add(identity)
            if kind == "message_failure_observed":
                native_failures += 1
        if kind in {"analysis_finished", "analysis_chain_observed"}:
            claimed = canonical_bool(detail.get("observationComplete", detail.get("complete"))) is True
            chain_claims += bool(claimed)
            identity = triple(detail) or selected
            if not identity and identifier(detail.get("noteID")) and identifier(detail.get("userID")):
                matches = [value for value in candidates if value[0] == detail["noteID"]
                           and value[2] == detail["userID"]]
                identity = matches[0] if len(matches) == 1 else None
            owner = (identifier(detail.get("authorID")) or identifier(detail.get("ownerID"))
                     or (owner_by_note.get(identity[0]) if identity else None))
            own_identity = bool(identity and account and owner == account and identity[2] != account
                                and identity[0] not in conflicted_notes
                                and canonical_bool(detail.get("ownershipVerified")) is True)
            # Even an accepted claim means only manual steps were observed.
            if claimed and own_identity and not ambiguous and not selected_foreign:
                manual_chain = True
            elif claimed:
                rejected_claims += 1

    return {"runID": run_id, "pluginVersion": version, "scenario": scenario,
        "hasStartEvent": started is not None, "ended": ended,
        "events": dict(sorted(counts.items())),
        "outcomeEventsExcludedOutsideActiveForegroundRun": dict(sorted(excluded.items())),
        "foregroundArrival": {**dict(arrivals),
            "uniqueCompleteStructuralCandidatesBeforeInbox": len(before_inbox_candidates),
            "structuralCandidateOriginsBeforeInbox": dict(sorted(before_inbox_candidate_origins.items())),
            "uniqueCompleteExplicitIdentitiesBeforeInbox": len(before_inbox),
            "uniqueOwnCommentIdentitiesBeforeInbox": len(own_arrivals),
            "uniqueFreshOwnCommentIdentitiesBeforeInbox": len(fresh_own_arrivals)},
        "target": {"candidateCount": len(candidates), "selectedByExactIdentity": selected is not None,
            "unresolvedAmbiguity": ambiguous, "rejectedSelections": rejected_selections,
            "selectedOwnerMismatch": selected_foreign, "conflictingOwnerNoteCount": len(conflicted_notes)},
        "manualObservation": {"chainObserved": manual_chain,
            "chainSummaryClaims": chain_claims, "rejectedCompleteClaims": rejected_claims,
            "trackedOperations": len(operations)},
        "nativeFollow": {"signalEvents": dict(sorted(signals.items())),
            "stateChanges": state_changes, "stateObservationsWithoutComparableBeforeAndAfter": incomparable_states,
            "completionAloneProvesSuccess": False},
        "nativeSend": {"acknowledgments": dict(sorted(ack.items())),
            "acknowledgmentCallbackCounts": dict(sorted(ack_callbacks.items())),
            "repeatedAcknowledgmentResults": repeated_ack,
            "uniqueOperationsWithAcknowledgment": len(ack_operations),
            "uniqueMessagesWithSuccessFlagAndError": len(ack_error_conflicts),
            "failureEvents": native_failures, "rawStatusCounts": dict(sorted(raw_states.items())),
            "unmatchedStatusEvents": unmatched_status,
            "successEvidence": "Matching operation/key, no native error, true raw success flag and nonempty server message ID; repeated callbacks count once.",
            "rawStatusMeaning": "unknown; no numeric state is assumed to mean success",
            "recipientDeliveryProven": False},
        "automaticExecutionProven": False}


def audit_archive(archive):
    if not isinstance(archive, dict) or archive.get("app") != "xhs-comment-assistant":
        raise ValueError("expected xhs-comment-assistant JSON export")
    events = archive.get("events")
    if not isinstance(events, list):
        raise ValueError("events must be an array")
    grouped = defaultdict(list)
    rejected = 0
    imported = 0
    for event in events:
        if (not isinstance(event, dict) or not identifier(event.get("kind"))
                or not finite_number(event.get("at"))
                or not isinstance(event.get("detail"), dict)):
            rejected += 1
            continue
        if event.get("source") == "imported":
            imported += 1
        run_id = identifier(event["detail"].get("runID")) or "unassigned"
        grouped[run_id].append(event)
    return {"reportVersion": 1, "scope": "passive foreground analyzer evidence",
        "exportVersion": archive.get("pluginVersion", "unknown"),
        "invalidEventsSkipped": rejected, "importedEventsExcludedFromEvidence": imported,
        "runs": [summarize_run(run_id, values) for run_id, values in sorted(grouped.items())],
        "interpretation": "Manual calls, returned objects, RAC completion, raw status and native ACK are separate evidence levels. Native ACK does not prove recipient delivery or automatic execution."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, help="write aggregate JSON report")
    args = parser.parse_args()
    reports = []
    for path in args.exports:
        try:
            if path.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("export exceeds 16 MiB audit input limit")
            report = audit_archive(json.loads(path.read_text(encoding="utf-8-sig")))
            reports.append({"file": path.name, **report})
        except (OSError, ValueError, TypeError) as error:
            print(f"{path.name}: {error}", file=sys.stderr)
            return 2
    output = json.dumps({"exports": reports}, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
