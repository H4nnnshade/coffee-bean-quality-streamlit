"""Data schemas and domain contracts for prediction outputs."""

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from core.constants import MARGIN_REVIEW_THRESHOLD, NUM_CLASSES


@dataclass(frozen=True)
class ClassProbability:
    """Per-class score output (softmax over OvR margins, not a calibrated probability)."""
    label: str           # defect, longberry, peaberry, premium
    display_name: str    # Defect, Longberry, Peaberry, Premium
    score: float         # 0.0 - 1.0 (relative score over OvR margins)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "display_name": self.display_name,
            "score": self.score,
        }


@dataclass(frozen=True)
class ModelInferenceOutput:
    """Output contract for single model inference."""
    model_name: str
    predicted_class: str
    display_name: str
    confidence: float
    probabilities: List[ClassProbability]
    inference_time_ms: float
    split_ratio: str = "60-20-20"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_name": self.model_name,
            "predicted_class": self.predicted_class,
            "display_name": self.display_name,
            "confidence": self.confidence,
            "probabilities": [p.to_dict() for p in self.probabilities],
            "inference_time_ms": self.inference_time_ms,
            "split_ratio": self.split_ratio,
        }


def needs_review(
    status: str,
    margins: Optional[Tuple[float, ...]],
    gap_threshold: float = MARGIN_REVIEW_THRESHOLD,
) -> bool:
    """
    Pure review rule: flag a result when the top-1/top-2 OvR margin gap is not
    wide enough to trust, or when no class cleared the decision boundary
    (every margin <= 0, the out-of-distribution escape).

    A missing margin vector means the caller had no decision values to judge
    with (failed inference, or a result built without margins); that is never
    flagged, never an exception. Non-flat or wrong-length vectors are a
    programming error and raise ValueError.
    """
    if status != "ok" or margins is None:
        return False
    try:
        seq = tuple(margins)
    except TypeError as exc:
        raise ValueError(
            f"margins must be a flat sequence of {NUM_CLASSES} numbers, got {margins!r}"
        ) from exc
    # Reject nested / 2-D vectors (e.g. decision_function of shape (4, 1) or a
    # batched (n, NUM_CLASSES) block) before any float() coercion can flatten them.
    if any(getattr(v, "ndim", 0) != 0 for v in seq):
        raise ValueError(
            f"margins must be one-dimensional, got shape {getattr(margins, 'shape', None)}"
        )
    try:
        values = tuple(float(v) for v in seq)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"margins must be a flat sequence of {NUM_CLASSES} numbers, got {margins!r}"
        ) from exc
    if len(values) != NUM_CLASSES:
        raise ValueError(
            f"margins must contain exactly {NUM_CLASSES} values, got {len(values)}"
        )
    # Fail-closed, and only after shape + numeric coercion: a non-finite margin
    # means the model produced garbage, which is never "safe to accept". Keeping
    # the finite check below the shape guards also stops it from running on numpy
    # sub-arrays (which would raise on a (4, 1) column instead of rejecting it).
    if not all(math.isfinite(v) for v in values):
        return True
    ranked = sorted(values, reverse=True)
    gap = ranked[0] - ranked[1]
    return gap <= gap_threshold or ranked[0] <= 0.0


@dataclass(frozen=True)
class PerModelResult:
    """
    Contract for individual model in a comparison run.
    Failed models are represented with status='failed' rather than omitted.
    """
    model_key: str                     # Exactly one of MODEL_KEYS
    status: str                        # "ok" | "failed"
    predicted_class: Optional[str]     # None when failed
    confidence: Optional[float]        # softmax over margin
    probabilities: Optional[Dict[str, float]]
    error_code: Optional[str]          # ARTIFACT_MISSING, ARTIFACT_INTEGRITY, INVALID_REQUEST, INFERENCE_ERROR
    latency_ms: Optional[float]
    margins: Optional[Tuple[float, ...]] = None   # raw OvR decision_function values, flat, len == NUM_CLASSES

    @property
    def needs_review(self) -> bool:
        """
        Computed property: delegates to the module-level margin rule.
        Confidence is no longer consulted; see core.constants.MARGIN_REVIEW_THRESHOLD.

        Consumed by the comparison card review strip (ARCHITECTURE.md §19.12):
        the UI reads this property, never re-derives the rule from margins.
        """
        return needs_review(self.status, self.margins)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_key": self.model_key,
            "status": self.status,
            "predicted_class": self.predicted_class,
            "confidence": self.confidence,
            "probabilities": self.probabilities,
            "error_code": self.error_code,
            "latency_ms": self.latency_ms,
            "needs_review": self.needs_review,
        }


@dataclass(frozen=True)
class ComparisonResult:
    """
    Contract for aggregated multi-model inference across a scenario.
    Maintains strictly ordered, positional results for each model in MODEL_KEYS.
    """
    split_ratio: str
    models: List[PerModelResult]       # Length strictly == len(MODEL_KEYS), order == MODEL_KEYS
    degraded: bool                     # True if 1 <= failed_count < len(MODEL_KEYS)
    failed_count: int
    total_time_ms: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "split_ratio": self.split_ratio,
            "models": [m.to_dict() for m in self.models],
            "degraded": self.degraded,
            "failed_count": self.failed_count,
            "total_time_ms": self.total_time_ms,
        }
