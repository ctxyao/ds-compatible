# CodeWhale Local Dry-Run Note

Status: local dry-run record. Publication is tracked separately in
`artifacts/outreach/publication-receipt-2026-06-01.json`.

Claim ceiling:

- read-only real repo dry-run
- not external product optimization evidence
- not adoption evidence
- proposal publication tracked separately
- not DeepSeek endorsement

Source refs:

- web://awesome-deepseek-agent/docs/deepseek-tui.md#runtime-api
- web://github/Hmbown/CodeWhale/docs/RUNTIME_API.md#thread-turn-item
- web://github/Hmbown/CodeWhale#readme

Observed public facts:

- Guide describes DeepSeek-TUI as DeepSeek-V4 terminal coding assistant with sandboxed tools, MCP, sub-agents, RLM, 1M context, and HTTP runtime API.
- Runtime API public page describes durable Thread/Turn/Item records and append-only events for replay/resume.
- CodeWhale README public page describes reasoning-block streaming, live cache/cost tracking, mode separation, session save/resume, side-git rollback, sub-agents, and tool execution.

Potential conformance additions:

- `reasoning_content_custody` (advisory_gap): Expose a read-only receipt export that records whether reasoning blocks attached to tool-call turns were preserved across resume/replay.
- `cache_evidence` (advisory_gap): Map prefix-cache telemetry into a portable CacheEvidenceReceipt with hit/miss fields and no cost-estimator claim.

Dry-run metrics:

- issue_count: 2
- fix_suggestion_count: 2
- review_time_reduction_rate_proxy: 0.64
- maintainer_actionability_score_proxy: 0.88
- source_refs_preservation_rate: 1.0
- rollback_action_boundary_preserved: True

Side effects for this dry-run record: none. No provider call, tool execution, target write, or memory backend write occurred. External proposal publication is recorded separately at https://github.com/Hmbown/CodeWhale/issues/2556.
