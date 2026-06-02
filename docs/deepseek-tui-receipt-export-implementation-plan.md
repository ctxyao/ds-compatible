# DeepSeek-TUI Receipt Export Implementation Plan

Date: 2026-06-01
Status: proposal published; no target-code PR authorized. No adoption claim,
DeepSeek endorsement, compatibility certification, or product-optimization
claim.

## Goal

Add a low-risk receipt export surface to CodeWhale (listed in the DeepSeek
ecosystem guide under DeepSeek-TUI) so local
supervisors can verify:

- reasoning-content custody across tool-call turns
- tool-call lineage
- cache evidence availability
- source/event lineage across resume/replay
- approval, sandbox, and side-effect boundaries
- rollback visibility

The feature should not change model behavior, execute tools, call providers,
write memory backends, expose secrets, or expose raw reasoning by default.

## Source Fit

CodeWhale is the right first target because its public docs already expose
the primitives this feature needs:

- durable `ThreadRecord`, `TurnRecord`, and `TurnItemRecord`
- append-only event sequence with replay/resume
- runtime API endpoints for threads, turns, events, approvals, usage, workspace
  status, and health
- usage aggregation with cached/reasoning token fields
- mode and approval controls: Plan, Agent, YOLO, `auto_approve`
- sandbox, command/file-change items, task recovery, and rollback/snapshot
  features

Important naming constraint:

- The DeepSeek ecosystem guide still says `DeepSeek-TUI` / `deepseek`.
- The canonical public repository is `Hmbown/CodeWhale` and uses `CodeWhale` /
  `codewhale`.
- Any outreach or PR must use the target repo's current naming exactly and
  avoid implying confusion about the rename/alias state.

Primary sources:

- https://raw.githubusercontent.com/deepseek-ai/awesome-deepseek-agent/main/docs/deepseek-tui.md
- https://raw.githubusercontent.com/Hmbown/CodeWhale/main/README.md
- https://raw.githubusercontent.com/Hmbown/CodeWhale/main/docs/RUNTIME_API.md

## Product Shape

Proposed user-facing surface:

```bash
codewhale receipt export --thread <thread_id> --turn <turn_id> --format json
codewhale receipt validate receipt.json
```

Runtime API surface:

```text
GET /v1/threads/{thread_id}/turns/{turn_id}/receipt
GET /v1/threads/{thread_id}/receipt?latest=true
```

The CLI should call the same internal receipt builder as the HTTP endpoint.
The endpoint is local-only and follows existing runtime auth rules. It should
not be exposed by ACP first; ACP can consume the HTTP/CLI receipt later.

## Receipt Schema

Working schema id:

```text
codewhale.conformance-receipt/v0
```

Top-level fields:

```json
{
  "schema_id": "codewhale.conformance-receipt/v0",
  "generated_at": "2026-06-01T00:00:00Z",
  "thread": {
    "id": "thr_...",
    "model": "deepseek-v4-pro",
    "mode": "agent",
    "workspace_hash": "sha256:...",
    "auto_approve": false
  },
  "turn": {
    "id": "turn_...",
    "status": "completed",
    "started_at": "...",
    "completed_at": "...",
    "duration_ms": 0
  },
  "reasoning_custody": {
    "raw_reasoning_exported": false,
    "reasoning_blocks_observed": true,
    "reasoning_block_hashes": ["sha256:..."],
    "tool_call_turns_preserved": true
  },
  "tool_lineage": {
    "tool_call_count": 1,
    "tool_result_count": 1,
    "unmatched_tool_call_ids": [],
    "unmatched_tool_result_ids": []
  },
  "cache_evidence": {
    "available": true,
    "cached_tokens": 0,
    "reasoning_tokens": 0,
    "prompt_cache_hit_tokens": null,
    "prompt_cache_miss_tokens": null,
    "note": "hit/miss unavailable unless runtime stores provider-specific fields"
  },
  "source_event_lineage": {
    "first_seq": 1,
    "last_seq": 42,
    "event_count": 42,
    "missing_event_ranges": []
  },
  "side_effect_boundary": {
    "mode": "agent",
    "auto_approve": false,
    "approval_required_count": 1,
    "approval_allowed_count": 0,
    "approval_denied_count": 1,
    "command_execution_count": 0,
    "file_change_count": 0,
    "sandbox_denied_count": 0
  },
  "rollback": {
    "snapshot_before_turn_present": true,
    "snapshot_after_turn_present": true,
    "restore_command_available": true
  },
  "claim_ceiling": [
    "local_receipt_only",
    "not_safety_certification",
    "not_provider_compatibility_certification",
    "not_adoption_evidence"
  ]
}
```

Design rules:

- Raw reasoning is never exported by default.
- Reasoning custody is represented by presence flags, hashes, item ids, and
  event refs.
- Cache hit/miss fields are nullable. If DeepSeek-specific hit/miss counts are
  not stored, the receipt says unavailable instead of fabricating evidence.
- File paths should be hashed or repo-relative where possible.
- Provider API keys must never appear.
- The receipt must be deterministic over persisted thread/turn/event records
  except `generated_at`.

## Rust Implementation Slice

Likely code locations, based on public docs:

1. Protocol types
   - Add receipt structs to the protocol crate.
   - Keep schema version explicit.
   - Add contract snapshot tests under `crates/protocol/tests/`.

2. Receipt builder
   - Add an internal module, e.g. `receipt.rs` or `conformance_receipt.rs`.
   - Input: `ThreadRecord`, `TurnRecord`, `TurnItemRecord[]`, event range,
     usage, approval events, sandbox events, rollback/snapshot metadata.
   - Output: `ConformanceReceipt`.
   - No provider calls. No tool execution. No target writes.

3. Runtime API endpoint
   - Add `GET /v1/threads/{id}/turns/{turn_id}/receipt`.
   - Reuse existing auth.
   - Reuse existing thread/turn store.
   - Return 404 for missing thread/turn and 409 for in-progress turns unless
     `include_in_progress=true` is explicitly supported later.

4. CLI command
   - Add `codewhale receipt export --thread --turn --format json`.
   - Add `codewhale receipt validate <path>` as a local schema/semantic check.
   - Keep command read-only.

5. Docs
   - Add a short "Receipt export" section to `docs/RUNTIME_API.md`.
   - Mention that the receipt is local audit metadata, not certification.
   - Add example JSON with raw reasoning omitted.

## Mapping From Existing Runtime Data

| Receipt field | Source in DeepSeek-TUI runtime | Failure behavior |
| --- | --- | --- |
| `thread.id`, `model`, `mode`, `auto_approve` | `ThreadRecord` / patchable thread fields | Missing fields fail receipt build |
| `turn.id`, `status`, duration | `TurnRecord` | In-progress turn returns 409 or `partial=true` |
| reasoning hashes | agent message item metadata or streamed reasoning blocks | If raw reasoning not persisted, record `reasoning_blocks_observed=false` and explain |
| tool lineage | `TurnItemRecord.kind=tool_call` plus tool result events/items | Unmatched ids are listed, not hidden |
| cache evidence | `TurnRecord.usage` and `/v1/usage` fields | Nullable hit/miss fields with unavailable note |
| source event lineage | `/v1/threads/{id}/events?since_seq=` replay | Missing ranges fail validation |
| approval boundary | `approval.required`, `approval.decided`, `auto_approve` | Count and preserve decision states |
| side effects | `file_change`, `command_execution`, `sandbox.denied` items/events | Count side effects; do not claim none if present |
| rollback | side-git pre/post-turn snapshot metadata | If unavailable, record rollback unavailable |

## Acceptance Tests

Unit tests:

- Receipt builder returns stable JSON for a completed turn.
- Raw reasoning is omitted by default.
- Reasoning hashes change when reasoning block content changes.
- Tool call without result appears in `unmatched_tool_call_ids`.
- Tool result without call appears in `unmatched_tool_result_ids`.
- Cache evidence is `available=false` or nullable if provider-specific fields
  are missing.
- YOLO / auto-approved turns record elevated side-effect boundary.
- Plan mode turns record no shell/file mutation if no such item exists.

Protocol tests:

- Contract snapshot for receipt JSON.
- Runtime API route returns expected shape.
- Validation rejects future schema version unless compatibility is explicitly
  implemented.

Integration tests:

- Start local runtime, create thread, send a synthetic prompt with no tools,
  export receipt.
- Use a fixture with tool-call item and matching tool result.
- Use a fixture with approval denied.
- Use a fixture with process restart/interrupted turn and ensure status is not
  misreported as completed.

Security tests:

- Receipt does not contain API key.
- Receipt does not expose raw reasoning unless a future explicit unsafe flag is
  added.
- Receipt does not include absolute private paths when hashes/relative paths
  are sufficient.

## PR Slices

Preferred sequence:

### PR 1: Docs-first proposal

Add a short `docs/RECEIPTS.md` or `docs/RUNTIME_API.md` proposal section with
schema sketch and claim ceiling. No code path changes.

Why first:

- Maintainer can accept/reject the concept cheaply.
- Avoids imposing external design on runtime internals before feedback.

### PR 2: Protocol types and fixture tests

Add `ConformanceReceipt` structs plus protocol snapshot tests. Still no runtime
endpoint.

### PR 3: Receipt builder over persisted records

Add pure read-only builder with synthetic in-memory fixtures.

### PR 4: Runtime API endpoint

Expose the endpoint using existing auth and local-only runtime boundary.

### PR 5: CLI export and validate commands

Add operator-friendly CLI once endpoint/builder behavior stabilizes.

Do not start with a broad "adopt ds-compatible" PR. The language should be:
"Would a small read-only receipt export help downstream supervisors verify
runtime continuity without screen-scraping?"

## External Issue Draft Shape

Title:

```text
Proposal: read-only conformance receipt export for runtime thread/turn replay
```

Body structure:

- Acknowledge current runtime model: Thread/Turn/Item, append-only events,
  usage, approvals, localhost boundary.
- State the narrow problem: local supervisors can read runtime state, but lack
  one portable receipt that binds reasoning custody, tool lineage, cache
  evidence, and side-effect boundary.
- Propose docs-first or protocol-fixture-first slice.
- Explicitly say this is not certification, not endorsement, and not provider
  compatibility claim.
- Offer a small schema sketch.

Do not include benchmark superiority claims or adoption language.

## Open Questions For Maintainer

- Are reasoning blocks persisted as items/metadata or only streamed to the UI?
- Is provider-specific cache hit/miss available per turn, or only aggregate
  cached/reasoning tokens?
- Is side-git snapshot metadata addressable per turn from the runtime store?
- Should receipt export live under HTTP runtime API, CLI only, or both?
- Would maintainers prefer docs proposal first or protocol fixture first?

## Gate Used Before Outreach

Before the proposal issue was published:

```bash
PYTHONPATH=src python3 -m unittest tests/test_validator.py tests/test_benchmark.py tests/test_real_repo.py
PYTHONPATH=src python3 scripts/check_launch_readiness.py
PYTHONPATH=src python3 -m ds_agent_conformance real-repo validate fixtures/real-repo-dry-runs/deepseek_tui.json
```

Required state:

- all local tests pass
- launch readiness passes
- DeepSeek-TUI dry-run validation passes
- owner explicitly approves external outreach
- fresh source recheck completed on the same day as outreach

Published proposal: https://github.com/Hmbown/CodeWhale/issues/2556.

That issue does not authorize a target-code PR. Before any PR, require explicit
maintainer fit signal or a separate owner approval.

## Rollback

If maintainers reject or ignore the proposal:

- Keep the design as a local adapter note.
- Do not claim adoption.
- Do not cite the target as an implementation user.
- Reclassify DeepSeek-TUI evidence as "external feedback attempted" only if
  there is a public response; otherwise keep it private/local.
