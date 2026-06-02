# DeepSeek Ecosystem Readiness Packet

Status: `proposal_published_monitoring`

This packet records a published proposal issue. It is not adoption evidence,
DeepSeek endorsement, compatibility certification, or external
product-optimization evidence.

## Metrics

- `synthetic_positive_pass_rate`: 1.0
- `synthetic_negative_rejection_rate`: 1.0
- `synthetic_diagnostic_localization_rate`: 1.0
- `synthetic_invariant_coverage_rate`: 1.0
- `real_repo_target_count`: 4
- `real_repo_issue_count`: 11
- `real_repo_fix_suggestion_count`: 11
- `real_repo_mean_actionability_score`: 0.82
- `real_repo_mean_review_time_reduction_rate`: 0.6157

## Target Priority

### 1. deepseek-tui

Strongest fit: native runtime API, durable thread/turn/item model, tool execution, cache telemetry, and explicit mode boundaries.

Recommended action: Proposal issue published for CodeWhale; wait for maintainer fit signal before any target-code PR or follow-up outreach.

### 2. reasonix

Strong fit: cache-first loop and automatic tool-call repair are directly aligned with conformance receipts.

Recommended action: Prepare a local-only issue draft about tool-call repair lineage and cache evidence receipts.

### 3. codex-moon-bridge

High leverage bridge surface, but transformation semantics require careful source recheck before outreach.

Recommended action: Keep as second-wave dry-run until bridge-specific tool-call fixture exists.

### 4. claude-code-deepseek-anthropic

Guide-level fit rather than target repo fit; best used after one native DeepSeek project validates the receipt shape.

Recommended action: Do not start here unless the goal is guide documentation only.

## Drafts

- `artifacts/drafts/README.md`
- `artifacts/drafts/claude-code-deepseek-anthropic-dry-run-note.md`
- `artifacts/drafts/codex-moon-bridge-dry-run-note.md`
- `artifacts/drafts/deepseek-tui-dry-run-note.md`
- `artifacts/drafts/reasonix-dry-run-note.md`

## Approval Boundary

- opening follow-up external issue
- posting unprompted follow-up comment
- opening pull request
- posting to awesome-deepseek-agent
- claiming real product optimization
- claiming adoption or major significance
