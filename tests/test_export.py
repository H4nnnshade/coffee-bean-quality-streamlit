"""Unit tests for services/export.py (S6)."""

import csv
import inspect
import io
import json
import unittest

import numpy as np

from core.schemas import ComparisonResult, PerModelResult, needs_review
from services.export import export_comparison_to_csv, export_comparison_to_json
from services.predictor import _margin_tuple, _predict_one_model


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
        # gap 2.90 > MARGIN_REVIEW_THRESHOLD (1.00), so the gap disjunct is False
        # and only the "no class cleared the boundary" disjunct can flag this.
        csv_str = export_comparison_to_csv(self._comp_result((-0.10, -3.0, -4.0, -5.0)))
        rows = list(csv.DictReader(io.StringIO(csv_str)))
        self.assertEqual(rows[0]["needs_review"], "True")

    def test_json_flags_all_negative_margins_as_true(self):
        # same wide-gap all-negative vector as the CSV twin above.
        json_str = export_comparison_to_json(self._comp_result((-0.10, -3.0, -4.0, -5.0)))
        data = json.loads(json_str)
        self.assertIs(data["models"][0]["needs_review"], True)

    def test_csv_keeps_active_low_confidence_with_no_margins_false(self):
        # margins=None: no decision values to judge with -> never flagged.
        csv_str = export_comparison_to_csv(self._comp_result(None))
        rows = list(csv.DictReader(io.StringIO(csv_str)))
        self.assertEqual(rows[0]["needs_review"], "False")

class TestMarginRuleGuards(unittest.TestCase):
    """Direct guards on the margin rule and its boundary converter.

    The export fixtures alone cannot prove these: they only exercise the (4,)
    path. Each case below fails if the corresponding guard is removed.
    """

    def test_batched_margins_raise(self):
        with self.assertRaises(ValueError):
            needs_review("ok", np.zeros((5, 4)))

    def test_column_margins_raise(self):
        with self.assertRaises(ValueError):
            needs_review("ok", np.zeros((4, 1)))

    def test_wrong_length_margins_raise(self):
        with self.assertRaises(ValueError):
            needs_review("ok", tuple([0.1] * 20))

    def test_non_numeric_margins_raise(self):
        with self.assertRaises(ValueError):
            needs_review("ok", ("a", "b", "c", "d"))

    def test_boundary_rejects_column_shape(self):
        # (4, 1) is the shape decision_function yields for a single sample fed
        # as a column; np.ravel would flatten it to four zeros and lie.
        with self.assertRaises(ValueError):
            _margin_tuple(np.zeros((4, 1)))

    def test_boundary_rejects_batched_shape(self):
        with self.assertRaises(ValueError):
            _margin_tuple(np.zeros((5, 4)))

    def test_boundary_accepts_flat_and_single_row(self):
        self.assertEqual(_margin_tuple(np.array([0.5, -1.0, -2.0, -3.0])),
                         (0.5, -1.0, -2.0, -3.0))
        self.assertEqual(_margin_tuple(np.array([[0.5, -1.0, -2.0, -3.0]])),
                         (0.5, -1.0, -2.0, -3.0))

    def test_non_finite_margins_fail_closed(self):
        nan = float("nan")
        inf = float("inf")
        # Non-finite margins mean the model produced garbage; that is never
        # "safe to accept", so the rule must flag instead of silently passing.
        self.assertIs(needs_review("ok", (nan, nan, nan, nan)), True)   # isfinite -> flag
        self.assertIs(needs_review("ok", (inf, 0.0, 0.0, 0.0)), True)   # isfinite -> flag

    def test_non_finite_margins_do_not_override_failed_status(self):
        # Short-circuit order: a failed model is never "needs review", even
        # when its margins are non-finite. The isfinite guard sits below it.
        nan = float("nan")
        # isfinite never runs: the status short-circuit returns first.
        self.assertIs(needs_review("failed", (nan, nan, nan, nan)), False)

    def test_column_shape_still_raises_with_non_finite_guard(self):
        # The fail-closed check must run after coercion: a (4, 1) column is a
        # contract violation, not a review verdict.
        with self.assertRaises(ValueError):
            needs_review("ok", np.zeros((4, 1)))

    def test_all_negative_wide_gap_flags_only_via_disjunction(self):
        # gap 2.90 > 1.00, so the gap disjunct is silent; only "no class cleared
        # the boundary" can produce True here.
        self.assertIs(needs_review("ok", (-0.10, -3.0, -4.0, -5.0)), True)


class TestPredictorWiring(unittest.TestCase):
    """The margin vector must actually reach PerModelResult from the predictor."""

    def test_predict_one_model_passes_margins(self):
        source = inspect.getsource(_predict_one_model)
        self.assertIn("margins=margins", source)
        self.assertIn("_margin_tuple(", source)


if __name__ == "__main__":
    unittest.main()
