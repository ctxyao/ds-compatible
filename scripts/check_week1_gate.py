#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from ds_agent_conformance.benchmark import run_benchmark
from ds_agent_conformance.validator import (
    load_json,
    validate_receipt,
    validate_trace,
    write_json,
)


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    failures: list[str] = []

    for schema_path in sorted((ROOT / "schemas").glob("*.json")):
        try:
            load_json(schema_path)
        except Exception as exc:  # pragma: no cover - defensive gate script
            failures.append(f"schema parse failed: {schema_path}: {exc}")

    with tempfile.TemporaryDirectory(prefix="ds-compatible-week1-") as tmp:
        receipt_dir = Path(tmp)
        for trace_path in sorted((ROOT / "fixtures" / "traces").glob("*.json")):
            result = validate_trace(load_json(trace_path))
            if not result.passed:
                failures.append(f"positive fixture failed: {trace_path.name}: {result.receipt['failures']}")
                continue
            receipt_path = receipt_dir / f"{trace_path.stem}.receipt.json"
            write_json(receipt_path, result.receipt)
            receipt_result = validate_receipt(load_json(receipt_path))
            if not receipt_result.passed:
                failures.append(
                    f"receipt self-validation failed: {trace_path.name}: "
                    f"{receipt_result.receipt['failures']}"
                )

        for trace_path in sorted((ROOT / "fixtures" / "negative-corpus").glob("*.json")):
            result = validate_trace(load_json(trace_path))
            if result.passed:
                failures.append(f"negative fixture unexpectedly passed: {trace_path.name}")

    strategy_path = ROOT / "deepseek-agent-conformance-strategy.md"
    readme_path = ROOT / "README.md"
    for path in (strategy_path, readme_path):
        text = path.read_text(encoding="utf-8")
        if "not an adoption claim" not in text and "not allowed" not in text.lower():
            failures.append(f"claim ceiling wording missing: {path.name}")

    benchmark = run_benchmark(ROOT, repetitions=3)
    if benchmark["status"] != "pass":
        failures.append(f"benchmark failed: {benchmark['planning_implication']}")

    if failures:
        print("Week 1 gate failed")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print(
        json.dumps(
            {
                "schema_id": "ds-compatible.week1-gate/v0",
                "status": "pass",
                "positive_fixtures": len(list((ROOT / "fixtures" / "traces").glob("*.json"))),
                "negative_fixtures": len(list((ROOT / "fixtures" / "negative-corpus").glob("*.json"))),
                "schemas": len(list((ROOT / "schemas").glob("*.json"))),
                "benchmark_status": benchmark["status"],
                "claim_ceiling_checked": True,
                "diagnostic_localization_rate": benchmark["classification"]["diagnostic_localization_rate"],
                "invariant_coverage_rate": benchmark["invariant_coverage"]["coverage_rate"],
                "negative_rejection_rate": benchmark["classification"]["negative_rejection_rate"],
                "positive_pass_rate": benchmark["classification"]["positive_pass_rate"],
                "risk_rejection_lift_percentage_points": benchmark["baseline_comparison"][
                    "risk_rejection_lift_percentage_points"
                ],
                "product_impact_proxy_status": benchmark["product_impact_proxy"]["status"],
                "product_impact_proxy_review_time_reduction_rate": benchmark["product_impact_proxy"][
                    "metrics"
                ]["review_time_reduction_rate"],
                "product_impact_proxy_actionability_score_mean": benchmark["product_impact_proxy"][
                    "metrics"
                ]["maintainer_actionability_score_mean"],
                "provider_calls_executed": False,
                "target_files_written": False,
                "memory_backend_written": False,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
