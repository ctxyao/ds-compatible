# Claude Code through DeepSeek Anthropic Endpoint Local Dry-Run Note

Status: local draft only. Do not publish without a fresh source check,
maintainer-specific review, and explicit user approval.

Claim ceiling:

- read-only real repo dry-run
- not external product optimization evidence
- not adoption evidence
- not outreach
- not DeepSeek endorsement

Source refs:

- web://awesome-deepseek-agent/docs/claude_code.md#settings-json
- web://awesome-deepseek-agent/docs/claude_code.md#anthropic-base-url
- web://awesome-deepseek-agent/docs/claude_code.md#effort-max

Observed public facts:

- Guide configures Claude Code with DeepSeek Anthropic API base URL.
- Guide sets DeepSeek V4 Pro/Flash 1M model aliases and max effort.
- Guide disables nonessential Claude Code traffic.

Potential conformance additions:

- `reasoning_content_custody` (advisory_gap): Add a local dry-run note explaining which reasoning/thinking fields are observable through the Anthropic-compatible surface and which are not.
- `tool_call_lineage` (not_observed): Add a synthetic tool-call trace fixture before claiming tool lineage compatibility through this endpoint.
- `cache_evidence` (not_observed): Mark DeepSeek cache usage as unavailable through this guide unless the endpoint exposes cache hit/miss usage metadata.

Dry-run metrics:

- issue_count: 3
- fix_suggestion_count: 3
- review_time_reduction_rate_proxy: 0.6111
- maintainer_actionability_score_proxy: 0.76
- source_refs_preservation_rate: 1.0
- rollback_action_boundary_preserved: True

Side effects: none. No provider call, tool execution, target write, memory backend write, publication, or outreach occurred.
