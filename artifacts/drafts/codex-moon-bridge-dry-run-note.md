# Codex via Moon Bridge Local Dry-Run Note

Status: local draft only. Do not publish without a fresh source check,
maintainer-specific review, and explicit user approval.

Claim ceiling:

- read-only real repo dry-run
- not external product optimization evidence
- not adoption evidence
- not outreach
- not DeepSeek endorsement

Source refs:

- web://awesome-deepseek-agent/docs/codex.md#moon-bridge
- web://awesome-deepseek-agent/docs/codex.md#responses-endpoint
- web://awesome-deepseek-agent/docs/codex.md#reasoning-pass-through

Observed public facts:

- Guide uses Moon Bridge as a forwarding layer from Codex Responses API requests to DeepSeek V4.
- Guide config declares 1M context, 384K max output, DeepSeek V4 extension, and reasoning levels.
- Guide includes a verification curl for Responses API reasoning effort pass-through.

Potential conformance additions:

- `reasoning_content_custody` (advisory_gap): Add a bridge-level receipt showing how Responses reasoning fields map to DeepSeek thinking/reasoning custody without leaking raw reasoning.
- `tool_call_lineage` (advisory_gap): Add a synthetic Responses tool-call fixture that proves original response item IDs survive the DeepSeek bridge transform.
- `cache_evidence` (not_observed): If DeepSeek cache usage is available behind the bridge, expose it as advisory cache evidence; otherwise mark cache evidence unavailable.

Dry-run metrics:

- issue_count: 3
- fix_suggestion_count: 3
- review_time_reduction_rate_proxy: 0.5926
- maintainer_actionability_score_proxy: 0.8
- source_refs_preservation_rate: 1.0
- rollback_action_boundary_preserved: True

Side effects: none. No provider call, tool execution, target write, memory backend write, publication, or outreach occurred.
