#!/usr/bin/env python3
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from ds_agent_conformance.benchmark import run_benchmark
from ds_agent_conformance.real_repo import run_real_repo_readiness


ROOT = Path(__file__).resolve().parents[1]
PACKET_DIR = ROOT / "artifacts" / "ecosystem-packet"


def main() -> int:
    PACKET_DIR.mkdir(parents=True, exist_ok=True)
    benchmark = run_benchmark(ROOT, repetitions=5)
    real_repo = run_real_repo_readiness(ROOT)
    draft_paths = sorted((ROOT / "artifacts" / "drafts").glob("*.md"))
    draft_rel = [str(path.relative_to(ROOT)) for path in draft_paths]

    target_priority = [
        {
            "rank": 1,
            "target_id": "deepseek-tui",
            "reason": "Strongest fit: native runtime API, durable thread/turn/item model, tool execution, cache telemetry, and explicit mode boundaries.",
            "recommended_action": "Proposal issue published for CodeWhale; wait for maintainer fit signal before any target-code PR or follow-up outreach.",
        },
        {
            "rank": 2,
            "target_id": "reasonix",
            "reason": "Strong fit: cache-first loop and automatic tool-call repair are directly aligned with conformance receipts.",
            "recommended_action": "Prepare a local-only issue draft about tool-call repair lineage and cache evidence receipts.",
        },
        {
            "rank": 3,
            "target_id": "codex-moon-bridge",
            "reason": "High leverage bridge surface, but transformation semantics require careful source recheck before outreach.",
            "recommended_action": "Keep as second-wave dry-run until bridge-specific tool-call fixture exists.",
        },
        {
            "rank": 4,
            "target_id": "claude-code-deepseek-anthropic",
            "reason": "Guide-level fit rather than target repo fit; best used after one native DeepSeek project validates the receipt shape.",
            "recommended_action": "Do not start here unless the goal is guide documentation only.",
        },
    ]

    packet = {
        "schema_id": "ds-compatible.deepseek-ecosystem-readiness-packet/v0",
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "status": "proposal_published_monitoring"
        if benchmark["status"] == "pass" and real_repo["status"] == "pass" and draft_paths
        else "blocked",
        "local_gates": {
            "benchmark_status": benchmark["status"],
            "real_repo_dry_run_status": real_repo["status"],
            "draft_count": len(draft_paths),
            "publication_status": real_repo.get("publication_status", "not_published"),
            "published_issue_url": real_repo.get("published_issue_url"),
        },
        "metrics": {
            "synthetic_positive_pass_rate": benchmark["classification"]["positive_pass_rate"],
            "synthetic_negative_rejection_rate": benchmark["classification"]["negative_rejection_rate"],
            "synthetic_diagnostic_localization_rate": benchmark["classification"][
                "diagnostic_localization_rate"
            ],
            "synthetic_invariant_coverage_rate": benchmark["invariant_coverage"]["coverage_rate"],
            "real_repo_target_count": real_repo["target_count"],
            "real_repo_issue_count": real_repo["metrics"]["issue_count"],
            "real_repo_fix_suggestion_count": real_repo["metrics"]["fix_suggestion_count"],
            "real_repo_mean_actionability_score": real_repo["metrics"][
                "mean_actionability_score"
            ],
            "real_repo_mean_review_time_reduction_rate": real_repo["metrics"][
                "mean_review_time_reduction_rate"
            ],
        },
        "target_priority": target_priority,
        "drafts": draft_rel,
        "claim_ceiling": [
            "proposal published",
            "readiness packet only",
            "not adoption evidence",
            "not external product optimization evidence",
            "not DeepSeek endorsement",
            "not compatibility certification",
        ],
        "user_approval_required_for": [
            "opening follow-up external issue",
            "posting unprompted follow-up comment",
            "opening pull request",
            "posting to awesome-deepseek-agent",
            "claiming real product optimization",
            "claiming adoption or major significance",
        ],
        "next_recommended_slice": "Monitor CodeWhale issue #2556 and prepare local protocol fixture/receipt-builder design only. No target-code PR or follow-up outreach without maintainer signal and a new owner gate.",
    }
    packet_path = PACKET_DIR / "readiness-packet.json"
    packet_path.write_text(json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (PACKET_DIR / "README.md").write_text(_render_readme(packet), encoding="utf-8")
    print(f"wrote ecosystem packet to {PACKET_DIR}")
    return 0 if packet["status"] == "proposal_published_monitoring" else 1


def _render_readme(packet: dict) -> str:
    lines = [
        "# DeepSeek Ecosystem Readiness Packet",
        "",
        f"Status: `{packet['status']}`",
        "",
        "This packet records a published proposal issue. It is not adoption evidence,",
        "DeepSeek endorsement, compatibility certification, or external",
        "product-optimization evidence.",
        "",
        "## Metrics",
        "",
    ]
    for key, value in packet["metrics"].items():
        lines.append(f"- `{key}`: {value}")
    lines.extend(["", "## Target Priority", ""])
    for target in packet["target_priority"]:
        lines.extend(
            [
                f"### {target['rank']}. {target['target_id']}",
                "",
                target["reason"],
                "",
                f"Recommended action: {target['recommended_action']}",
                "",
            ]
        )
    lines.extend(
        [
            "## Drafts",
            "",
            *[f"- `{path}`" for path in packet["drafts"]],
            "",
            "## Approval Boundary",
            "",
            *[f"- {item}" for item in packet["user_approval_required_for"]],
            "",
        ]
    )
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
