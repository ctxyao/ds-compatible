#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    source = json.loads((ROOT / "artifacts" / "source-recheck" / "deepseek-tui-2026-06-01.json").read_text(encoding="utf-8"))
    approval = json.loads((ROOT / "artifacts" / "outreach" / "owner-approval-2026-06-01.json").read_text(encoding="utf-8"))
    issue = (ROOT / "artifacts" / "outreach" / "codewhale-issue-draft.md").read_text(encoding="utf-8")
    publication_path = ROOT / "artifacts" / "outreach" / "publication-receipt-2026-06-01.json"
    publication = None
    if publication_path.exists():
        publication = json.loads(publication_path.read_text(encoding="utf-8"))
    failures = []
    if source.get("status") not in {"pass_with_naming_delta", "pass_with_canonical_repo_update"}:
        failures.append("source recheck must pass with naming or canonical repo update")
    if source.get("naming_decision", {}).get("external_copy_should_use") != "CodeWhale":
        failures.append("external copy must use CodeWhale-first naming")
    if source.get("naming_decision", {}).get("external_repository_should_use") != "Hmbown/CodeWhale":
        failures.append("external publication must target Hmbown/CodeWhale")
    if "owner-approved outreach attempt" not in approval.get("claim_ceiling", []):
        failures.append("owner approval receipt missing outreach attempt ceiling")
    for blocked in (
        "not adoption evidence",
        "not product optimization evidence",
        "not DeepSeek endorsement",
    ):
        if blocked not in approval.get("claim_ceiling", []):
            failures.append(f"approval missing blocked claim: {blocked}")
    for required in (
        "Hi CodeWhale maintainers",
        "read-only receipt export",
        "raw reasoning should stay omitted by default",
        "not a compatibility certification",
        "not_safety_certification",
    ):
        if required not in issue:
            failures.append(f"issue draft missing phrase: {required}")
    if publication is not None:
        if publication.get("repository") != "Hmbown/CodeWhale":
            failures.append("publication receipt repository must be Hmbown/CodeWhale")
        if publication.get("issue_url") != "https://github.com/Hmbown/CodeWhale/issues/2556":
            failures.append("publication receipt issue URL mismatch")
        if publication.get("issue_number") != 2556:
            failures.append("publication receipt issue number mismatch")
        for blocked in (
            "not adoption evidence",
            "not product optimization evidence",
            "not DeepSeek endorsement",
            "not compatibility certification",
        ):
            if blocked not in publication.get("claim_ceiling", []):
                failures.append(f"publication missing blocked claim: {blocked}")
    payload = {
        "schema_id": "ds-compatible.outreach-packet-gate/v0",
        "status": "fail" if failures else "pass",
        "failures": failures,
        "source_recheck_status": source.get("status"),
        "publication_repository": source.get("naming_decision", {}).get("external_repository_should_use"),
        "publication_status": "published" if publication else "not_published",
        "published_issue_url": publication.get("issue_url") if publication else None,
        "owner_approval_recorded": True,
        "issue_draft_ready": not failures,
        "ready_to_attempt_publication": not failures and publication is None,
        "claim_ceiling": [
            "outreach packet only",
            "proposal published" if publication else "proposal not published",
            "not adoption evidence",
            "not product optimization evidence",
            "not DeepSeek endorsement"
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
