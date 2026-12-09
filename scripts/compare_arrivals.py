#!/usr/bin/env python3
"""Compare three labeled, foreground home-page arrival experiments.

Usage: python scripts/compare_arrivals.py export.json [other.json]
Only V8/V9 runtime observations before navigation are included. Differences are
candidate evidence, never a proven root-comment/reply classifier. The report
omits identity values, comment text, URLs and raw network payloads.
"""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import sys


LABELS = ("arrival_other_note_reply", "arrival_own_note_root", "arrival_own_note_reply")
HOME_SCREEN = "XYPHClassicHomeViewController"
PAYLOAD_KINDS = {"ingress_payload_shape", "arrival_packet_observed", "arrival_native_decoded",
                 "arrival_transport_observed", "arrival_protobuf_observed", "arrival_payload_decoded",
                 "ingress_identity_observed"}
END_KINDS = {"analysis_stopped", "analysis_background_stopped", "analysis_account_changed"}
CODE_FIELDS = {"type", "rawInteractionType", "messageType", "subType", "sub_type", "command", "cmd",
               "service", "serviceID", "serviceId", "commandID", "commandId", "head", "headType",
               "nativePayloadFormat", "payloadFormat", "format"}
CODE_FIELDS.update({"domain", "topic", "encoding"})
PARSED_FORMATS = {"json_object", "json_array", "json_scalar"}


def text_id(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def flag(value):
    if isinstance(value, bool):
        return value
    return value == 1 if number(value) and value in (0, 1) else None


def home(detail):
    return detail.get("observedScreen") == HOME_SCREEN


def visible_list(detail):
    origin = detail.get("collectionOrigin", "")
    source = str(detail.get("eventSource", detail.get("source", ""))).lower()
    return origin == "visible_list" or any(x in source for x in ("setupwith", "cellforrow", "inbox", "avatar"))


def field_evidence(value, prefix="", depth=0):
    """Keep field paths and a small set of protocol/type scalars, not payloads."""
    paths, codes = set(), set()
    if depth > 6 or not isinstance(value, dict):
        return paths, codes
    for key, entry in list(value.items())[:96]:
        if not isinstance(key, str) or len(key) > 96:
            continue
        path = f"{prefix}.{key}" if prefix else key
        if key in {"fields", "snapshot", "payloadSnapshot", "decodedSnapshot", "nativeSnapshot",
                   "decoded", "head", "payload"} and isinstance(entry, dict):
            more_paths, more_codes = field_evidence(entry, path, depth + 1)
            paths.update(more_paths)
            codes.update(more_codes)
        elif key == "objectFields" and isinstance(entry, list):
            for field in entry[:64]:
                if isinstance(field, dict) and text_id(field.get("field")):
                    paths.add(f"{path}.{field['field']}")
        elif prefix.endswith("fields"):
            if isinstance(entry, dict) and (entry.get("exists") is False or flag(entry.get("returnedNil")) is True):
                continue
            paths.add(path)
            scalar = entry.get("value") if isinstance(entry, dict) else entry
            if key in CODE_FIELDS and (number(scalar) or isinstance(scalar, bool)):
                codes.add((path, json.dumps(scalar)))
            elif key in {"nativePayloadFormat", "payloadFormat", "format", "domain", "topic", "encoding"} and text_id(scalar):
                codes.add((path, scalar[:80]))
            if isinstance(scalar, dict):
                more_paths, more_codes = field_evidence(scalar, path, depth + 1)
                paths.update(more_paths)
                codes.update(more_codes)
        elif key in CODE_FIELDS:
            if number(entry) or isinstance(entry, bool):
                paths.add(path)
                codes.add((path, json.dumps(entry)))
            elif key in {"nativePayloadFormat", "payloadFormat", "format", "domain", "topic", "encoding"} and text_id(entry):
                paths.add(path)
                codes.add((path, entry[:80]))
    return paths, codes


def numeric_business_field(key):
    lower = key.lower()
    if lower.endswith("id") or lower in {"uid", "oid", "uuid", "userid", "user_id", "msg_id"}:
        return False
    return not any(part in lower for part in ("token", "auth", "cookie", "secret", "password",
                   "credential", "phone", "mobile", "email", "device", "session", "signature", "apikey", "api_key"))


def decoded_payload_evidence(snapshot):
    """Preserve unknown business keys and numeric codes; omit string/ID values."""
    paths, numeric = set(), set()
    if (not isinstance(snapshot, dict) or flag(snapshot.get("parsed")) is not True
            or snapshot.get("parsedAs") not in PARSED_FORMATS or "decodedFields" not in snapshot):
        return paths, numeric, False
    remaining = [512]

    def visit(value, path, allow_numeric=True, depth=0):
        if depth > 8 or remaining[0] <= 0:
            return
        remaining[0] -= 1
        if isinstance(value, dict):
            for key, entry in list(value.items())[:96]:
                if not isinstance(key, str) or not key or len(key) > 96:
                    continue
                child = f"{path}.{key}"
                paths.add(child)
                visit(entry, child, allow_numeric and numeric_business_field(key), depth + 1)
        elif isinstance(value, list):
            paths.add(path + "[]")
            for entry in value[:32]:
                visit(entry, path + "[]", allow_numeric, depth + 1)
        elif allow_numeric and (number(value) or isinstance(value, bool)):
            numeric.add((path, json.dumps(value)))

    visit(snapshot["decodedFields"], "payload.decodedFields")
    return paths, numeric, True


def same_payload_identity(detail):
    values = [text_id(detail.get(key)) for key in ("noteID", "commentID", "userID")]
    return tuple(values) if all(values) and flag(detail.get("completeIdentity")) is True else None


def compare_exports(archives):
    grouped = defaultdict(list)
    excluded = Counter()
    for archive in archives:
        if not isinstance(archive, dict) or archive.get("app") != "xhs-comment-assistant":
            raise ValueError("expected xhs-comment-assistant JSON export")
        if not isinstance(archive.get("events"), list):
            raise ValueError("events must be an array")
        for event in archive["events"]:
            if (not isinstance(event, dict) or not isinstance(event.get("detail"), dict)
                    or not number(event.get("at")) or not text_id(event.get("kind"))):
                excluded["invalidEvent"] += 1
                continue
            if event.get("source") == "imported":
                excluded["importedEvent"] += 1
                continue
            detail = event["detail"]
            if detail.get("pluginVersion") not in {"V8", "V9"}:
                excluded["olderOrUnknownVersionEvent"] += 1
                continue
            run = text_id(detail.get("runID"))
            if not run:
                excluded["missingRunIDEvent"] += 1
                continue
            # A subsequent export may contain the same run. Do not inflate
            # repetitions by comparing overlapping export history twice.
            grouped[run].append(event)

    labels = {label: {"runs": 0, "payloadEvents": 0, "packets": 0, "decodedEvents": 0,
              "fields": Counter(), "codes": Counter(), "classes": Counter(),
              "jsonFields": Counter(), "jsonNumbers": Counter(), "parseFormats": Counter(),
              "validJSON": 0, "invalidJSON": 0, "versions": Counter(),
              "fingerprints": set(), "bodyLengths": set(), "structuralIdentities": set(),
              "provenIdentities": set()} for label in LABELS}
    run_reports = []
    for run, source_events in sorted(grouped.items()):
        events = sorted({json.dumps(e, sort_keys=True, ensure_ascii=False): e for e in source_events}.values(),
                        key=lambda e: e["at"])
        started = next((e for e in events if e["kind"] == "analysis_started"), None)
        label = started["detail"].get("scenario") if started else None
        if label not in labels:
            excluded["unlabeledOrMissingStartRun"] += 1
            continue
        start = started["detail"].get("runStart", started["at"])
        if not number(start) or not 0 <= start <= started["at"]:
            start = started["at"]
        if not home(started["detail"]) or started["detail"].get("applicationState") != 0:
            excluded["notHomeForegroundStartRun"] += 1
            continue
        bucket = labels[label]
        bucket["runs"] += 1
        bucket["versions"][started["detail"]["pluginVersion"]] += 1
        ended, navigated = False, False
        accepted = Counter()
        skipped = Counter()
        run_account = text_id(started["detail"].get("accountID"))
        for event in events:
            detail, kind = event["detail"], event["kind"]
            if kind in END_KINDS:
                ended = True
                continue
            if event["at"] < start:
                continue
            if detail.get("scenario") != label:
                skipped["labelChanged"] += 1
                continue
            # Leaving home invalidates subsequent home observations in the
            # same run: they can include data loaded through manual navigation.
            if (flag(detail.get("arrivalNavigationObserved")) is True or detail.get("arrivalStage") == "after_navigation"
                    or (not home(detail) and text_id(detail.get("observedScreen"))
                        and not str(detail["observedScreen"]).startswith("XCA"))):
                navigated = True
            if kind not in PAYLOAD_KINDS:
                continue
            event_account = text_id(detail.get("accountID"))
            if run_account and event_account and run_account != event_account:
                skipped["accountChanged"] += 1
                continue
            capture = detail.get("capturedAt", detail.get("captureAt", detail.get("arrivedAt", event["at"])))
            if ended or navigated or not home(detail) or detail.get("applicationState") != 0:
                skipped["outsideHomeForegroundWindow"] += 1
                continue
            if not number(capture) or capture < start:
                skipped["captureBeforeRunOrUnknown"] += 1
                continue
            if visible_list(detail):
                skipped["listOrAvatarOrigin"] += 1
                continue
            accepted[kind] += 1
            bucket["payloadEvents"] += 1
            bucket["packets"] += kind in {"arrival_packet_observed", "arrival_transport_observed"}
            bucket["decodedEvents"] += kind in {"arrival_native_decoded", "arrival_protobuf_observed"}
            cls = text_id(detail.get("generatedClass")) or text_id(detail.get("payloadClass")) or text_id(detail.get("class"))
            if cls:
                bucket["classes"][cls] += 1
            paths, codes = field_evidence(detail)
            if kind == "arrival_payload_decoded":
                payload = detail.get("payload")
                json_paths, json_numbers, valid = decoded_payload_evidence(payload)
                if isinstance(payload, dict):
                    parsed_as = text_id(payload.get("parsedAs")) or "unknown"
                    bucket["parseFormats"][parsed_as] += 1
                bucket["validJSON"] += valid
                bucket["invalidJSON"] += not valid
                if valid:
                    bucket["decodedEvents"] += 1
                    bucket["jsonFields"].update(json_paths)
                    bucket["jsonNumbers"].update(json_numbers)
            bucket["fields"].update(paths)
            bucket["codes"].update(codes)
            fingerprint = text_id(detail.get("bodyFingerprint")) or text_id(detail.get("bodyDigest"))
            if fingerprint:
                bucket["fingerprints"].add(fingerprint)
            length = detail.get("bodyLength", detail.get("bodyByteCount", detail.get("payloadLength")))
            if number(length) and length >= 0:
                bucket["bodyLengths"].add(length)
            identity = same_payload_identity(detail)
            if identity:
                bucket["structuralIdentities"].add(identity)
                if flag(detail.get("identityCandidate")) is False:
                    bucket["provenIdentities"].add(identity)
        run_reports.append({"runID": run, "scenario": label, "ended": ended,
                            "navigationObserved": navigated, "acceptedEvents": dict(sorted(accepted.items())),
                            "excludedEvents": dict(sorted(skipped.items()))})

    comparisons = []
    for left, right in combinations(LABELS, 2):
        a, b = labels[left], labels[right]
        paths_a, paths_b = set(a["fields"]), set(b["fields"])
        codes_a, codes_b = set(a["codes"]), set(b["codes"])
        json_a, json_b = set(a["jsonFields"]), set(b["jsonFields"])
        numbers_a, numbers_b = set(a["jsonNumbers"]), set(b["jsonNumbers"])
        comparisons.append({"left": left, "right": right,
            "bothScenariosObserved": bool(a["payloadEvents"] and b["payloadEvents"]),
            "fieldPathsOnlyOnLeft": sorted(paths_a - paths_b),
            "fieldPathsOnlyOnRight": sorted(paths_b - paths_a),
            "protocolOrTypeValuesOnlyOnLeft": [list(v) for v in sorted(codes_a - codes_b)],
            "protocolOrTypeValuesOnlyOnRight": [list(v) for v in sorted(codes_b - codes_a)],
            "bothScenariosHaveParsedJSON": bool(a["validJSON"] and b["validJSON"]),
            "decodedJSONFieldPathsOnlyOnLeft": sorted(json_a - json_b),
            "decodedJSONFieldPathsOnlyOnRight": sorted(json_b - json_a),
            "decodedJSONNumericValuesOnlyOnLeft": [list(v) for v in sorted(numbers_a - numbers_b)],
            "decodedJSONNumericValuesOnlyOnRight": [list(v) for v in sorted(numbers_b - numbers_a)],
            "classificationProven": False})
    summaries = {}
    for label, bucket in labels.items():
        summaries[label] = {"runCount": bucket["runs"], "payloadEventCount": bucket["payloadEvents"],
            "versionsByRun": dict(sorted(bucket["versions"].items())),
            "packetCallbackCount": bucket["packets"], "decodedEventCount": bucket["decodedEvents"],
            "uniqueBodyFingerprintCount": len(bucket["fingerprints"]),
            "bodyLengths": sorted(bucket["bodyLengths"]), "nativeClasses": dict(sorted(bucket["classes"].items())),
            "fieldPresenceCounts": dict(sorted(bucket["fields"].items())),
            "protocolOrTypeValueCounts": [{"field": key, "value": value, "count": count}
                                           for (key, value), count in sorted(bucket["codes"].items())],
            "parsedJSONEventCount": bucket["validJSON"], "invalidOrUnparsedJSONEventCount": bucket["invalidJSON"],
            "payloadParseFormats": dict(sorted(bucket["parseFormats"].items())),
            "decodedJSONFieldPresenceCounts": dict(sorted(bucket["jsonFields"].items())),
            "decodedJSONNumericValueCounts": [{"field": key, "value": value, "count": count}
                                              for (key, value), count in sorted(bucket["jsonNumbers"].items())],
            "fullStructuralIdentityCountBeforeNavigation": len(bucket["structuralIdentities"]),
            "nonCandidateIdentityObservationCount": len(bucket["provenIdentities"]),
            "eligibilityClassifierProven": False}
    return {"reportVersion": 2, "scope": "V8/V9 labeled foreground home-page arrival comparison",
            "excludedInput": dict(sorted(excluded.items())), "runs": run_reports,
            "scenarios": summaries, "comparisons": comparisons,
            "interpretation": "Field/type differences are candidate distinctions. One sample per scenario, complete IDs or native decoding alone do not prove comment hierarchy, note ownership or automatic execution."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", nargs="+", type=Path)
    args = parser.parse_args()
    archives = []
    try:
        for path in args.exports:
            if path.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("export exceeds 16 MiB input limit")
            archives.append(json.loads(path.read_text(encoding="utf-8-sig")))
        print(json.dumps(compare_exports(archives), ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
