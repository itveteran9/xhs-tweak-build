#!/usr/bin/env python3
"""Validate produced architecture, minimum OS, imports, signature and scope."""
import hashlib
import json
from pathlib import Path
import struct
import sys

def verify_code_directory(data, signature):
    """Verify the embedded CodeDirectory hashes, not only the load command."""
    start, size = signature
    blob = data[start:start + size]
    if len(blob) < 12:
        raise ValueError('code signature too short')
    magic, length, count = struct.unpack_from('>III', blob)
    if magic != 0xFADE0CC0 or length > len(blob) or 12 + count * 8 > length:
        raise ValueError('invalid embedded signature SuperBlob')
    checked = []
    for i in range(count):
        slot, offset = struct.unpack_from('>II', blob, 12 + i * 8)
        if offset + 44 > length:
            raise ValueError('signature entry out of range')
        entry_magic, entry_length = struct.unpack_from('>II', blob, offset)
        if offset + entry_length > length:
            raise ValueError('signature entry truncated')
        if entry_magic != 0xFADE0C02:
            continue
        cd = blob[offset:offset + entry_length]
        (_, _, version, flags, hash_offset, ident_offset, special_slots,
         code_slots, code_limit) = struct.unpack_from('>9I', cd)
        hash_size, hash_type, platform, page_exp = struct.unpack_from('>4B', cd, 36)
        if version >= 0x20300 and len(cd) >= 64:
            limit64 = struct.unpack_from('>Q', cd, 56)[0]
            code_limit = limit64 or code_limit
        algorithm = {1: 'sha1', 2: 'sha256', 3: 'sha256', 4: 'sha384'}.get(hash_type)
        if not algorithm or hash_size > hashlib.new(algorithm).digest_size or page_exp > 20:
            raise ValueError('unsupported CodeDirectory hash parameters')
        page_size = 1 << page_exp if page_exp else code_limit
        if not page_size or code_limit > start or hash_offset + code_slots * hash_size > len(cd):
            raise ValueError('invalid CodeDirectory code/hash ranges')
        if code_slots != (code_limit + page_size - 1) // page_size:
            raise ValueError('CodeDirectory slot count mismatch')
        for page in range(code_slots):
            code = data[page * page_size:min(code_limit, (page + 1) * page_size)]
            digest = hashlib.new(algorithm, code).digest()[:hash_size]
            recorded = cd[hash_offset + page * hash_size:hash_offset + (page + 1) * hash_size]
            if recorded != digest:
                raise ValueError(f'code signature page hash mismatch at {page}')
        checked.append({'hash': algorithm, 'code_pages': code_slots, 'ad_hoc': bool(flags & 2)})
    if not checked:
        raise ValueError('no verified CodeDirectory found')
    return checked

def inspect_binary(path):
    data = Path(path).read_bytes()
    if len(data) < 32:
        raise ValueError('binary too short')
    magic, cpu, sub, kind, count, command_bytes, flags, _ = struct.unpack_from('<8I', data)
    if magic != 0xFEEDFACF or cpu != 0x0100000C or kind != 6:
        raise ValueError('expected arm64 64-bit Mach-O dylib')
    offset = 32
    imports = []
    minimum_os = None
    signature = None
    for _ in range(count):
        cmd, size = struct.unpack_from('<II', data, offset)
        if size < 8 or offset + size > len(data):
            raise ValueError('invalid load command')
        if cmd in (0xC, 0x80000018):
            name_offset = struct.unpack_from('<I', data, offset + 8)[0]
            if not 0 <= name_offset < size:
                raise ValueError('invalid dylib name offset')
            imports.append(data[offset + name_offset:offset + size].split(b'\0')[0].decode('utf-8'))
        elif cmd == 0x32:
            platform, minimum_os, sdk = struct.unpack_from('<III', data, offset + 8)
            if platform != 2:
                raise ValueError('expected iOS platform')
        elif cmd == 0x25:
            minimum_os = struct.unpack_from('<I', data, offset + 8)[0]
        elif cmd == 0x1D:
            signature = struct.unpack_from('<II', data, offset + 8)
        offset += size
    if offset != 32 + command_bytes:
        raise ValueError('load command byte count mismatch')
    if signature is None or signature[0] + signature[1] > len(data):
        raise ValueError('missing or truncated code signature')
    code_directories = verify_code_directory(data, signature)
    # Reject unrelated network/TTS markers inherited from older bundles.
    forbidden = (b'ysios.ouaik.xyz', b'sendConfirmedText:', b'XHSGenerateText:',
                 b'AVSpeechSynthesizer', b'sendVoiceMessageWithvoicePath:')
    found = [x.decode() for x in forbidden if x in data]
    if found:
        raise ValueError('unexpected sender/TTS markers: ' + ', '.join(found))
    if b'XCANativeActions' in data or b'XCAWorkflowStore' in data:
        raise ValueError('Verification binary contains unrelated legacy active action adapter')
    if minimum_os != 0x000C0000:
        raise ValueError('expected iOS 12.0 minimum deployment target')
    if not any('/libsqlite3' in dependency for dependency in imports):
        raise ValueError('production durable execution ledger SQLite dependency missing')
    if b'V48\0' not in data:
        raise ValueError('V48 plugin version marker missing')
    required_native = (
        b'XCANativeTestQueueV33', b'XCASingleVerificationJournalV19',
        b'XCAExecutionLedgerV36', b'XCANativeChatPreparationV36',
        b'XCA_NATIVE_CHAT_PREPARATION_V40', b'XCA_EXECUTION_LEDGER_V36',
        b'followWithId:scene:subScene:parentSource:',
        b'sendAttachmenetNoteCommentWithComment:text:baseChatModel:',
        b'sendTextMessageWithText:chatUserModel:',
        b'fetchUserInfoWithUserIds:completionBlock:', b'getChat:', b'asUserModel',
        b'runtime_captured_NSString_target_user_id', b'native_getChat_NSString_user_id_asUserModel',
        b'chatWithChatUserId:', b'userInfoWithId:', b'asMutableURLRequest',
        b'rac_signalForJSONResponse', b'subscribeNext:error:completed:',
        b'@48@0:8@16@24@32@40', b'@40@0:8@16@24@32',
        b'@32@0:8@16@24', b'@24@0:8@16', b'v24@0:8@16',
        b'@40@0:8@?16@?24@?32', b'B16@0:8',
        b'ownerUserCorrect', b'ownerUserId', b'lastLoginUid',
        b'fetchUserInfoWithUserIds:completionBlock:', b'updateWithUserModel:', b'setOwnerUserId:',
        b'plugin_owned_native_chat_from_fetched_user', b'nativeUserCallbackContract',
        b'setChat_id:', b'nativeChatIDBoundFromFetchedUser',
        b'XCAActionSchedulerV41', b'XCA_ACTION_SPACING_V41', b'XCA_ACK_RECEIPT_RETENTION_V41',
        b'failure_observed_waiting_final_callback', b'same_uuid_recovered_native_success',
        b'XCA_FAILURE_LOG_STORE_V43', b'automation_account_rebind_waiting_v43',
        b'native_signal_event',
        b'already_followed_continue_messages', b'resumedFromCheckpointV44',
        b'XCA_FOLLOW_BACK_RELATIONSHIP_V46',
        b'followSignalNativeState', b'followSignalCanonicalState',
        b'explicit_target_follow_signal_follows_or_both_then_completed_v46',
        b'relationObservationsV46',
        b'resume_checkpoint_requires_review', b'cardIntentPersisted', b'textIntentPersisted',
    )
    missing = [marker.decode('utf-8', errors='replace') for marker in required_native if marker not in data]
    if missing:
        raise ValueError('production native class, selector or verified ABI missing: ' + ', '.join(missing))
    required_intake = (
        b'XCADurableInboxV33', b'XCAProductionMentionsV36',
        b'/api/sns/v3/message/you/mentions', b'/api/sns/v3/user/info',
        b'xypm_data', b'fresh_shared_edith_v3_mentions_dynamic_history_v33',
        b'completeReadReceipts', b'XCA_SERIAL_COMMENT_WORKFLOW_V44',
        b'concurrentReadLimitConfigured', b'queuedIntentPersisted',
        b'one_complete_comment_at_a_time', b'interJobDelaySeconds',
        b'executionReceiptsV44', b'executionReceiptExportTruncatedV44',
        b'inboxAndExecutionLedgerUnaffectedByLogFilter', b'XHSAutomationV46',
        b'automation_start_pending_v44', b'enabledPreferenceRetained',
        b'XCAReaderGuardV47', b'XCA_READ_GUARD_V47', b'XCAReaderGuardV47Accounts',
        b'automation_read_security_pause_v47', b'automation_read_resume_requested_v47',
        b'markReadScheduledForAccount:', b'resumeAfterCooldownForAccount:',
        b'cutoffPreserved', b'securityCooldownBypassed', b'readGuardV47',
    )
    missing = [marker.decode('ascii') for marker in required_intake if marker not in data]
    if missing:
        raise ValueError('production arrival intake or durable paging requirement missing: ' + ', '.join(missing))
    for text in ('大陆自动化 V48', '自动执行总开关', '文字话术', '日志', '导出执行日志', '清空日志', '恢复评论读取', '读取评论间隔', '每条执行间隔'):
        if text.encode('utf-8') not in data and text.encode('utf-16le') not in data:
            raise ValueError('production UI control missing: ' + text)
    required_failure_store = (b'automation_v47_full', b'normalDiagnosticEventsSuppressedThisProcess', b'internalExecutionJournalSeparate',
                              b'XCAFullAuditV47', b'phase-events.jsonl', b'commentTimelinesV47', b'allExecutionReceiptsV47',
                              b'automation_comment_read_v47', b'automation_comment_page_save_v47', b'automation_comment_admission_v47',
                              b'automation_comment_checkpoint_v47',
                              b'XCATimingSettingsV48', b'XCA_TIMING_SETTINGS_V48', b'automation_timing_settings_changed_v48',
                              b'setAutomationEnabled:error:', b'automationEnabled')
    if any(marker not in data for marker in required_failure_store):
        raise ValueError('automation test master switch or diagnostic export missing')
    obsolete_controls = (b'XCANativeTestConcurrencyV32', b'editBatchSize', b'chooseScenario',
                         b'nativeTestChanged:', b'setLogButton:', b'positionLogButton')
    present = [marker.decode('ascii') for marker in obsolete_controls if marker in data]
    if present:
        raise ValueError('obsolete diagnostic/concurrency UI controls present: ' + ', '.join(present))
    version = lambda v: '.'.join(str((v >> s) & 255) for s in (16, 8, 0))
    return {'architecture': 'arm64', 'type': 'MH_DYLIB', 'size': len(data),
            'minimum_iOS': version(minimum_os) if minimum_os else None,
            'imports': imports, 'code_signature': True,
            'code_signature_hashes_verified': code_directories,
            'sha256': hashlib.sha256(data).hexdigest(),
            'scope': 'V48 mainland full audit comment workflows; one active comment with configurable persisted read and inter-comment intervals; security cooldown retained; recovery preserves epoch and cutoff; append-only full events and per-comment timelines; recipient delivery remains unproven'}

if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: verify_binary.py PATH')
    result = inspect_binary(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
