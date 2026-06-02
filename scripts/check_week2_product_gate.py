#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

from ds_agent_conformance.benchmark import run_benchmark


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    report = run_benchmark(ROOT, repetitions=5)
    impact = report["product_impact_proxy"]
    metrics = impact["metrics"]

    failures = []
    if report["status"] != "pass":
        failures.append(report["planning_implication"])
    if impact["status"] != "pass":
        failures.extend(impact["failures"])
    if metrics["review_time_reduction_rate"] <= 0:
        failures.append("product-impact proxy must show positive local review-time reduction")
    if metrics["source_refs_preservation_rate"] < 1.0:
        failures.append("source refs must be fully preserved before dry-run")
    if metrics["rollback_action_boundary_preserved_rate"] < 1.0:
        failures.append("rollback/action boundary must be fully preserved before dry-run")
    if metrics["maintainer_actionability_score_mean"] < 0.7:
        failures.append("maintainer-actionability proxy score must be at least 0.7")

    payload = {
        "schema_id": "ds-compatible.week2-local-product-gate/v0",
        "status": "fail" if failures else "pass",
        "failures": failures,
        "local_product_proxy_ready": not failures,
        "real_repo_dry_run_ready": not failures,
        "outreach_allowed": False,
        "product_optimization_claim_allowed": False,
        "adoption_claim_allowed": False,
        "metrics": metrics,
        "claim_ceiling": [
            "local fixture proxy only",
            "not external product optimization evidence",
            "not adoption evidence",
            "not DeepSeek endorsement",
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

