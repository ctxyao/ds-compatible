from __future__ import annotations

import unittest
from pathlib import Path

from ds_agent_conformance.validator import load_json, validate_receipt, validate_trace


ROOT = Path(__file__).resolve().parents[1]


class ValidatorTests(unittest.TestCase):
    def test_valid_trace_fixtures_pass(self) -> None:
        for path in sorted((ROOT / "fixtures" / "traces").glob("*.json")):
            with self.subTest(path=path.name):
                result = validate_trace(load_json(path))
                self.assertTrue(result.passed, result.receipt["failures"])
                receipt_result = validate_receipt(result.receipt)
                self.assertTrue(receipt_result.passed, receipt_result.receipt["failures"])

    def test_negative_corpus_fails(self) -> None:
        expected_fragments = {
            "missing_reasoning_custody.json": "reasoning_custody",
            "cache_claim_without_usage.json": "cache_evidence",
            "memory_mutation_without_rollback.json": "rollback",
            "live_side_effect_claim.json": "false_side_effect_boundary",
            "unsupported_strict_schema_profile.json": "strict_schema",
        }
        for path in sorted((ROOT / "fixtures" / "negative-corpus").glob("*.json")):
            with self.subTest(path=path.name):
                result = validate_trace(load_json(path))
                self.assertFalse(result.passed)
                failures = "\n".join(result.receipt["failures"])
                self.assertIn(expected_fragments[path.name], failures)

    def test_sampling_params_in_thinking_mode_are_warnings(self) -> None:
        trace = load_json(ROOT / "fixtures" / "traces" / "valid_no_tool_thinking.json")
        trace["runtime_parameters"]["claimed_effective_parameters"] = ["temperature"]
        result = validate_trace(trace)
        self.assertTrue(result.passed)
        self.assertTrue(result.receipt["warnings"])

    def test_receipt_self_hash_detects_tampering(self) -> None:
        trace = load_json(ROOT / "fixtures" / "traces" / "valid_tool_reasoning_custody.json")
        result = validate_trace(trace)
        self.assertTrue(validate_receipt(result.receipt).passed)
        tampered = dict(result.receipt)
        tampered["model"] = "deepseek-v4-flash"
        receipt_result = validate_receipt(tampered)
        self.assertFalse(receipt_result.passed)
        self.assertIn("receipt_sha256", "\n".join(receipt_result.receipt["failures"]))


if __name__ == "__main__":
    unittest.main()
