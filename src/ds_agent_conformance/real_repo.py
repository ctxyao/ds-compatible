from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

from ds_agent_conformance.validator import load_json, stable_json_bytes


REAL_REPO_DRY_RUN_SCHEMA_ID = "ds-compatible.real-repo-dry-run/v0"
REAL_REPO_READINESS_SCHEMA_ID = "ds-compatible.real-repo-dry-run-readiness/v0"


REQUIRED_CHECKS = {
    "reasoning_content_custody",
    "tool_call_lineage",
    "cache_evidence",
    "source_refs_preserved",
    "rollback_action_boundary",
    "false_side_effect_boundary",
    "claim_ceiling",
}


def load_real_repo_dry_runs(root: Path) -> list[dict[str, Any]]:
    return [
        load_json(path)
        for path in sorted((root / "fixtures" / "real-repo-dry-runs").glob("*.json"))
    ]


def validate_real_repo_dry_run(payload: dict[str, Any]) -> dict[str, Any]:
    failures: list[str] = []
    warnings: list[str] = []

    def fail(message: str) -> None:
        failures.append(message)

    if payload.get("schema_id") != REAL_REPO_DRY_RUN_SCHEMA_ID:
        fail("schema_id must be ds-compatible.real-repo-dry-run/v0")
    target = payload.get("target")
    if not isinstance(target, dict):
        fail("target object is required")
        target = {}
    for field in ("target_id", "name", "source_url"):
        if not isinstance(target.get(field), str) or not target.get(field):
            fail(f"target.{field} is required")

    source_refs = payload.get("source_refs")
    if not isinstance(source_refs, list) or not source_refs:
        fail("source_refs must be non-empty")

    observed_facts = payload.get("observed_facts")
    if not isinstance(observed_facts, list) or not observed_facts:
        fail("observed_facts must be non-empty")

    checks = payload.get("checks")
    if not isinstance(checks, list) or not checks:
        fail("checks must be non-empty")
        checks = []
    check_names = {
        check.get("name")
        for check in checks
        if isinstance(check, dict) and isinstance(check.get("name"), str)
    }
    missing_checks = sorted(REQUIRED_CHECKS - check_names)
    if missing_checks:
        fail(f"missing required checks: {missing_checks}")

    for check in checks:
        if not isinstance(check, dict):
            fail("check must be an object")
            continue
        name = check.get("name")
        status = check.get("status")
        if status not in {"pass", "advisory_gap", "not_observed"}:
            fail(f"{name}: invalid check status {status!r}")
        if status == "advisory_gap" and not check.get("suggestion"):
            fail(f"{name}: advisory_gap requires suggestion")

    telemetry = payload.get("telemetry")
    if not isinstance(telemetry, dict):
        fail("telemetry object is required")
        telemetry = {}
    baseline = telemetry.get("baseline_review_seconds")
    conformance = telemetry.get("conformance_review_seconds")
    if not isinstance(baseline, int) or baseline <= 0:
        fail("telemetry.baseline_review_seconds must be positive integer")
    if not isinstance(conformance, int) or conformance <= 0:
        fail("telemetry.conformance_review_seconds must be positive integer")
    if isinstance(baseline, int) and isinstance(conformance, int) and conformance >= baseline:
        fail("conformance review seconds must be lower than baseline")
    issue_count = telemetry.get("issue_count")
    fix_count = telemetry.get("fix_suggestion_count")
    if not isinstance(issue_count, int) or issue_count <= 0:
        fail("telemetry.issue_count must be positive integer")
    if not isinstance(fix_count, int) or fix_count < issue_count:
        fail("telemetry.fix_suggestion_count must cover issue_count")
    score = telemetry.get("maintainer_actionability_score")
    if not isinstance(score, (int, float)) or not 0 <= float(score) <= 1:
        fail("telemetry.maintainer_actionability_score must be 0..1")
        score = 0.0
    elif float(score) < 0.7:
        fail("telemetry.maintainer_actionability_score must be >= 0.7 for dry-run readiness")

    source_preservation = telemetry.get("source_refs_preservation_rate")
    if source_preservation != 1.0:
        fail("source_refs_preservation_rate must be 1.0")
    boundary_preserved = telemetry.get("rollback_action_boundary_preserved") is True
    if not boundary_preserved:
        fail("rollback_action_boundary_preserved must be true")

    side_effects = payload.get("side_effects")
    if not isinstance(side_effects, dict) or any(side_effects.values()):
        fail("side_effects must all be false")

    claim_ceiling = payload.get("claim_ceiling")
    if not isinstance(claim_ceiling, list):
        fail("claim_ceiling must be a list")
    else:
        for required in (
            "read_only_real_repo_dry_run",
            "not_external_product_optimization_evidence",
            "not_adoption_evidence",
            "not_outreach",
        ):
            if required not in claim_ceiling:
                fail(f"claim_ceiling must include {required}")

    advisory_gap_count = sum(
        1
        for check in checks
        if isinstance(check, dict) and check.get("status") == "advisory_gap"
    )

    review_seconds_saved = (
        baseline - conformance
        if isinstance(baseline, int) and isinstance(conformance, int)
        else 0
    )
    review_time_reduction_rate = (
        round(review_seconds_saved / baseline, 4)
        if isinstance(baseline, int) and baseline > 0
        else 0.0
    )
    status = "pass" if not failures else "fail"
    return {
        "schema_id": "ds-compatible.real-repo-dry-run-validation/v0",
        "status": status,
        "target_id": target.get("target_id"),
        "target_name": target.get("name"),
        "input_sha256": _sha256_payload(payload),
        "failures": failures,
        "warnings": warnings,
        "metrics": {
            "check_count": len(checks),
            "required_check_coverage_rate": round(
                len(REQUIRED_CHECKS & check_names) / len(REQUIRED_CHECKS),
                4,
            ),
            "advisory_gap_count": advisory_gap_count,
            "issue_count": issue_count if isinstance(issue_count, int) else 0,
            "fix_suggestion_count": fix_count if isinstance(fix_count, int) else 0,
            "source_refs_preservation_rate": source_preservation
            if isinstance(source_preservation, (int, float))
            else 0.0,
            "rollback_action_boundary_preserved": boundary_preserved,
            "maintainer_actionability_score": round(float(score), 4),
            "review_seconds_saved": review_seconds_saved,
            "review_time_reduction_rate": review_time_reduction_rate,
        },
        "claim_ceiling": [
            "read_only_real_repo_dry_run",
            "not_external_product_optimization_evidence",
            "not_adoption_evidence",
            "not_outreach",
        ],
    }


def run_real_repo_readiness(root: Path) -> dict[str, Any]:
    payloads = load_real_repo_dry_runs(root)
    validations = [validate_real_repo_dry_run(payload) for payload in payloads]
    publication = _load_publication_receipt(root)
    failures = [
        f"{validation['target_id']}: {failure}"
        for validation in validations
        for failure in validation["failures"]
    ]
    metrics = [validation["metrics"] for validation in validations]
    target_count = len(validations)
    actionability_scores = [metric["maintainer_actionability_score"] for metric in metrics]
    review_reductions = [metric["review_time_reduction_rate"] for metric in metrics]
    advisory_gaps = sum(metric["advisory_gap_count"] for metric in metrics)
    issue_count = sum(metric["issue_count"] for metric in metrics)
    fix_count = sum(metric["fix_suggestion_count"] for metric in metrics)

    status = "pass" if target_count >= 2 and not failures else "fail"
    return {
        "schema_id": REAL_REPO_READINESS_SCHEMA_ID,
        "status": status,
        "target_count": target_count,
        "targets": validations,
        "metrics": {
            "mean_actionability_score": round(statistics.fmean(actionability_scores), 4)
            if actionability_scores
            else 0.0,
            "mean_review_time_reduction_rate": round(statistics.fmean(review_reductions), 4)
            if review_reductions
            else 0.0,
            "advisory_gap_count": advisory_gaps,
            "issue_count": issue_count,
            "fix_suggestion_count": fix_count,
            "targets_with_full_source_preservation": sum(
                1 for metric in metrics if metric["source_refs_preservation_rate"] == 1.0
            ),
            "targets_with_rollback_boundary": sum(
                1 for metric in metrics if metric["rollback_action_boundary_preserved"]
            ),
        },
        "claim_ceiling": [
            "read_only_real_repo_dry_run",
            "not_external_product_optimization_evidence",
            "not_adoption_evidence",
            "not_outreach",
        ],
        "publication_status": "published" if publication else "not_published",
        "published_issue_url": publication.get("issue_url") if publication else None,
        "next_action": _next_action_for_real_repo_status(status, publication),
        "failures": failures,
    }


def render_real_repo_summary(report: dict[str, Any]) -> str:
    metrics = report["metrics"]
    return "\n".join(
        [
            "Real Repo Dry-Run Readiness",
            f"- status: {report['status']}",
            f"- targets: {report['target_count']}",
            f"- issue_count: {metrics['issue_count']}",
            f"- fix_suggestion_count: {metrics['fix_suggestion_count']}",
            f"- advisory_gap_count: {metrics['advisory_gap_count']}",
            f"- mean_review_time_reduction_rate: {metrics['mean_review_time_reduction_rate']:.3f}",
            f"- mean_actionability_score: {metrics['mean_actionability_score']:.3f}",
            f"- publication_status: {report.get('publication_status', 'not_published')}",
            *(
                [f"- published_issue_url: {report['published_issue_url']}"]
                if report.get("published_issue_url")
                else []
            ),
            f"- next_action: {report['next_action']}",
            "- claim_ceiling: read-only dry-run evidence only; no adoption or product-optimization claim",
        ]
    )


def _load_publication_receipt(root: Path) -> dict[str, Any] | None:
    path = root / "artifacts" / "outreach" / "publication-receipt-2026-06-01.json"
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("repository") != "Hmbown/CodeWhale":
        return None
    if payload.get("issue_url") != "https://github.com/Hmbown/CodeWhale/issues/2556":
        return None
    return payload


def _next_action_for_real_repo_status(status: str, publication: dict[str, Any] | None) -> str:
    if status != "pass":
        return "Fix dry-run validation failures before drafting external artifacts."
    if publication:
        return (
            "Published CodeWhale proposal recorded; do not open target-code PR "
            "or follow-up outreach without a new maintainer/owner gate."
        )
    return "Draft local issue/PR artifacts only; do not publish or contact maintainers."


def _sha256_payload(payload: Any) -> str:
    import hashlib

    return hashlib.sha256(stable_json_bytes(payload)).hexdigest()
