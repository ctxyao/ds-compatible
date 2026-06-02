#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

from ds_agent_conformance.benchmark import run_benchmark
from ds_agent_conformance.real_repo import run_real_repo_readiness


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    benchmark = run_benchmark(ROOT, repetitions=3)
    real_repo = run_real_repo_readiness(ROOT)
    drafts = sorted((ROOT / "artifacts" / "drafts").glob("*.md"))
    packet = ROOT / "artifacts" / "ecosystem-packet" / "readiness-packet.json"
    source_recheck = ROOT / "artifacts" / "source-recheck" / "deepseek-tui-2026-06-01.json"
    owner_approval = ROOT / "artifacts" / "outreach" / "owner-approval-2026-06-01.json"
    issue_draft = ROOT / "artifacts" / "outreach" / "codewhale-issue-draft.md"
    publication_receipt = ROOT / "artifacts" / "outreach" / "publication-receipt-2026-06-01.json"
    failures = []
    if benchmark["status"] != "pass":
        failures.append("benchmark gate failed")
    if real_repo["status"] != "pass":
        failures.append("real repo dry-run gate failed")
    if len(drafts) < 4:
        failures.append("expected at least four local draft notes")
    if not packet.exists():
        failures.append("ecosystem readiness packet missing")

    outreach_failures = []
    if failures:
        outreach_failures.append("local owner-review gate must pass first")
    if not source_recheck.exists():
        outreach_failures.append("same-day source recheck missing")
    if not owner_approval.exists():
        outreach_failures.append("owner approval receipt missing")
    if not issue_draft.exists():
        outreach_failures.append("external issue draft missing")
    if not outreach_failures:
        source = json.loads(source_recheck.read_text(encoding="utf-8"))
        approval = json.loads(owner_approval.read_text(encoding="utf-8"))
        draft = issue_draft.read_text(encoding="utf-8")
        if source.get("status") not in {"pass_with_naming_delta", "pass_with_canonical_repo_update"}:
            outreach_failures.append("source recheck did not pass")
        if source.get("naming_decision", {}).get("external_copy_should_use") != "CodeWhale":
            outreach_failures.append("external copy must use CodeWhale-first naming")
        if source.get("naming_decision", {}).get("external_repository_should_use") != "Hmbown/CodeWhale":
            outreach_failures.append("external publication must target Hmbown/CodeWhale")
        if "owner-approved outreach attempt" not in approval.get("claim_ceiling", []):
            outreach_failures.append("owner approval does not permit outreach attempt")
        for blocked_claim in (
            "not adoption evidence",
            "not product optimization evidence",
            "not DeepSeek endorsement",
        ):
            if blocked_claim not in approval.get("claim_ceiling", []):
                outreach_failures.append(f"approval missing blocked claim: {blocked_claim}")
        for required_phrase in (
            "Hi CodeWhale maintainers",
            "read-only receipt export",
            "raw reasoning should stay omitted by default",
            "not a compatibility certification",
        ):
            if required_phrase not in draft:
                outreach_failures.append(f"issue draft missing phrase: {required_phrase}")

    publication = None
    if publication_receipt.exists():
        publication = json.loads(publication_receipt.read_text(encoding="utf-8"))
        if publication.get("repository") != "Hmbown/CodeWhale":
            outreach_failures.append("publication receipt repository must be Hmbown/CodeWhale")
        if publication.get("issue_url") != "https://github.com/Hmbown/CodeWhale/issues/2556":
            outreach_failures.append("publication receipt issue URL mismatch")

    payload = {
        "schema_id": "ds-compatible.launch-readiness/v0",
        "status": "fail" if failures or outreach_failures else "pass",
        "failures": failures,
        "ready_for_owner_review": not failures,
        "ready_for_external_outreach_attempt": not outreach_failures,
        "external_outreach_attempt_failures": outreach_failures,
        "publication_status": "published" if publication else "not_published",
        "published_issue_url": publication.get("issue_url") if publication else None,
        "ready_for_external_claims": False,
        "launch_without_approval_allowed": False,
        "metrics": {
            "draft_count": len(drafts),
            "benchmark_status": benchmark["status"],
            "real_repo_dry_run_status": real_repo["status"],
            "real_repo_target_count": real_repo["target_count"],
            "real_repo_mean_actionability_score": real_repo["metrics"][
                "mean_actionability_score"
            ],
        },
        "claim_ceiling": [
            "owner-approved outreach attempt only",
            "not adoption evidence",
            "not product optimization evidence",
            "not DeepSeek endorsement",
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if failures or outreach_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
