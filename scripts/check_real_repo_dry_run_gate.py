#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

from ds_agent_conformance.real_repo import run_real_repo_readiness


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    report = run_real_repo_readiness(ROOT)
    payload = {
        "schema_id": "ds-compatible.real-repo-dry-run-gate/v0",
        "status": report["status"],
        "target_count": report["target_count"],
        "metrics": report["metrics"],
        "failures": report["failures"],
        "real_repo_dry_run_complete": report["status"] == "pass",
        "local_draft_generation_allowed": report["status"] == "pass",
        "outreach_allowed": False,
        "product_optimization_claim_allowed": False,
        "adoption_claim_allowed": False,
        "claim_ceiling": report["claim_ceiling"],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

