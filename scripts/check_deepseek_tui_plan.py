#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    plan_path = ROOT / "artifacts" / "deepseek-tui" / "implementation-plan.json"
    doc_path = ROOT / "docs" / "deepseek-tui-receipt-export-implementation-plan.md"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    doc = doc_path.read_text(encoding="utf-8")
    failures = []
    if plan.get("status") != "proposal_published_no_pr":
        failures.append("plan must record proposal_published_no_pr")
    if plan.get("target", {}).get("repo_url") != "https://github.com/Hmbown/CodeWhale":
        failures.append("plan must target canonical Hmbown/CodeWhale repo")
    published = plan.get("published_proposal", {})
    if published.get("issue_url") != "https://github.com/Hmbown/CodeWhale/issues/2556":
        failures.append("published proposal issue URL mismatch")
    for blocked in (
        "proposal published",
        "not target-code PR",
        "not adoption evidence",
        "not external product optimization evidence",
        "not DeepSeek endorsement",
    ):
        if blocked not in plan.get("claim_ceiling", []):
            failures.append(f"missing claim ceiling: {blocked}")
    for required in (
        "raw reasoning omitted by default",
        "runtime route uses existing auth and localhost boundary",
        "contract snapshot tests updated",
    ):
        if required not in plan.get("acceptance_gates", []):
            failures.append(f"missing acceptance gate: {required}")
    for phrase in (
        "Raw reasoning is never exported by default.",
        "Do not start with a broad",
        "owner explicitly approves external outreach",
        "fresh source recheck completed",
        "Published proposal",
    ):
        if phrase not in doc:
            failures.append(f"doc missing phrase: {phrase}")
    payload = {
        "schema_id": "ds-compatible.deepseek-tui-plan-gate/v0",
        "status": "fail" if failures else "pass",
        "failures": failures,
        "ready_for_owner_review": not failures,
        "published_proposal_url": published.get("issue_url"),
        "ready_for_target_code_pr": False,
        "ready_for_external_claims": False,
        "claim_ceiling": plan.get("claim_ceiling", []),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
