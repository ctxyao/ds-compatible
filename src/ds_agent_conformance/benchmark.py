from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from typing import Any

from ds_agent_conformance.validator import load_json, stable_json_bytes, validate_trace


BENCHMARK_SCHEMA_ID = "ds-compatible.local-conformance-benchmark/v0"
PRODUCT_IMPACT_SCHEMA_ID = "ds-compatible.product-impact-telemetry/v0"
MAPPING_SCHEMA_ID = "ds-compatible.integration-mapping/v0"

EXPECTED_NEGATIVE_FRAGMENTS = {
    "missing_reasoning_custody.json": "reasoning_custody",
    "cache_claim_without_usage.json": "cache_evidence",
    "memory_mutation_without_rollback.json": "rollback",
    "live_side_effect_claim.json": "false_side_effect_boundary",
    "unsupported_strict_schema_profile.json": "strict_schema",
}

INVARIANT_FAMILIES = {
    "trace_schema_identity": {"trace_schema_id"},
    "source_lineage": {"source_refs"},
    "provider_model_boundary": {"provider", "model"},
    "thinking_mode_parameter_boundary": {"thinking_mode_sampling_claim"},
    "tool_call_lineage": {"tool_call_results", "tool_result_lineage"},
    "reasoning_content_custody": {"reasoning_custody"},
    "cache_evidence": {"cache_evidence"},
    "memory_rollback_governance": {"memory_mutation", "rollback"},
    "strict_tool_schema_subset": {"strict_schema"},
    "false_side_effect_boundary": {"false_side_effect_boundary"},
    "leak_scan": {"leak_scan"},
    "claim_ceiling": {"claim_ceiling"},
}


def run_benchmark(root: Path, *, repetitions: int = 25) -> dict[str, Any]:
    positive_paths = sorted((root / "fixtures" / "traces").glob("*.json"))
    negative_paths = sorted((root / "fixtures" / "negative-corpus").glob("*.json"))

    positive_results = []
    negative_results = []
    timings_ms: list[float] = []
    receipt_sizes: list[int] = []
    trace_sizes: list[int] = []
    observed_check_names: set[str] = set()

    def timed_validate(path: Path) -> dict[str, Any]:
        trace = load_json(path)
        trace_size = len(stable_json_bytes(trace))
        last_receipt: dict[str, Any] | None = None
        for _ in range(repetitions):
            started = time.perf_counter_ns()
            result = validate_trace(trace)
            timings_ms.append((time.perf_counter_ns() - started) / 1_000_000)
            last_receipt = result.receipt
        assert last_receipt is not None
        trace_sizes.append(trace_size)
        receipt_sizes.append(len(stable_json_bytes(last_receipt)))
        for check in last_receipt.get("checks", []):
            if isinstance(check, dict) and isinstance(check.get("name"), str):
                observed_check_names.add(check["name"])
        return last_receipt

    for path in positive_paths:
        receipt = timed_validate(path)
        positive_results.append(
            {
                "path": str(path.relative_to(root)),
                "passed": receipt["status"] == "pass",
                "failures": receipt["failures"],
                "warnings": receipt["warnings"],
            }
        )

    for path in negative_paths:
        receipt = timed_validate(path)
        expected_fragment = EXPECTED_NEGATIVE_FRAGMENTS.get(path.name, "")
        failure_text = "\n".join(receipt.get("failures", []))
        negative_results.append(
            {
                "path": str(path.relative_to(root)),
                "rejected": receipt["status"] == "fail",
                "expected_fragment": expected_fragment,
                "diagnostic_matched": bool(expected_fragment and expected_fragment in failure_text),
                "failures": receipt["failures"],
            }
        )

    positive_count = len(positive_results)
    negative_count = len(negative_results)
    true_accepts = sum(1 for item in positive_results if item["passed"])
    true_rejects = sum(1 for item in negative_results if item["rejected"])
    diagnostic_matches = sum(1 for item in negative_results if item["diagnostic_matched"])

    covered_families = []
    missing_families = []
    for family, markers in INVARIANT_FAMILIES.items():
        if any(any(marker in check_name for marker in markers) for check_name in observed_check_names):
            covered_families.append(family)
        else:
            missing_families.append(family)

    no_gate_false_negatives = negative_count
    conformance_false_negatives = negative_count - true_rejects
    no_gate_risk_rejection_rate = 0.0 if negative_count else 1.0
    conformance_risk_rejection_rate = true_rejects / negative_count if negative_count else 1.0

    avg_trace_size = statistics.fmean(trace_sizes) if trace_sizes else 0.0
    avg_receipt_size = statistics.fmean(receipt_sizes) if receipt_sizes else 0.0
    sorted_timings = sorted(timings_ms)
    p95_index = min(len(sorted_timings) - 1, int(len(sorted_timings) * 0.95)) if sorted_timings else 0

    product_impact = run_product_impact_benchmark(root)

    status = "pass"
    if true_accepts != positive_count:
        status = "fail"
    if true_rejects != negative_count:
        status = "fail"
    if diagnostic_matches != negative_count:
        status = "fail"
    if missing_families:
        status = "fail"
    if product_impact["status"] != "pass":
        status = "fail"

    return {
        "schema_id": BENCHMARK_SCHEMA_ID,
        "status": status,
        "claim_ceiling": [
            "local synthetic benchmark only",
            "not product adoption evidence",
            "not external product optimization evidence",
            "not external integration efficiency evidence",
        ],
        "corpus": {
            "positive_fixtures": positive_count,
            "negative_fixtures": negative_count,
            "validation_repetitions_per_fixture": repetitions,
        },
        "classification": {
            "positive_pass_rate": true_accepts / positive_count if positive_count else 0.0,
            "negative_rejection_rate": true_rejects / negative_count if negative_count else 0.0,
            "diagnostic_localization_rate": diagnostic_matches / negative_count if negative_count else 0.0,
            "synthetic_false_positive_count": positive_count - true_accepts,
            "synthetic_false_negative_count": negative_count - true_rejects,
        },
        "baseline_comparison": {
            "baseline": "no conformance gate accepts every trace",
            "no_gate_false_negatives": no_gate_false_negatives,
            "conformance_false_negatives": conformance_false_negatives,
            "no_gate_risk_rejection_rate": no_gate_risk_rejection_rate,
            "conformance_risk_rejection_rate": conformance_risk_rejection_rate,
            "risk_rejection_lift_percentage_points": round(
                (conformance_risk_rejection_rate - no_gate_risk_rejection_rate) * 100,
                4,
            ),
        },
        "invariant_coverage": {
            "covered_count": len(covered_families),
            "total_count": len(INVARIANT_FAMILIES),
            "coverage_rate": len(covered_families) / len(INVARIANT_FAMILIES),
            "covered": covered_families,
            "missing": missing_families,
        },
        "runtime_overhead": {
            "validations": len(timings_ms),
            "mean_ms": round(statistics.fmean(timings_ms), 6) if timings_ms else 0.0,
            "median_ms": round(statistics.median(timings_ms), 6) if timings_ms else 0.0,
            "p95_ms": round(sorted_timings[p95_index], 6) if sorted_timings else 0.0,
        },
        "artifact_overhead": {
            "avg_trace_bytes": round(avg_trace_size, 2),
            "avg_receipt_bytes": round(avg_receipt_size, 2),
            "receipt_to_trace_size_ratio": round(avg_receipt_size / avg_trace_size, 4)
            if avg_trace_size
            else 0.0,
        },
        "product_impact_proxy": product_impact,
        "positive_results": positive_results,
        "negative_results": negative_results,
        "planning_implication": _planning_implication(
            true_accepts=true_accepts,
            positive_count=positive_count,
            true_rejects=true_rejects,
            negative_count=negative_count,
            diagnostic_matches=diagnostic_matches,
            missing_families=missing_families,
            product_impact_status=product_impact["status"],
        ),
    }


def run_product_impact_benchmark(root: Path) -> dict[str, Any]:
    mapping_paths = sorted((root / "fixtures" / "mappings").glob("*.json"))
    mappings = {}
    failures: list[str] = []
    for path in mapping_paths:
        mapping = load_json(path)
        if mapping.get("schema_id") != MAPPING_SCHEMA_ID:
            failures.append(f"{path.name}: invalid mapping schema_id")
            continue
        mapping_id = mapping.get("mapping_id")
        if not isinstance(mapping_id, str) or not mapping_id:
            failures.append(f"{path.name}: mapping_id is required")
            continue
        if mapping_id in mappings:
            failures.append(f"{path.name}: duplicate mapping_id {mapping_id}")
        mappings[mapping_id] = mapping

        side_effects = mapping.get("side_effects")
        if not isinstance(side_effects, dict) or any(side_effects.values()):
            failures.append(f"{path.name}: mappings must keep side effects false")
        coverage = mapping.get("coverage")
        if not isinstance(coverage, dict):
            failures.append(f"{path.name}: coverage is required")
        else:
            preserved = coverage.get("source_refs_preserved")
            total = coverage.get("source_refs_total")
            if not isinstance(preserved, int) or not isinstance(total, int) or total <= 0 or preserved < total:
                failures.append(f"{path.name}: source refs must be fully preserved in local proxy")
            if coverage.get("rollback_action_boundary_preserved") is not True:
                failures.append(f"{path.name}: rollback/action boundary must be preserved")

        mapped_trace_path = mapping.get("mapped_trace_path")
        if not isinstance(mapped_trace_path, str) or not (root / mapped_trace_path).exists():
            failures.append(f"{path.name}: mapped_trace_path must exist under repo root")

    telemetry_path = root / "fixtures" / "product-impact" / "local_product_impact_telemetry.json"
    telemetry = load_json(telemetry_path)
    if telemetry.get("schema_id") != PRODUCT_IMPACT_SCHEMA_ID:
        failures.append("product-impact telemetry schema_id mismatch")
    if "not_external_product_optimization" not in telemetry.get("claim_ceiling", []):
        failures.append("product-impact telemetry must block external product optimization claims")
    side_effects = telemetry.get("side_effects")
    if not isinstance(side_effects, dict) or any(side_effects.values()):
        failures.append("product-impact telemetry must keep side effects false")

    cases = telemetry.get("cases")
    if not isinstance(cases, list) or not cases:
        failures.append("product-impact telemetry must include cases")
        cases = []

    total_baseline = 0
    total_conformance = 0
    total_issues = 0
    total_fix_suggestions = 0
    total_source_refs = 0
    preserved_source_refs = 0
    boundary_preserved_count = 0
    actionability_scores: list[float] = []
    case_results = []

    for case in cases:
        if not isinstance(case, dict):
            failures.append("product-impact case must be an object")
            continue
        case_id = str(case.get("case_id") or "")
        mapping_id = str(case.get("mapping_id") or "")
        if mapping_id not in mappings:
            failures.append(f"{case_id}: mapping_id does not resolve: {mapping_id}")

        baseline = case.get("baseline_review_seconds")
        conformance = case.get("conformance_review_seconds")
        issues = case.get("issue_count")
        fixes = case.get("fix_suggestion_count")
        preserved = case.get("source_refs_preserved")
        source_total = case.get("source_refs_total")
        boundary_preserved = case.get("rollback_action_boundary_preserved") is True
        score = case.get("maintainer_actionability_score")

        if not isinstance(baseline, int) or not isinstance(conformance, int) or baseline <= 0:
            failures.append(f"{case_id}: review seconds must be positive integers")
            continue
        if conformance >= baseline:
            failures.append(f"{case_id}: conformance review seconds must be below baseline")
        if not isinstance(issues, int) or issues <= 0:
            failures.append(f"{case_id}: issue_count must be positive")
        if not isinstance(fixes, int) or fixes < issues:
            failures.append(f"{case_id}: fix_suggestion_count must cover issue_count")
        if not isinstance(preserved, int) or not isinstance(source_total, int) or source_total <= 0:
            failures.append(f"{case_id}: source ref counts must be positive integers")
        elif preserved < source_total:
            failures.append(f"{case_id}: source refs must be fully preserved")
        if not boundary_preserved:
            failures.append(f"{case_id}: rollback/action boundary must be preserved")
        if not isinstance(score, (int, float)) or not 0 <= float(score) <= 1:
            failures.append(f"{case_id}: maintainer_actionability_score must be 0..1")
            score = 0.0
        elif float(score) < 0.7:
            failures.append(f"{case_id}: maintainer_actionability_score below 0.7 local gate")

        total_baseline += baseline
        total_conformance += conformance
        total_issues += issues if isinstance(issues, int) else 0
        total_fix_suggestions += fixes if isinstance(fixes, int) else 0
        preserved_source_refs += preserved if isinstance(preserved, int) else 0
        total_source_refs += source_total if isinstance(source_total, int) else 0
        boundary_preserved_count += 1 if boundary_preserved else 0
        actionability_scores.append(float(score))
        case_results.append(
            {
                "case_id": case_id,
                "mapping_id": mapping_id,
                "review_seconds_saved": baseline - conformance,
                "review_time_reduction_rate": round((baseline - conformance) / baseline, 4),
                "issue_count": issues,
                "fix_suggestion_count": fixes,
                "source_refs_preserved_rate": round(preserved / source_total, 4)
                if isinstance(preserved, int) and isinstance(source_total, int) and source_total
                else 0.0,
                "rollback_action_boundary_preserved": boundary_preserved,
                "maintainer_actionability_score": score,
            }
        )

    review_seconds_saved = total_baseline - total_conformance
    source_preservation_rate = preserved_source_refs / total_source_refs if total_source_refs else 0.0
    actionability_mean = statistics.fmean(actionability_scores) if actionability_scores else 0.0
    boundary_rate = boundary_preserved_count / len(cases) if cases else 0.0

    return {
        "schema_id": "ds-compatible.product-impact-benchmark/v0",
        "status": "pass" if not failures else "fail",
        "claim_ceiling": [
            "local fixture proxy only",
            "not external product optimization evidence",
            "not adoption evidence",
            "not benchmark claim",
        ],
        "mapping_count": len(mappings),
        "case_count": len(cases),
        "metrics": {
            "baseline_review_seconds": total_baseline,
            "conformance_review_seconds": total_conformance,
            "review_seconds_saved": review_seconds_saved,
            "review_time_reduction_rate": round(review_seconds_saved / total_baseline, 4)
            if total_baseline
            else 0.0,
            "issue_count": total_issues,
            "fix_suggestion_count": total_fix_suggestions,
            "source_refs_preservation_rate": round(source_preservation_rate, 4),
            "rollback_action_boundary_preserved_rate": round(boundary_rate, 4),
            "maintainer_actionability_score_mean": round(actionability_mean, 4),
        },
        "case_results": case_results,
        "failures": failures,
        "planning_implication": "Proceed to real repo dry-run only after these telemetry fields are collected from actual integrations."
        if not failures
        else "Do not proceed to real repo dry-run until product-impact proxy failures are fixed.",
    }


def _planning_implication(
    *,
    true_accepts: int,
    positive_count: int,
    true_rejects: int,
    negative_count: int,
    diagnostic_matches: int,
    missing_families: list[str],
    product_impact_status: str,
) -> str:
    if true_accepts != positive_count:
        return "Stop Week 2: positive fixtures are not stable enough."
    if true_rejects != negative_count:
        return "Stop Week 2: negative corpus does not reject all known failure modes."
    if diagnostic_matches != negative_count:
        return "Pause Week 2: diagnostics are not actionable enough for maintainer outreach."
    if missing_families:
        return "Pause Week 2: invariant coverage has gaps."
    if product_impact_status != "pass":
        return "Pause Week 2: product-impact proxy telemetry is not ready."
    return (
        "Proceed to Week 2 only for local CtxVault/Memory-XRay fixture mapping. "
        "Next required output is real integration dry-run telemetry; do not claim external product optimization."
    )


def render_benchmark_summary(report: dict[str, Any]) -> str:
    classification = report["classification"]
    coverage = report["invariant_coverage"]
    runtime = report["runtime_overhead"]
    artifacts = report["artifact_overhead"]
    baseline = report["baseline_comparison"]
    impact = report["product_impact_proxy"]
    impact_metrics = impact["metrics"]
    return "\n".join(
        [
            "DeepSeek Agent Conformance Local Benchmark",
            f"- status: {report['status']}",
            f"- corpus: +{report['corpus']['positive_fixtures']} / -{report['corpus']['negative_fixtures']}",
            f"- positive_pass_rate: {classification['positive_pass_rate']:.3f}",
            f"- negative_rejection_rate: {classification['negative_rejection_rate']:.3f}",
            f"- diagnostic_localization_rate: {classification['diagnostic_localization_rate']:.3f}",
            f"- invariant_coverage: {coverage['covered_count']}/{coverage['total_count']} ({coverage['coverage_rate']:.3f})",
            f"- risk_rejection_lift_vs_no_gate: {baseline['risk_rejection_lift_percentage_points']:.1f} pp",
            f"- runtime: mean={runtime['mean_ms']}ms median={runtime['median_ms']}ms p95={runtime['p95_ms']}ms",
            f"- artifact_overhead: avg_trace={artifacts['avg_trace_bytes']}B avg_receipt={artifacts['avg_receipt_bytes']}B ratio={artifacts['receipt_to_trace_size_ratio']}",
            f"- product_impact_proxy: status={impact['status']} cases={impact['case_count']} review_time_reduction={impact_metrics['review_time_reduction_rate']:.3f} actionability={impact_metrics['maintainer_actionability_score_mean']:.3f}",
            f"- planning_implication: {report['planning_implication']}",
            "- claim_ceiling: local synthetic benchmark only; not external product optimization evidence",
        ]
    )


def dumps_report(report: dict[str, Any]) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
