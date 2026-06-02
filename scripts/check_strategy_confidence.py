#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "artifacts" / "strategy-confidence" / "uncertainty-register.json"
AUDIT_DOC = ROOT / "docs" / "strategy-confidence-audit.md"
SOURCE_RECHECK = ROOT / "artifacts" / "source-recheck" / "deepseek-tui-2026-06-01.json"
OWNER_APPROVAL = ROOT / "artifacts" / "outreach" / "owner-approval-2026-06-01.json"
ISSUE_DRAFT = ROOT / "artifacts" / "outreach" / "codewhale-issue-draft.md"

REQUIRED_TOP_LEVEL = {
    "schema_id",
    "confidence_scope",
    "not_confident_about",
    "target_confidence_statement",
    "uncertainties"
}
REQUIRED_UNCERTAINTY_FIELDS = {
    "id",
    "category",
    "risk",
    "constraint",
    "test",
    "audit_artifact",
    "rollback",
    "gate_status"
}
REQUIRED_IDS = {
    "U01-source-drift",
    "U02-name-drift",
    "U03-reasoning-persistence",
    "U04-hash-privacy",
    "U05-cache-granularity",
    "U06-active-turn-race",
    "U07-event-gap",
    "U08-side-effect-undercount",
    "U09-endpoint-attack-surface",
    "U10-path-leakage",
    "U11-proxy-metric-overclaim",
    "U12-maintainer-fit",
    "U13-versioning-backcompat",
    "U14-raw-reasoning-policy",
    "U15-legal-major-significance-overreach"
}
ALLOWED_GATE_STATUSES = {
    "covered",
    "covered_for_plan",
    "partially_covered",
    "constrained",
    "blocked_until_source_recheck",
    "blocked_until_owner_approval",
    "requires_future_test_before_code_pr"
}


def main() -> int:
    failures: list[str] = []
    register = json.loads(REGISTER.read_text(encoding="utf-8"))
    audit_doc = AUDIT_DOC.read_text(encoding="utf-8")

    missing_top = REQUIRED_TOP_LEVEL - set(register)
    if missing_top:
        failures.append(f"register missing top-level fields: {sorted(missing_top)}")

    if register.get("confidence_scope") != "engineering_governance_only":
        failures.append("confidence_scope must be engineering_governance_only")

    not_confident = set(register.get("not_confident_about", []))
    for external in ("maintainer acceptance", "external adoption", "DeepSeek endorsement"):
        if external not in not_confident:
            failures.append(f"not_confident_about must include {external!r}")

    uncertainties = register.get("uncertainties", [])
    if not isinstance(uncertainties, list):
        failures.append("uncertainties must be a list")
        uncertainties = []

    seen_ids = set()
    for item in uncertainties:
        if not isinstance(item, dict):
            failures.append("uncertainty item must be object")
            continue
        missing = REQUIRED_UNCERTAINTY_FIELDS - set(item)
        if missing:
            failures.append(f"{item.get('id', '<missing-id>')}: missing fields {sorted(missing)}")
        item_id = item.get("id")
        if item_id in seen_ids:
            failures.append(f"duplicate uncertainty id: {item_id}")
        seen_ids.add(item_id)
        for field in ("risk", "constraint", "test", "audit_artifact", "rollback"):
            if not isinstance(item.get(field), str) or not item.get(field).strip():
                failures.append(f"{item_id}: {field} must be non-empty string")
        if item.get("gate_status") not in ALLOWED_GATE_STATUSES:
            failures.append(f"{item_id}: invalid gate_status {item.get('gate_status')!r}")

    missing_ids = REQUIRED_IDS - seen_ids
    if missing_ids:
        failures.append(f"missing required uncertainty ids: {sorted(missing_ids)}")

    for phrase in (
        "I do not have 100% confidence",
        "external outcomes",
        "Every known material uncertainty",
        "Do not open an external issue or PR",
    ):
        if phrase not in audit_doc:
            failures.append(f"audit doc missing phrase: {phrase}")

    launch_readiness = ROOT / "scripts" / "check_launch_readiness.py"
    if not launch_readiness.exists():
        failures.append("launch readiness gate missing")

    outreach_attempt_failures = []
    if not SOURCE_RECHECK.exists():
        outreach_attempt_failures.append("same-day source recheck missing")
    if not OWNER_APPROVAL.exists():
        outreach_attempt_failures.append("owner approval receipt missing")
    if not ISSUE_DRAFT.exists():
        outreach_attempt_failures.append("issue draft missing")
    if not outreach_attempt_failures:
        source = json.loads(SOURCE_RECHECK.read_text(encoding="utf-8"))
        approval = json.loads(OWNER_APPROVAL.read_text(encoding="utf-8"))
        if source.get("status") not in {"pass_with_naming_delta", "pass_with_canonical_repo_update"}:
            outreach_attempt_failures.append("source recheck did not pass")
        if source.get("naming_decision", {}).get("external_repository_should_use") != "Hmbown/CodeWhale":
            outreach_attempt_failures.append("canonical publication repo is not Hmbown/CodeWhale")
        if "owner-approved outreach attempt" not in approval.get("claim_ceiling", []):
            outreach_attempt_failures.append("owner approval does not permit outreach attempt")

    payload = {
        "schema_id": "ds-compatible.strategy-confidence-gate/v0",
        "status": "fail" if failures else "pass",
        "failures": failures,
        "confidence_scope": "engineering_governance_only",
        "known_uncertainty_count": len(uncertainties),
        "all_known_uncertainties_constrained": not failures,
        "external_success_confidence_100_percent": False,
        "governance_confidence_100_percent": not failures,
        "ready_for_owner_review": not failures,
        "ready_for_external_outreach_attempt": not failures and not outreach_attempt_failures,
        "external_outreach_attempt_failures": outreach_attempt_failures,
        "ready_for_external_adoption_or_product_claims": False,
        "claim_ceiling": [
            "governance confidence only",
            "owner-approved outreach attempt only",
            "not external adoption confidence",
            "not product optimization evidence",
            "not DeepSeek endorsement",
            "not legal conclusion"
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
