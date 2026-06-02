# Reasonix Local Dry-Run Note

Status: local draft only. Do not publish without a fresh source check,
maintainer-specific review, and explicit user approval.

Claim ceiling:

- read-only real repo dry-run
- not external product optimization evidence
- not adoption evidence
- not outreach
- not DeepSeek endorsement

Source refs:

- web://awesome-deepseek-agent/docs/reasonix.md#cache-first-loop
- web://github/esengine/deepseek-reasonix#readme
- web://esengine.github.io/DeepSeek-Reasonix

Observed public facts:

- Guide describes Reasonix as DeepSeek-native terminal coding agent with cache-first loop, flash-first cost control, and automatic tool-call repair.
- Public repository summary describes prefix-cache stability as a core design goal.
- Guide says Reasonix defaults to DeepSeek-V4-Flash with slash commands to arm Pro or max preset.

Potential conformance additions:

- `reasoning_content_custody` (advisory_gap): Add a dry-run receipt that proves tool-call repair does not drop reasoning-content custody when running in thinking mode.
- `tool_call_lineage` (advisory_gap): Export repaired tool-call lineage as original_call_id, repaired_call_id, tool_result_id, and repair_reason fields.
- `cache_evidence` (advisory_gap): Publish a portable cache evidence summary with hit/miss token fields when available and explicit unavailable state otherwise.

Dry-run metrics:

- issue_count: 3
- fix_suggestion_count: 3
- review_time_reduction_rate_proxy: 0.619
- maintainer_actionability_score_proxy: 0.84
- source_refs_preservation_rate: 1.0
- rollback_action_boundary_preserved: True

Side effects: none. No provider call, tool execution, target write, memory backend write, publication, or outreach occurred.
