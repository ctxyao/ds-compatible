from __future__ import annotations

import unittest
from pathlib import Path

from ds_agent_conformance.codewhale import (
    build_codewhale_receipt,
    validate_codewhale_receipt,
)
from ds_agent_conformance.validator import load_json


ROOT = Path(__file__).resolve().parents[1]


class CodeWhaleReceiptTests(unittest.TestCase):
    def test_valid_codewhale_fixture_builds_self_validating_receipt(self) -> None:
        fixture = load_json(ROOT / "fixtures" / "codewhale" / "valid_completed_turn.json")
        result = build_codewhale_receipt(fixture)
        self.assertTrue(result.passed, result.receipt["failures"])
        self.assertEqual("ds-compatible.codewhale-conformance-receipt/v0", result.receipt["schema_id"])
        self.assertFalse(result.receipt["reasoning_custody"]["raw_reasoning_exported"])
        self.assertEqual([], result.receipt["tool_lineage"]["unmatched_tool_call_item_ids"])
        self.assertEqual([], result.receipt["source_event_lineage"]["missing_event_ranges"])

        receipt_result = validate_codewhale_receipt(result.receipt)
        self.assertTrue(receipt_result.passed, receipt_result.receipt["failures"])

    def test_codewhale_negative_fixtures_fail_with_actionable_diagnostics(self) -> None:
        expected_fragments = {
            "event_gap.json": "source_event_lineage",
            "live_side_effect_replayed.json": "false_export_side_effect_boundary",
            "raw_reasoning_exported.json": "raw_reasoning_not_exported",
            "unmatched_tool_call.json": "tool_lineage",
        }
        for path in sorted((ROOT / "fixtures" / "codewhale-negative").glob("*.json")):
            with self.subTest(path=path.name):
                result = build_codewhale_receipt(load_json(path))
                self.assertFalse(result.passed)
                self.assertIn(expected_fragments[path.name], "\n".join(result.receipt["failures"]))

    def test_codewhale_receipt_self_hash_detects_tampering(self) -> None:
        fixture = load_json(ROOT / "fixtures" / "codewhale" / "valid_completed_turn.json")
        result = build_codewhale_receipt(fixture)
        tampered = dict(result.receipt)
        tampered["thread"] = dict(tampered["thread"])
        tampered["thread"]["mode"] = "yolo"

        receipt_result = validate_codewhale_receipt(tampered)
        self.assertFalse(receipt_result.passed)
        self.assertIn("receipt_sha256", "\n".join(receipt_result.receipt["failures"]))


if __name__ == "__main__":
    unittest.main()
