#!/usr/bin/env python3
from __future__ import annotations

import re
from pathlib import Path

from ds_agent_conformance.real_repo import load_real_repo_dry_runs, validate_real_repo_dry_run


ROOT = Path(__file__).resolve().parents[1]
DRAFT_DIR = ROOT / "artifacts" / "drafts"


def main() -> int:
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for payload in load_real_repo_dry_runs(ROOT):
        validation = validate_real_repo_dry_run(payload)
        if validation["status"] != "pass":
            print(f"skip {payload.get('target', {}).get('target_id')}: validation failed")
            continue
        target = payload["target"]
        target_id = target["target_id"]
        path = DRAFT_DIR / f"{_slug(target_id)}-dry-run-note.md"
        path.write_text(_render_draft(payload, validation), encoding="utf-8")
        written.append(path)

    index = DRAFT_DIR / "README.md"
    index.write_text(
        "\n".join(
            [
                "# Local Drafts",
                "",
                "These are local-only dry-run notes. They are not published issues,",
                "PRs, adoption evidence, DeepSeek endorsement, compatibility claims,",
                "or product-optimization evidence.",
                "",
                *[f"- [{path.name}](./{path.name})" for path in written],
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"wrote {len(written)} drafts to {DRAFT_DIR}")
    return 0


def _render_draft(payload: dict, validation: dict) -> str:
    target = payload["target"]
    metrics = validation["metrics"]
    has_published_proposal = target.get("target_id") == "deepseek-tui"
    status_lines = (
        [
            "Status: local dry-run record. Publication is tracked separately in",
            "`artifacts/outreach/publication-receipt-2026-06-01.json`.",
        ]
        if has_published_proposal
        else [
            "Status: local draft only. Do not publish without a fresh source check,",
            "maintainer-specific review, and explicit user approval.",
        ]
    )
    outreach_claim = (
        "- proposal publication tracked separately"
        if has_published_proposal
        else "- not outreach"
    )
    side_effect_line = (
        "Side effects for this dry-run record: none. No provider call, tool execution, "
        "target write, or memory backend write occurred. External proposal publication "
        "is recorded separately at https://github.com/Hmbown/CodeWhale/issues/2556."
        if has_published_proposal
        else "Side effects: none. No provider call, tool execution, target write, memory backend write, publication, or outreach occurred."
    )
    advisory_checks = [
        check
        for check in payload["checks"]
        if check.get("status") in {"advisory_gap", "not_observed"}
    ]
    lines = [
        f"# {target['name']} Local Dry-Run Note",
        "",
        *status_lines,
        "",
        "Claim ceiling:",
        "",
        "- read-only real repo dry-run",
        "- not external product optimization evidence",
        "- not adoption evidence",
        outreach_claim,
        "- not DeepSeek endorsement",
        "",
        "Source refs:",
        "",
        *[f"- {source_ref}" for source_ref in payload["source_refs"]],
        "",
        "Observed public facts:",
        "",
        *[f"- {fact}" for fact in payload["observed_facts"]],
        "",
        "Potential conformance additions:",
        "",
    ]
    for check in advisory_checks:
        lines.extend(
            [
                f"- `{check['name']}` ({check['status']}): {check['suggestion']}",
            ]
        )
    lines.extend(
        [
            "",
            "Dry-run metrics:",
            "",
            f"- issue_count: {metrics['issue_count']}",
            f"- fix_suggestion_count: {metrics['fix_suggestion_count']}",
            f"- review_time_reduction_rate_proxy: {metrics['review_time_reduction_rate']}",
            f"- maintainer_actionability_score_proxy: {metrics['maintainer_actionability_score']}",
            f"- source_refs_preservation_rate: {metrics['source_refs_preservation_rate']}",
            f"- rollback_action_boundary_preserved: {metrics['rollback_action_boundary_preserved']}",
            "",
            side_effect_line,
            "",
        ]
    )
    return "\n".join(lines)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


if __name__ == "__main__":
    raise SystemExit(main())
