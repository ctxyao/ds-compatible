from __future__ import annotations

import unittest
from pathlib import Path

from ds_agent_conformance.real_repo import (
    load_real_repo_dry_runs,
    run_real_repo_readiness,
    validate_real_repo_dry_run,
)


ROOT = Path(__file__).resolve().parents[1]


class RealRepoDryRunTests(unittest.TestCase):
    def test_real_repo_dry_run_payloads_validate(self) -> None:
        payloads = load_real_repo_dry_runs(ROOT)
        self.assertEqual(4, len(payloads))
        for payload in payloads:
            with self.subTest(target=payload["target"]["target_id"]):
                report = validate_real_repo_dry_run(payload)
                self.assertEqual("pass", report["status"], report["failures"])
                self.assertGreaterEqual(report["metrics"]["required_check_coverage_rate"], 1.0)
                self.assertGreaterEqual(report["metrics"]["maintainer_actionability_score"], 0.7)

    def test_real_repo_readiness_is_dry_run_only(self) -> None:
        report = run_real_repo_readiness(ROOT)
        self.assertEqual("pass", report["status"], report["failures"])
        self.assertEqual(4, report["target_count"])
        self.assertGreaterEqual(report["metrics"]["mean_actionability_score"], 0.7)
        self.assertIn("not_outreach", report["claim_ceiling"])
        self.assertIn("not_adoption_evidence", report["claim_ceiling"])


if __name__ == "__main__":
    unittest.main()

