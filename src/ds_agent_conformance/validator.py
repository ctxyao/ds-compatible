from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


TRACE_SCHEMA_ID = "ds-compatible.deepseek-agent-trace/v0"
RECEIPT_SCHEMA_ID = "ds-compatible.deepseek-agent-continuity-receipt/v0"
ALLOWED_MODELS = {"deepseek-v4-pro", "deepseek-v4-flash"}
CLAIM_CEILING = {
    "local_strategy",
    "synthetic_fixture",
    "proposed_schema",
    "dry_run_receipt",
    "public_safe_example",
}
PROHIBITED_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bDEEPSEEK_API_KEY\b"),
    re.compile(r"/Users/[^/\s]+/"),
]


@dataclass(frozen=True)
class ValidationResult:
    receipt: dict[str, Any]

    @property
    def passed(self) -> bool:
        return self.receipt["status"] == "pass"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def stable_json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def sha256_json(payload: Any) -> str:
    return hashlib.sha256(stable_json_bytes(payload)).hexdigest()


def validate_trace(trace: dict[str, Any]) -> ValidationResult:
    failures: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str, *, severity: str = "error") -> None:
        checks.append({"name": name, "passed": passed, "severity": severity, "detail": detail})
        if not passed and severity == "error":
            failures.append(f"{name}: {detail}")
        elif not passed:
            warnings.append(f"{name}: {detail}")

    check("trace_schema_id", trace.get("schema_id") == TRACE_SCHEMA_ID, "trace schema_id must match v0")
    check("trace_id", isinstance(trace.get("trace_id"), str) and bool(trace.get("trace_id")), "trace_id is required")

    source = trace.get("source")
    source_refs = source.get("source_refs") if isinstance(source, dict) else None
    check(
        "source_refs",
        isinstance(source_refs, list) and all(isinstance(ref, str) and ref for ref in source_refs),
        "trace must carry non-empty source_refs",
    )

    provider = trace.get("provider")
    provider_ok = isinstance(provider, dict) and provider.get("name") == "deepseek"
    model = provider.get("model") if isinstance(provider, dict) else None
    check("provider", provider_ok, "provider.name must be deepseek")
    check("model", model in ALLOWED_MODELS, "model must be deepseek-v4-pro or deepseek-v4-flash")
    thinking_mode = bool(provider.get("thinking_mode")) if isinstance(provider, dict) else False

    runtime_parameters = trace.get("runtime_parameters") if isinstance(trace.get("runtime_parameters"), dict) else {}
    claimed_effective = runtime_parameters.get("claimed_effective_parameters", [])
    ineffective_claims = sorted({"temperature", "top_p"} & set(claimed_effective if isinstance(claimed_effective, list) else []))
    check(
        "thinking_mode_sampling_claim",
        not (thinking_mode and ineffective_claims),
        f"thinking mode must not claim effective sampling params: {ineffective_claims}",
        severity="warning",
    )

    messages = trace.get("messages")
    check("messages", isinstance(messages, list) and bool(messages), "messages must be a non-empty list")
    if not isinstance(messages, list):
        messages = []

    tool_call_ids: set[str] = set()
    tool_result_ids: set[str] = set()
    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            check(f"message_{index}_shape", False, "message must be an object")
            continue
        role = message.get("role")
        check(
            f"message_{index}_role",
            role in {"system", "user", "assistant", "tool"},
            "role must be system, user, assistant, or tool",
        )

        if role == "assistant" and message.get("tool_calls"):
            tool_calls = message.get("tool_calls")
            check(
                f"message_{index}_tool_calls_shape",
                isinstance(tool_calls, list) and bool(tool_calls),
                "assistant tool_calls must be a non-empty list",
            )
            if isinstance(tool_calls, list):
                for call_index, call in enumerate(tool_calls):
                    call_id = call.get("id") if isinstance(call, dict) else None
                    check(
                        f"message_{index}_tool_call_{call_index}_id",
                        isinstance(call_id, str) and bool(call_id),
                        "tool call id is required",
                    )
                    if isinstance(call_id, str):
                        tool_call_ids.add(call_id)
                    function = call.get("function") if isinstance(call, dict) else None
                    arguments = function.get("arguments") if isinstance(function, dict) else None
                    check(
                        f"message_{index}_tool_call_{call_index}_function",
                        isinstance(function, dict)
                        and isinstance(function.get("name"), str)
                        and isinstance(arguments, dict),
                        "tool call function name and object arguments are required",
                    )
                    if isinstance(function, dict):
                        schema_profile = function.get("strict_schema_profile")
                        check(
                            f"message_{index}_tool_call_{call_index}_strict_schema",
                            schema_profile in {None, "deepseek-supported-subset-v1"},
                            "strict tool schema must use the DeepSeek-supported subset profile",
                        )

            check(
                f"message_{index}_content_key",
                "content" in message,
                "assistant tool-call message must preserve content field",
            )
            check(
                f"message_{index}_reasoning_custody",
                thinking_mode
                and isinstance(message.get("reasoning_content"), str)
                and bool(message.get("reasoning_content")),
                "thinking-mode assistant tool-call message must preserve reasoning_content",
            )

        if role == "tool":
            tool_call_id = message.get("tool_call_id")
            check(
                f"message_{index}_tool_result_lineage",
                isinstance(tool_call_id, str) and tool_call_id in tool_call_ids,
                "tool result must reference a previous assistant tool_call id",
            )
            if isinstance(tool_call_id, str):
                tool_result_ids.add(tool_call_id)

    if tool_call_ids:
        check(
            "tool_call_results",
            tool_call_ids.issubset(tool_result_ids),
            "every synthetic tool call must have a matching tool result in the trace",
        )

    usage = trace.get("usage")
    claims = trace.get("claims") if isinstance(trace.get("claims"), dict) else {}
    cache_observed = bool(claims.get("cache_observed"))
    cache_fields_ok = isinstance(usage, dict) and all(
        isinstance(usage.get(field), int)
        for field in ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens")
    )
    check(
        "cache_evidence",
        (not cache_observed) or cache_fields_ok,
        "cache_observed requires prompt_cache_hit_tokens and prompt_cache_miss_tokens usage fields",
    )

    memory_mutations = trace.get("memory_mutations", [])
    check(
        "memory_mutations_shape",
        isinstance(memory_mutations, list),
        "memory_mutations must be a list when present",
    )
    if isinstance(memory_mutations, list):
        for index, mutation in enumerate(memory_mutations):
            if not isinstance(mutation, dict):
                check(f"memory_mutation_{index}_shape", False, "memory mutation must be an object")
                continue
            mutation_refs = mutation.get("source_refs")
            check(
                f"memory_mutation_{index}_source_refs",
                isinstance(mutation_refs, list) and bool(mutation_refs),
                "memory mutation must have source_refs",
            )
            check(
                f"memory_mutation_{index}_consequence_ceiling",
                isinstance(mutation.get("consequence_ceiling"), str)
                and bool(mutation.get("consequence_ceiling")),
                "memory mutation must have a consequence ceiling",
            )
            rollback = mutation.get("rollback")
            check(
                f"memory_mutation_{index}_rollback",
                isinstance(rollback, dict)
                and rollback.get("mode") in {"delete", "restore", "quarantine", "none_required"},
                "memory mutation must have a rollback mode",
            )

    side_effects = trace.get("side_effects")
    expected_false_effects = [
        "live_provider_call_executed",
        "real_tool_executed",
        "target_files_written",
        "memory_backend_written",
        "publication_or_outreach",
    ]
    side_effects_ok = isinstance(side_effects, dict) and all(
        side_effects.get(effect) is False for effect in expected_false_effects
    )
    check(
        "false_side_effect_boundary",
        side_effects_ok,
        "default conformance traces must keep live/provider/tool/file/memory/publication side effects false",
    )

    leak_text = json.dumps(trace, ensure_ascii=False)
    leaks = [pattern.pattern for pattern in PROHIBITED_PATTERNS if pattern.search(leak_text)]
    check("leak_scan", not leaks, f"trace must not contain prohibited secret/private-path patterns: {leaks}")

    trace_claim_ceiling = trace.get("claim_ceiling")
    claim_ok = isinstance(trace_claim_ceiling, list) and set(trace_claim_ceiling).issubset(
        CLAIM_CEILING
    )
    check("claim_ceiling", claim_ok, "claim_ceiling must stay within local fixture/proposed schema bounds")

    status = "pass" if not failures else "fail"
    receipt = {
        "schema_id": RECEIPT_SCHEMA_ID,
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "status": status,
        "trace_id": trace.get("trace_id"),
        "input_trace_sha256": sha256_json(trace),
        "claim_ceiling": sorted(CLAIM_CEILING),
        "source_refs": source_refs if isinstance(source_refs, list) else [],
        "model": model,
        "thinking_mode": thinking_mode,
        "counts": {
            "messages": len(messages),
            "tool_calls": len(tool_call_ids),
            "tool_results": len(tool_result_ids),
            "memory_mutations": len(memory_mutations) if isinstance(memory_mutations, list) else 0,
            "failures": len(failures),
            "warnings": len(warnings),
        },
        "side_effect_boundary": {
            "live_provider_call_executed": False,
            "real_tool_executed": False,
            "target_files_written": False,
            "memory_backend_written": False,
            "publication_or_outreach": False,
        },
        "checks": checks,
        "failures": failures,
        "warnings": warnings,
        "rollback": {
            "mode": "delete_receipt",
            "instructions": "Delete generated receipt artifacts and supersede public copy if source facts drift.",
        },
    }
    receipt["receipt_sha256"] = sha256_json({k: v for k, v in receipt.items() if k != "receipt_sha256"})
    return ValidationResult(receipt)


def validate_receipt(receipt: dict[str, Any]) -> ValidationResult:
    failures: list[str] = []
    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": passed, "severity": "error", "detail": detail})
        if not passed:
            failures.append(f"{name}: {detail}")

    check("receipt_schema_id", receipt.get("schema_id") == RECEIPT_SCHEMA_ID, "receipt schema_id must match v0")
    check("status", receipt.get("status") in {"pass", "fail"}, "status must be pass or fail")
    check("generated_at", isinstance(receipt.get("generated_at"), str), "generated_at is required")
    check("trace_hash", isinstance(receipt.get("input_trace_sha256"), str), "input_trace_sha256 is required")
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
        and set(receipt.get("claim_ceiling", [])).issubset(CLAIM_CEILING),
        "receipt claim ceiling must remain bounded",
    )
    boundary = receipt.get("side_effect_boundary")
    check(
        "side_effect_boundary",
        isinstance(boundary, dict) and all(value is False for value in boundary.values()),
        "receipt must not assert live side effects in the default path",
    )
    if receipt.get("status") == "pass":
        check("pass_has_no_failures", not receipt.get("failures"), "passing receipt must not carry failures")

    validation_receipt = {
        "schema_id": RECEIPT_SCHEMA_ID,
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "status": "pass" if not failures else "fail",
        "trace_id": receipt.get("trace_id"),
        "input_trace_sha256": receipt.get("input_trace_sha256"),
        "receipt_under_review_sha256": sha256_json(receipt),
        "claim_ceiling": sorted(CLAIM_CEILING),
        "source_refs": receipt.get("source_refs", []),
        "model": receipt.get("model"),
        "thinking_mode": receipt.get("thinking_mode"),
        "counts": {
            "messages": 0,
            "tool_calls": 0,
            "tool_results": 0,
            "memory_mutations": 0,
            "failures": len(failures),
            "warnings": 0,
        },
        "side_effect_boundary": {
            "live_provider_call_executed": False,
            "real_tool_executed": False,
            "target_files_written": False,
            "memory_backend_written": False,
            "publication_or_outreach": False,
        },
        "checks": checks,
        "failures": failures,
        "warnings": [],
        "rollback": {
            "mode": "reject_receipt",
            "instructions": "Reject or supersede the receipt before public or external use.",
        },
    }
    validation_receipt["receipt_sha256"] = sha256_json(
        {k: v for k, v in validation_receipt.items() if k != "receipt_sha256"}
    )
    return ValidationResult(validation_receipt)


def render_summary(receipt: dict[str, Any]) -> str:
    lines = [
        "DeepSeek Agent Continuity Receipt",
        f"- status: {receipt.get('status')}",
        f"- trace_id: {receipt.get('trace_id')}",
        f"- model: {receipt.get('model')}",
        f"- thinking_mode: {receipt.get('thinking_mode')}",
        f"- input_trace_sha256: {receipt.get('input_trace_sha256')}",
        f"- receipt_sha256: {receipt.get('receipt_sha256')}",
    ]
    counts = receipt.get("counts") if isinstance(receipt.get("counts"), dict) else {}
    lines.append(
        "- counts: "
        f"messages={counts.get('messages', 0)}, "
        f"tool_calls={counts.get('tool_calls', 0)}, "
        f"tool_results={counts.get('tool_results', 0)}, "
        f"memory_mutations={counts.get('memory_mutations', 0)}, "
        f"failures={counts.get('failures', 0)}, "
        f"warnings={counts.get('warnings', 0)}"
    )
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
    lines.append("- side_effect_boundary: all false in default path")
    return "\n".join(lines)
