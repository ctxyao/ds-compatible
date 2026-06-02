from __future__ import annotations

import unittest
from pathlib import Path

from ds_agent_conformance.benchmark import run_benchmark


ROOT = Path(__file__).resolve().parents[1]


class BenchmarkTests(unittest.TestCase):
    def test_local_benchmark_passes_and_quantifies_boundaries(self) -> None:
        report = run_benchmark(ROOT, repetitions=2)
        self.assertEqual("pass", report["status"])
        self.assertEqual(1.0, report["classification"]["positive_pass_rate"])
        self.assertEqual(1.0, report["classification"]["negative_rejection_rate"])
        self.assertEqual(1.0, report["classification"]["diagnostic_localization_rate"])
        self.assertEqual(1.0, report["invariant_coverage"]["coverage_rate"])
        self.assertEqual(100.0, report["baseline_comparison"]["risk_rejection_lift_percentage_points"])
        self.assertIn("not external product optimization evidence", report["claim_ceiling"])
        impact = report["product_impact_proxy"]
        self.assertEqual("pass", impact["status"])
        self.assertEqual(2, impact["case_count"])
        self.assertGreater(impact["metrics"]["review_time_reduction_rate"], 0.5)
        self.assertEqual(1.0, impact["metrics"]["source_refs_preservation_rate"])
        self.assertEqual(1.0, impact["metrics"]["rollback_action_boundary_preserved_rate"])
        self.assertGreaterEqual(impact["metrics"]["maintainer_actionability_score_mean"], 0.7)


if __name__ == "__main__":
    unittest.main()
