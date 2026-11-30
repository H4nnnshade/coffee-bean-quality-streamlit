"""Unit tests for services/export.py (S6)."""

import csv
import io
import json
import unittest

from core.schemas import ComparisonResult, PerModelResult
from services.export import export_comparison_to_csv, export_comparison_to_json


class TestExportComparison(unittest.TestCase):
    def setUp(self):
        self.comp_result = ComparisonResult(
            split_ratio="60-20-20",
            models=[
                PerModelResult(
                    model_key="MobileNetV3-Small",
                    status="ok",
                    predicted_class="premium",
                    confidence=0.9250,
                    probabilities={"premium": 0.925, "defect": 0.025, "longberry": 0.025, "peaberry": 0.025},
                    error_code=None,
                    latency_ms=45.2,
                    margins=(5.00, 0.20, 1.00, 0.50),
                ),
                PerModelResult(
                    model_key="ShuffleNetV2",
                    status="ok",
                    predicted_class="peaberry",
                    confidence=0.5200,  # low confidence but wide margin gap -> not flagged
                    probabilities={"premium": 0.10, "defect": 0.10, "longberry": 0.28, "peaberry": 0.52},
                    error_code=None,
                    latency_ms=22.1,
                    margins=(5.00, 0.20, 1.00, 0.50),
                ),
                PerModelResult(
                    model_key="EfficientNet-B0",
                    status="failed",
                    predicted_class=None,
                    confidence=None,
                    probabilities=None,
                    error_code="ARTIFACT_INTEGRITY",
                    latency_ms=None,
                    margins=None,
                ),
            ],
            degraded=True,
            failed_count=1,
            total_time_ms=75.3,
        )

    def test_export_comparison_to_csv_columns_and_rows(self):
        csv_str = export_comparison_to_csv(self.comp_result)
        reader = csv.DictReader(io.StringIO(csv_str))

        expected_columns = [
            "model_key",
            "status",
            "predicted_class",
            "confidence",
            "needs_review",
            "error_code",
            "split_ratio",
        ]
        self.assertEqual(reader.fieldnames, expected_columns)

        rows = list(reader)
        self.assertEqual(len(rows), 3)

        # Row 1: ok, premium, no review
        self.assertEqual(rows[0]["model_key"], "MobileNetV3-Small")
        self.assertEqual(rows[0]["status"], "ok")
        self.assertEqual(rows[0]["predicted_class"], "premium")
        self.assertEqual(rows[0]["confidence"], "0.9250")
        self.assertEqual(rows[0]["needs_review"], "False")
        self.assertEqual(rows[0]["error_code"], "")
        self.assertEqual(rows[0]["split_ratio"], "60-20-20")

        # Row 2: ok, peaberry, confidence 0.52 but margin gap 4.80 -> not flagged
        self.assertEqual(rows[1]["model_key"], "ShuffleNetV2")
        self.assertEqual(rows[1]["status"], "ok")
        self.assertEqual(rows[1]["predicted_class"], "peaberry")
        self.assertEqual(rows[1]["confidence"], "0.5200")
        self.assertEqual(rows[1]["needs_review"], "False")
        self.assertEqual(rows[1]["error_code"], "")
        self.assertEqual(rows[1]["split_ratio"], "60-20-20")

        # Row 3: failed model
        self.assertEqual(rows[2]["model_key"], "EfficientNet-B0")
        self.assertEqual(rows[2]["status"], "failed")
        self.assertEqual(rows[2]["predicted_class"], "")
        self.assertEqual(rows[2]["confidence"], "")
        self.assertEqual(rows[2]["needs_review"], "False")
        self.assertEqual(rows[2]["error_code"], "ARTIFACT_INTEGRITY")
        self.assertEqual(rows[2]["split_ratio"], "60-20-20")

    def test_export_comparison_to_json(self):
        json_str = export_comparison_to_json(self.comp_result)
        data = json.loads(json_str)

        self.assertEqual(data["split_ratio"], "60-20-20")
        self.assertTrue(data["degraded"])
        self.assertEqual(data["failed_count"], 1)
        self.assertEqual(data["total_time_ms"], 75.3)
        self.assertEqual(len(data["models"]), 3)

        # Check no host path in json
        self.assertNotIn("/Users/", json_str)
        self.assertNotIn("/home/", json_str)

        # needs_review travels through to_dict() as a real bool, not a string.
        self.assertIs(data["models"][0]["needs_review"], False)
        self.assertIs(data["models"][1]["needs_review"], False)
        self.assertIs(data["models"][2]["needs_review"], False)


class TestNeedsReviewTrueExports(unittest.TestCase):
    """Export paths that must produce needs_review=True.

    Without these, an implementation that hardcodes `return False` would pass
    every other export assertion: the default fixtures are all False.
    Confidence contradicts the margin gap on purpose.
    """

    def _comp_result(self, margins):
        return ComparisonResult(
            split_ratio="60-20-20",
            models=[
                PerModelResult(
                    model_key="MobileNetV3-Small",
                    status="ok",
                    predicted_class="premium",
                    confidence=0.9900,  # high confidence, flat margins -> must still flag
                    probabilities={"premium": 0.99, "defect": 0.003, "longberry": 0.004, "peaberry": 0.003},
                    error_code=None,
                    latency_ms=41.0,
                    margins=margins,
                )
            ],
            degraded=False,
            failed_count=0,
            total_time_ms=41.0,
        )

    def test_csv_flags_flat_margins_as_true(self):
        csv_str = export_comparison_to_csv(self._comp_result((0.10, 0.05, 2.0, 3.0)))
        rows = list(csv.DictReader(io.StringIO(csv_str)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["confidence"], "0.9900")
        self.assertEqual(rows[0]["needs_review"], "True")

    def test_json_flags_flat_margins_as_true(self):
        json_str = export_comparison_to_json(self._comp_result((0.10, 0.05, 2.0, 3.0)))
        data = json.loads(json_str)
        self.assertIs(data["models"][0]["needs_review"], True)

    def test_csv_flags_all_negative_margins_as_true(self):
        csv_str = export_comparison_to_csv(self._comp_result((-0.5, -1.0, -2.0, -3.0)))
        rows = list(csv.DictReader(io.StringIO(csv_str)))
        self.assertEqual(rows[0]["needs_review"], "True")

    def test_json_flags_all_negative_margins_as_true(self):
        json_str = export_comparison_to_json(self._comp_result((-0.5, -1.0, -2.0, -3.0)))
        data = json.loads(json_str)
        self.assertIs(data["models"][0]["needs_review"], True)

    def test_csv_keeps_active_low_confidence_with_no_margins_false(self):
        # margins=None: no decision values to judge with -> never flagged.
        csv_str = export_comparison_to_csv(self._comp_result(None))
        rows = list(csv.DictReader(io.StringIO(csv_str)))
        self.assertEqual(rows[0]["needs_review"], "False")


if __name__ == "__main__":
    unittest.main()
