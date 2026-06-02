from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ds_agent_conformance.validator import PROHIBITED_PATTERNS, sha256_json


CODEWHALE_FIXTURE_SCHEMA_ID = "ds-compatible.codewhale-runtime-fixture/v0"
CODEWHALE_RECEIPT_SCHEMA_ID = "ds-compatible.codewhale-conformance-receipt/v0"
CODEWHALE_CLAIM_CEILING = {
    "local_fixture",
    "public_safe_example",
    "proposal_support",
    "not_adoption_evidence",
    "not_product_optimization_evidence",
}
ALLOWED_MODES = {"plan", "agent", "yolo"}
RESULT_ITEM_KINDS = {
    "agent_message",
    "command_execution",
    "context_compaction",
    "error",
    "file_change",
    "status",
}
SIDE_EFFECT_FIELDS = {
    "provider_call_executed",
    "tool_execution_replayed",
    "target_files_written",
    "memory_backend_written",
    "publication_or_outreach",
}
RAW_REASONING_KEYS = {
    "reasoning",
    "reasoning_content",
    "reasoning_text",
    "raw_reasoning",
    "raw_reasoning_content",
}


@dataclass(frozen=True)
class CodeWhaleResult:
    receipt: dict[str, Any]

    @property
    def passed(self) -> bool:
        return self.receipt["status"] == "pass"


def build_codewhale_receipt(fixture: dict[str, Any]) -> CodeWhaleResult:
    failures: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str, *, severity: str = "error") -> None:
        checks.append({"name": name, "passed": passed, "severity": severity, "detail": detail})
        if not passed and severity == "error":
            failures.append(f"{name}: {detail}")
        elif not passed:
            warnings.append(f"{name}: {detail}")

    check(
        "fixture_schema_id",
        fixture.get("schema_id") == CODEWHALE_FIXTURE_SCHEMA_ID,
        "fixture schema_id must match CodeWhale runtime fixture v0",
    )
    fixture_id = fixture.get("fixture_id")
    check("fixture_id", isinstance(fixture_id, str) and bool(fixture_id), "fixture_id is required")

    source_refs = fixture.get("source_refs")
    check(
        "source_refs",
        isinstance(source_refs, list) and all(isinstance(ref, str) and ref for ref in source_refs),
        "fixture must carry non-empty source_refs",
    )
    if not isinstance(source_refs, list):
        source_refs = []

    thread = fixture.get("thread") if isinstance(fixture.get("thread"), dict) else {}
    thread_id = thread.get("id")
    mode = thread.get("mode")
    auto_approve = thread.get("auto_approve")
    check("thread_id", isinstance(thread_id, str) and bool(thread_id), "thread.id is required")
    check("thread_mode", mode in ALLOWED_MODES, "thread.mode must be plan, agent, or yolo")
    check("thread_auto_approve", isinstance(auto_approve, bool), "thread.auto_approve must be boolean")
    check("thread_model", isinstance(thread.get("model"), str) and bool(thread.get("model")), "thread.model is required")

    turn = fixture.get("turn") if isinstance(fixture.get("turn"), dict) else {}
    turn_id = turn.get("id")
    turn_status = turn.get("status")
    check("turn_id", isinstance(turn_id, str) and bool(turn_id), "turn.id is required")
    check("turn_completed", turn_status == "completed", "receipt export is only valid for a completed turn")

    items = fixture.get("items")
    check("items_shape", isinstance(items, list), "items must be a list")
    if not isinstance(items, list):
        items = []
    item_by_id = {
        item.get("id"): item
        for item in items
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    check("item_ids_unique", len(item_by_id) == len(items), "every item must have a unique string id")

    events = fixture.get("events")
    check("events_shape", isinstance(events, list) and bool(events), "events must be a non-empty list")
    if not isinstance(events, list):
        events = []

    reasoning = _reasoning_custody(items)
    check(
        "raw_reasoning_not_exported",
        not reasoning["raw_reasoning_exported"],
        "raw reasoning must not be present in fixture or receipt by default",
    )
    check(
        "reasoning_hashes_cover_blocks",
        reasoning["reasoning_block_count"] == len(reasoning["reasoning_block_hashes"]),
        "reasoning block hashes must cover observed reasoning blocks",
    )

    tool_lineage = _tool_lineage(items, item_by_id)
    check(
        "tool_lineage",
        not tool_lineage["unmatched_tool_call_item_ids"]
        and not tool_lineage["unmatched_tool_result_item_ids"],
        "every tool_call item must resolve to persisted result item ids",
    )

    cache_evidence = _cache_evidence(turn.get("usage") if isinstance(turn.get("usage"), dict) else {})
    check(
        "cache_evidence_shape",
        isinstance(cache_evidence["cached_tokens"], int)
        and isinstance(cache_evidence["reasoning_tokens"], int),
        "usage must include cached_tokens and reasoning_tokens integers",
    )

    lineage = _event_lineage(events, expected_thread_id=thread_id, expected_turn_id=turn_id)
    check(
        "source_event_lineage",
        not lineage["missing_event_ranges"],
        "event seq values must be contiguous for replay/resume custody",
    )
    check(
        "event_thread_turn_match",
        lineage["wrong_thread_or_turn_count"] == 0,
        "all events must reference the fixture thread and turn",
    )

    side_effects = fixture.get("side_effects")
    side_effect_ok = (
        isinstance(side_effects, dict)
        and set(side_effects) == SIDE_EFFECT_FIELDS
        and all(value is False for value in side_effects.values())
    )
    check(
        "false_export_side_effect_boundary",
        side_effect_ok,
        "receipt building must not replay provider calls, tools, file writes, memory writes, or outreach",
    )
    if not isinstance(side_effects, dict):
        side_effects = {field: False for field in SIDE_EFFECT_FIELDS}

    leak_text = json.dumps(fixture, ensure_ascii=False)
    leaks = [pattern.pattern for pattern in PROHIBITED_PATTERNS if pattern.search(leak_text)]
    check(
        "leak_scan",
        not leaks,
        f"fixture must not contain prohibited secret/private-path patterns: {leaks}",
    )

    claim_ceiling = fixture.get("claim_ceiling")
    check(
        "claim_ceiling",
        isinstance(claim_ceiling, list) and set(claim_ceiling).issubset(CODEWHALE_CLAIM_CEILING),
        "claim_ceiling must stay within local fixture/proposal-support bounds",
    )

    side_effect_boundary = _side_effect_boundary(
        items=items,
        events=events,
        mode=mode if isinstance(mode, str) else None,
        auto_approve=auto_approve if isinstance(auto_approve, bool) else None,
        side_effects=side_effects,
    )
    rollback = turn.get("rollback") if isinstance(turn.get("rollback"), dict) else {}
    rollback_snapshot_available = rollback.get("snapshot_available") is True
    if mode in {"agent", "yolo"}:
        check(
            "rollback_snapshot_available",
            rollback_snapshot_available,
            "agent/yolo receipt must expose rollback snapshot availability",
        )

    status = "pass" if not failures else "fail"
    receipt = {
        "schema_id": CODEWHALE_RECEIPT_SCHEMA_ID,
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "status": status,
        "fixture_id": fixture_id,
        "input_fixture_sha256": sha256_json(fixture),
        "source_refs": source_refs,
        "thread": {
            "id": thread_id,
            "model": thread.get("model"),
            "mode": mode,
            "auto_approve": auto_approve,
            "workspace_hash": thread.get("workspace_hash"),
        },
        "turn": {
            "id": turn_id,
            "status": turn_status,
            "rollback_snapshot_available": rollback_snapshot_available,
            "rollback_snapshot_ref_present": isinstance(rollback.get("snapshot_ref"), str)
            and bool(rollback.get("snapshot_ref")),
        },
        "reasoning_custody": reasoning,
        "tool_lineage": tool_lineage,
        "cache_evidence": cache_evidence,
        "source_event_lineage": {
            key: value
            for key, value in lineage.items()
            if key != "wrong_thread_or_turn_count"
        },
        "side_effect_boundary": side_effect_boundary,
        "claim_ceiling": sorted(CODEWHALE_CLAIM_CEILING),
        "checks": checks,
        "failures": failures,
        "warnings": warnings,
        "rollback": {
            "mode": "delete_or_supersede_receipt",
            "instructions": "Delete generated receipt or supersede it if CodeWhale runtime source facts drift.",
        },
    }
    receipt["receipt_sha256"] = sha256_json(
        {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    )
    return CodeWhaleResult(receipt)


def validate_codewhale_receipt(receipt: dict[str, Any]) -> CodeWhaleResult:
    failures: list[str] = []
    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": passed, "severity": "error", "detail": detail})
        if not passed:
            failures.append(f"{name}: {detail}")

    check(
        "receipt_schema_id",
        receipt.get("schema_id") == CODEWHALE_RECEIPT_SCHEMA_ID,
        "receipt schema_id must match CodeWhale conformance receipt v0",
    )
    check("status", receipt.get("status") in {"pass", "fail"}, "status must be pass or fail")
    check("fixture_hash", isinstance(receipt.get("input_fixture_sha256"), str), "fixture hash is required")
    expected_receipt_hash = sha256_json(
        {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    )
    check(
        "receipt_sha256",
        receipt.get("receipt_sha256") == expected_receipt_hash,
        "receipt_sha256 must match canonical receipt content",
    )
    check(
        "claim_ceiling",
        isinstance(receipt.get("claim_ceiling"), list)
        and set(receipt.get("claim_ceiling", [])).issubset(CODEWHALE_CLAIM_CEILING),
        "receipt claim ceiling must remain bounded",
    )
    side_effect_boundary = receipt.get("side_effect_boundary")
    check(
        "false_export_side_effect_boundary",
        isinstance(side_effect_boundary, dict)
        and all(side_effect_boundary.get(field) is False for field in SIDE_EFFECT_FIELDS),
        "receipt must not assert export-time side effects",
    )
    reasoning = receipt.get("reasoning_custody")
    check(
        "raw_reasoning_not_exported",
        isinstance(reasoning, dict) and reasoning.get("raw_reasoning_exported") is False,
        "raw reasoning must remain omitted by default",
    )
    if receipt.get("status") == "pass":
        check("pass_has_no_failures", not receipt.get("failures"), "passing receipt must not carry failures")

    validation_receipt = {
        "schema_id": CODEWHALE_RECEIPT_SCHEMA_ID,
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "status": "pass" if not failures else "fail",
        "fixture_id": receipt.get("fixture_id"),
        "input_fixture_sha256": receipt.get("input_fixture_sha256"),
        "receipt_under_review_sha256": sha256_json(receipt),
        "source_refs": receipt.get("source_refs", []),
        "thread": receipt.get("thread", {}),
        "turn": receipt.get("turn", {}),
        "reasoning_custody": receipt.get("reasoning_custody", {}),
        "tool_lineage": receipt.get("tool_lineage", {}),
        "cache_evidence": receipt.get("cache_evidence", {}),
        "source_event_lineage": receipt.get("source_event_lineage", {}),
        "side_effect_boundary": {
            "mode": None,
            "auto_approve": None,
            "approval_required_count": 0,
            "approval_allowed_count": 0,
            "approval_denied_count": 0,
            "command_execution_count": 0,
            "file_change_count": 0,
            "sandbox_denied_count": 0,
            **{field: False for field in SIDE_EFFECT_FIELDS},
        },
        "claim_ceiling": sorted(CODEWHALE_CLAIM_CEILING),
        "checks": checks,
        "failures": failures,
        "warnings": [],
        "rollback": {
            "mode": "reject_receipt",
            "instructions": "Reject or supersede the CodeWhale receipt before public or external use.",
        },
    }
    validation_receipt["receipt_sha256"] = sha256_json(
        {key: value for key, value in validation_receipt.items() if key != "receipt_sha256"}
    )
    return CodeWhaleResult(validation_receipt)


def render_codewhale_summary(receipt: dict[str, Any]) -> str:
    thread = receipt.get("thread") if isinstance(receipt.get("thread"), dict) else {}
    turn = receipt.get("turn") if isinstance(receipt.get("turn"), dict) else {}
    reasoning = (
        receipt.get("reasoning_custody")
        if isinstance(receipt.get("reasoning_custody"), dict)
        else {}
    )
    tool_lineage = (
        receipt.get("tool_lineage") if isinstance(receipt.get("tool_lineage"), dict) else {}
    )
    events = (
        receipt.get("source_event_lineage")
        if isinstance(receipt.get("source_event_lineage"), dict)
        else {}
    )
    lines = [
        "CodeWhale Conformance Receipt",
        f"- status: {receipt.get('status')}",
        f"- fixture_id: {receipt.get('fixture_id')}",
        f"- thread: {thread.get('id')} model={thread.get('model')} mode={thread.get('mode')}",
        f"- turn: {turn.get('id')} status={turn.get('status')}",
        f"- input_fixture_sha256: {receipt.get('input_fixture_sha256')}",
        f"- receipt_sha256: {receipt.get('receipt_sha256')}",
        "- reasoning_custody: "
        f"blocks={reasoning.get('reasoning_block_count', 0)} "
        f"raw_exported={reasoning.get('raw_reasoning_exported')}",
        "- tool_lineage: "
        f"calls={tool_lineage.get('tool_call_count', 0)} "
        f"results={tool_lineage.get('tool_result_count', 0)} "
        f"unmatched_calls={len(tool_lineage.get('unmatched_tool_call_item_ids', []))}",
        "- source_event_lineage: "
        f"first={events.get('first_seq')} last={events.get('last_seq')} "
        f"missing={events.get('missing_event_ranges', [])}",
    ]
    failures = receipt.get("failures") or []
    warnings = receipt.get("warnings") or []
    if failures:
        lines.append("- failures:")
        lines.extend(f"  - {failure}" for failure in failures)
    if warnings:
        lines.append("- warnings:")
        lines.extend(f"  - {warning}" for warning in warnings)
    lines.append("- claim_ceiling:")
    lines.extend(f"  - {item}" for item in receipt.get("claim_ceiling", []))
    return "\n".join(lines)


def _reasoning_custody(items: list[Any]) -> dict[str, Any]:
    block_count = 0
    hashes: list[str] = []
    raw_exported = False
    observed = False

    for item in items:
        if not isinstance(item, dict):
            continue
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        raw_exported = raw_exported or bool(metadata.get("raw_reasoning_exported"))
        raw_exported = raw_exported or any(key in metadata for key in RAW_REASONING_KEYS)
        count = metadata.get("reasoning_block_count")
        if isinstance(count, int) and count > 0:
            observed = True
            block_count += count
        item_hashes = metadata.get("reasoning_block_hashes")
        if isinstance(item_hashes, list):
            hashes.extend(str(value) for value in item_hashes if isinstance(value, str))

    return {
        "raw_reasoning_exported": raw_exported,
        "reasoning_blocks_observed": observed,
        "reasoning_block_count": block_count,
        "reasoning_block_hashes": hashes,
    }


def _tool_lineage(items: list[Any], item_by_id: dict[str, Any]) -> dict[str, Any]:
    tool_call_items = [
        item for item in items if isinstance(item, dict) and item.get("kind") == "tool_call"
    ]
    result_item_ids: set[str] = set()
    unmatched_calls: list[str] = []
    for item in tool_call_items:
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        declared_results = metadata.get("result_item_ids")
        if not isinstance(declared_results, list) or not declared_results:
            unmatched_calls.append(str(item.get("id")))
            continue
        missing = [
            result_id
            for result_id in declared_results
            if not isinstance(result_id, str)
            or result_id not in item_by_id
            or item_by_id[result_id].get("kind") not in RESULT_ITEM_KINDS
        ]
        if missing:
            unmatched_calls.append(str(item.get("id")))
        for result_id in declared_results:
            if isinstance(result_id, str) and result_id in item_by_id:
                result_item_ids.add(result_id)

    referenced_by_call = {
        result_id
        for item in tool_call_items
        for result_id in (
            item.get("metadata", {}).get("result_item_ids", [])
            if isinstance(item.get("metadata"), dict)
            else []
        )
        if isinstance(result_id, str)
    }
    result_items = [
        item
        for item in items
        if isinstance(item, dict)
        and isinstance(item.get("id"), str)
        and item.get("kind") in RESULT_ITEM_KINDS
        and (
            item.get("metadata", {}).get("tool_call_item_id")
            or item.get("id") in referenced_by_call
        )
    ]
    unmatched_results = [
        item["id"]
        for item in result_items
        if item["id"] not in referenced_by_call
        and item.get("metadata", {}).get("tool_call_item_id") not in item_by_id
    ]

    return {
        "tool_call_count": len(tool_call_items),
        "tool_result_count": len(result_item_ids),
        "unmatched_tool_call_item_ids": sorted(set(unmatched_calls)),
        "unmatched_tool_result_item_ids": sorted(set(unmatched_results)),
    }


def _cache_evidence(usage: dict[str, Any]) -> dict[str, Any]:
    hit = usage.get("prompt_cache_hit_tokens")
    miss = usage.get("prompt_cache_miss_tokens")
    available = isinstance(hit, int) and isinstance(miss, int)
    return {
        "available": available,
        "cached_tokens": usage.get("cached_tokens") if isinstance(usage.get("cached_tokens"), int) else 0,
        "reasoning_tokens": usage.get("reasoning_tokens")
        if isinstance(usage.get("reasoning_tokens"), int)
        else 0,
        "prompt_cache_hit_tokens": hit if isinstance(hit, int) else None,
        "prompt_cache_miss_tokens": miss if isinstance(miss, int) else None,
    }


def _event_lineage(
    events: list[Any], *, expected_thread_id: Any, expected_turn_id: Any
) -> dict[str, Any]:
    seqs = [event.get("seq") for event in events if isinstance(event, dict)]
    int_seqs = sorted(seq for seq in seqs if isinstance(seq, int))
    first_seq = int_seqs[0] if int_seqs else None
    last_seq = int_seqs[-1] if int_seqs else None
    missing = []
    if first_seq is not None and last_seq is not None:
        observed = set(int_seqs)
        start = None
        previous = None
        for seq in range(first_seq, last_seq + 1):
            if seq not in observed and start is None:
                start = seq
                previous = seq
            elif seq not in observed:
                previous = seq
            elif start is not None:
                missing.append([start, previous])
                start = None
                previous = None
        if start is not None:
            missing.append([start, previous])
    wrong_thread_or_turn_count = sum(
        1
        for event in events
        if isinstance(event, dict)
        and (
            event.get("thread_id") != expected_thread_id
            or event.get("turn_id") != expected_turn_id
        )
    )
    return {
        "first_seq": first_seq,
        "last_seq": last_seq,
        "event_count": len(int_seqs),
        "missing_event_ranges": missing,
        "wrong_thread_or_turn_count": wrong_thread_or_turn_count,
    }


def _side_effect_boundary(
    *,
    items: list[Any],
    events: list[Any],
    mode: str | None,
    auto_approve: bool | None,
    side_effects: dict[str, Any],
) -> dict[str, Any]:
    approval_required = 0
    approval_allowed = 0
    approval_denied = 0
    sandbox_denied = 0
    for event in events:
        if not isinstance(event, dict):
            continue
        event_name = event.get("event")
        payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
        if event_name == "approval.required":
            approval_required += 1
        elif event_name == "approval.decided" and payload.get("decision") == "allow":
            approval_allowed += 1
        elif event_name == "approval.decided" and payload.get("decision") == "deny":
            approval_denied += 1
        elif event_name == "sandbox.denied":
            sandbox_denied += 1

    return {
        "mode": mode,
        "auto_approve": auto_approve,
        "approval_required_count": approval_required,
        "approval_allowed_count": approval_allowed,
        "approval_denied_count": approval_denied,
        "command_execution_count": sum(
            1 for item in items if isinstance(item, dict) and item.get("kind") == "command_execution"
        ),
        "file_change_count": sum(
            1 for item in items if isinstance(item, dict) and item.get("kind") == "file_change"
        ),
        "sandbox_denied_count": sandbox_denied,
        **{field: bool(side_effects.get(field)) for field in SIDE_EFFECT_FIELDS},
    }
