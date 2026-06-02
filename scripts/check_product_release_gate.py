#!/usr/bin/env python3
from __future__ import annotations

import json
import hashlib
import zipfile
from pathlib import Path

from ds_agent_conformance.benchmark import run_benchmark
from ds_agent_conformance.codewhale import build_codewhale_receipt, validate_codewhale_receipt
from ds_agent_conformance.real_repo import run_real_repo_readiness
from ds_agent_conformance.validator import load_json, write_json


ROOT = Path(__file__).resolve().parents[1]
RELEASE_DIR = ROOT / "artifacts" / "release"
REQUIRED_SCHEMA_FILES = [
    "schemas/deepseek-agent-trace.v0.schema.json",
    "schemas/deepseek-agent-continuity-receipt.v0.schema.json",
    "schemas/product-impact-telemetry.v0.schema.json",
    "schemas/real-repo-dry-run.v0.schema.json",
    "schemas/codewhale-runtime-fixture.v0.schema.json",
    "schemas/codewhale-conformance-receipt.v0.schema.json",
]
REQUIRED_DOC_FILES = [
    "README.md",
    "docs/deepseek-tui-receipt-export-implementation-plan.md",
    "docs/strategy-confidence-audit.md",
    "docs/product-release-criteria.md",
    "docs/release-notes-v0.1.0.md",
]
REQUIRED_AUDIT_ARTIFACTS = [
    "artifacts/source-recheck/deepseek-tui-2026-06-01.json",
    "artifacts/outreach/owner-approval-2026-06-01.json",
    "artifacts/outreach/publication-receipt-2026-06-01.json",
    "artifacts/ecosystem-packet/readiness-packet.json",
    "artifacts/release/release-manifest-0.1.0.json",
    "artifacts/release/package-checksums-0.1.0.json",
]
REQUIRED_PACKAGE_ARTIFACTS = [
    "dist/ds_compatible-0.1.0-py3-none-any.whl",
    "dist/ds-compatible-0.1.0.tar.gz",
    "dist/ds-compatible-0.1.0-release-bundle.tar.gz",
]
REQUIRED_WHEEL_DATA = [
    "ds_agent_conformance/data/fixtures/product-impact/local_product_impact_telemetry.json",
    "ds_agent_conformance/data/fixtures/codewhale/valid_completed_turn.json",
    "ds_agent_conformance/data/fixtures/codewhale-negative/event_gap.json",
    "ds_agent_conformance/data/schemas/codewhale-runtime-fixture.v0.schema.json",
    "ds_agent_conformance/data/artifacts/release/release-manifest-0.1.0.json",
    "ds_agent_conformance/data/artifacts/outreach/publication-receipt-2026-06-01.json",
    "ds_agent_conformance/data/artifacts/source-recheck/deepseek-tui-2026-06-01.json",
    "ds_agent_conformance/data/artifacts/ecosystem-packet/readiness-packet.json",
]
EXPECTED_CODEWHALE_NEGATIVE_FRAGMENTS = {
    "event_gap.json": "source_event_lineage",
    "live_side_effect_replayed.json": "false_export_side_effect_boundary",
    "raw_reasoning_exported.json": "raw_reasoning_not_exported",
    "unmatched_tool_call.json": "tool_lineage",
}


def main() -> int:
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    failures: list[str] = []

    benchmark = run_benchmark(ROOT, repetitions=5)
    if benchmark["status"] != "pass":
        failures.append("benchmark gate failed")

    real_repo = run_real_repo_readiness(ROOT)
    if real_repo["status"] != "pass":
        failures.append("real repo readiness gate failed")
    if real_repo.get("publication_status") != "published":
        failures.append("CodeWhale proposal publication receipt missing")

    missing_schemas = [path for path in REQUIRED_SCHEMA_FILES if not (ROOT / path).exists()]
    missing_docs = [path for path in REQUIRED_DOC_FILES if not (ROOT / path).exists()]
    missing_artifacts = [
        path for path in REQUIRED_AUDIT_ARTIFACTS if not (ROOT / path).exists()
    ]
    if missing_schemas:
        failures.append(f"missing schema files: {missing_schemas}")
    if missing_docs:
        failures.append(f"missing docs: {missing_docs}")
    if missing_artifacts:
        failures.append(f"missing audit artifacts: {missing_artifacts}")
    missing_packages = [path for path in REQUIRED_PACKAGE_ARTIFACTS if not (ROOT / path).exists()]
    if missing_packages:
        failures.append(f"missing package artifacts: {missing_packages}")
    checksum_path = ROOT / "artifacts" / "release" / "package-checksums-0.1.0.json"
    checksum_payload = load_json(checksum_path) if checksum_path.exists() else {"artifacts": []}
    checksums = {
        item.get("path"): item
        for item in checksum_payload.get("artifacts", [])
        if isinstance(item, dict)
    }
    for artifact_path in REQUIRED_PACKAGE_ARTIFACTS:
        path = ROOT / artifact_path
        expected = checksums.get(artifact_path)
        if not expected:
            failures.append(f"checksum receipt missing package artifact: {artifact_path}")
            continue
        if path.exists():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != expected.get("sha256"):
                failures.append(f"checksum mismatch for {artifact_path}")
            if path.stat().st_size != expected.get("bytes"):
                failures.append(f"byte size mismatch for {artifact_path}")
    wheel_path = ROOT / "dist" / "ds_compatible-0.1.0-py3-none-any.whl"
    if wheel_path.exists():
        with zipfile.ZipFile(wheel_path) as wheel:
            wheel_names = set(wheel.namelist())
        missing_wheel_data = sorted(set(REQUIRED_WHEEL_DATA) - wheel_names)
        if missing_wheel_data:
            failures.append(f"wheel missing package data: {missing_wheel_data}")

    codewhale_positive = build_codewhale_receipt(
        load_json(ROOT / "fixtures" / "codewhale" / "valid_completed_turn.json")
    )
    if not codewhale_positive.passed:
        failures.append(f"CodeWhale positive fixture failed: {codewhale_positive.receipt['failures']}")
    codewhale_receipt_validation = validate_codewhale_receipt(codewhale_positive.receipt)
    if not codewhale_receipt_validation.passed:
        failures.append(
            f"CodeWhale receipt self-validation failed: {codewhale_receipt_validation.receipt['failures']}"
        )

    codewhale_negative_results = []
    for path in sorted((ROOT / "fixtures" / "codewhale-negative").glob("*.json")):
        result = build_codewhale_receipt(load_json(path))
        expected_fragment = EXPECTED_CODEWHALE_NEGATIVE_FRAGMENTS.get(path.name, "")
        failure_text = "\n".join(result.receipt["failures"])
        diagnostic_matched = bool(expected_fragment and expected_fragment in failure_text)
        if result.passed:
            failures.append(f"{path.name}: negative CodeWhale fixture was accepted")
        if not diagnostic_matched:
            failures.append(f"{path.name}: diagnostic did not include {expected_fragment!r}")
        codewhale_negative_results.append(
            {
                "path": str(path.relative_to(ROOT)),
                "rejected": not result.passed,
                "expected_fragment": expected_fragment,
                "diagnostic_matched": diagnostic_matched,
            }
        )

    publication = load_json(ROOT / "artifacts" / "outreach" / "publication-receipt-2026-06-01.json")
    if publication.get("issue_url") != "https://github.com/Hmbown/CodeWhale/issues/2556":
        failures.append("publication receipt issue URL mismatch")
    for blocked_claim in (
        "not adoption evidence",
        "not product optimization evidence",
        "not DeepSeek endorsement",
        "not compatibility certification",
    ):
        if blocked_claim not in publication.get("claim_ceiling", []):
            failures.append(f"publication receipt missing blocked claim: {blocked_claim}")

    payload = {
        "schema_id": "ds-compatible.product-release-gate/v0",
        "status": "fail" if failures else "pass",
        "release_status": "ready_for_local_product_release" if not failures else "blocked",
        "failures": failures,
        "version": _read_project_version(),
        "published_proposal_url": publication.get("issue_url"),
        "metrics": {
            "synthetic_positive_pass_rate": benchmark["classification"]["positive_pass_rate"],
            "synthetic_negative_rejection_rate": benchmark["classification"][
                "negative_rejection_rate"
            ],
            "synthetic_diagnostic_localization_rate": benchmark["classification"][
                "diagnostic_localization_rate"
            ],
            "synthetic_invariant_coverage_rate": benchmark["invariant_coverage"][
                "coverage_rate"
            ],
            "product_proxy_review_time_reduction_rate": benchmark["product_impact_proxy"][
                "metrics"
            ]["review_time_reduction_rate"],
            "product_proxy_actionability_score": benchmark["product_impact_proxy"]["metrics"][
                "maintainer_actionability_score_mean"
            ],
            "real_repo_target_count": real_repo["target_count"],
            "real_repo_issue_count": real_repo["metrics"]["issue_count"],
            "real_repo_fix_suggestion_count": real_repo["metrics"]["fix_suggestion_count"],
            "real_repo_mean_actionability_score": real_repo["metrics"][
                "mean_actionability_score"
            ],
            "codewhale_positive_fixture_pass_rate": 1.0 if codewhale_positive.passed else 0.0,
            "codewhale_negative_rejection_rate": _rate(
                sum(1 for item in codewhale_negative_results if item["rejected"]),
                len(codewhale_negative_results),
            ),
            "codewhale_negative_diagnostic_rate": _rate(
                sum(1 for item in codewhale_negative_results if item["diagnostic_matched"]),
                len(codewhale_negative_results),
            ),
            "package_artifact_count": len(REQUIRED_PACKAGE_ARTIFACTS) - len(missing_packages),
            "wheel_data_file_count": len(REQUIRED_WHEEL_DATA),
        },
        "codewhale_negative_results": codewhale_negative_results,
        "ship_criteria": {
            "offline_default_path": True,
            "local_package_built": not missing_packages,
            "provider_calls_executed": False,
            "tool_execution_replayed": False,
            "target_files_written": False,
            "memory_backend_written": False,
            "publication_or_outreach_beyond_recorded_issue": False,
            "external_adoption_claim_allowed": False,
            "external_product_optimization_claim_allowed": False,
            "target_code_pr_allowed": False,
        },
        "claim_ceiling": [
            "local product release readiness",
            "proposal published",
            "not adoption evidence",
            "not external product optimization evidence",
            "not DeepSeek endorsement",
            "not compatibility certification",
            "not safety proof",
        ],
        "next_actions_allowed": [
            "publish local package or repository snapshot",
            "prepare local CodeWhale protocol fixture documentation",
            "monitor issue #2556 without posting follow-up unless a new gate passes",
        ],
        "next_actions_blocked": [
            "open target-code PR without maintainer signal",
            "claim adoption or major significance",
            "claim real product optimization",
            "post unprompted follow-up outreach",
        ],
    }
    output_path = RELEASE_DIR / "product-release-readiness-2026-06-01.json"
    write_json(output_path, payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if failures else 0


def _rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def _read_project_version() -> str:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for line in pyproject.splitlines():
        if line.startswith("version = "):
            return line.split("=", 1)[1].strip().strip('"')
    return "unknown"


if __name__ == "__main__":
    raise SystemExit(main())
