"""Evaluation comparing rule-based detection against the ML pipeline on the test split."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

import numpy as np

from detection.config import ALERT_RISK_THRESHOLD, ARTIFACTS_DIR
from detection.model import _assign_time_splits
from detection.pipeline import run_detection
from detection.rules import run_rules


def _compute_binary_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, latency_ms: float
) -> dict[str, float]:
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    false_alert_rate = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return {
        "precision": round(float(precision), 4),
        "recall": round(float(recall), 4),
        "f1": round(float(f1), 4),
        "false_alert_rate": round(float(false_alert_rate), 4),
        "latency_ms": round(float(latency_ms), 2),
    }


def evaluate(
    frames: dict[str, Any],
    artifacts_dir: Optional[Path | str] = ARTIFACTS_DIR,
) -> dict[str, dict[str, float]]:
    """Evaluate rules vs. model on the same held-out test period (days 25-30)."""
    if "labels" not in frames:
        raise ValueError("labels.csv is required for evaluation.")

    labels_df = frames["labels"].set_index("account_id")["is_mule"].astype(int)
    (_, _, test_end), splits = _assign_time_splits(frames)
    test_ids = splits["test"]

    # Fallback for tiny datasets (e.g. demo fixtures) where test split may be empty
    if not test_ids or labels_df.loc[test_ids].nunique() < 2:
        test_ids = labels_df.index.astype(str).tolist()
        test_end = frames["transactions"]["timestamp"].max()

    y_true = labels_df.loc[test_ids].to_numpy(dtype=np.int32)

    # 1. Evaluate rules on test_end
    t0 = time.perf_counter()
    rule_hits = run_rules(frames, as_of=test_end)
    rules_ms = (time.perf_counter() - t0) * 1000.0
    y_pred_rules = np.array(
        [1 if len(rule_hits.get(aid, [])) >= 1 else 0 for aid in test_ids],
        dtype=np.int32,
    )

    # 2. Evaluate model pipeline on test_end
    t1 = time.perf_counter()
    out = run_detection(frames, as_of=test_end, artifacts_dir=artifacts_dir)
    model_ms = (time.perf_counter() - t1) * 1000.0
    scores = out["scores"]
    y_pred_model = np.array(
        [1 if scores.get(aid, 0) >= ALERT_RISK_THRESHOLD else 0 for aid in test_ids],
        dtype=np.int32,
    )

    return {
        "rules": _compute_binary_metrics(y_true, y_pred_rules, rules_ms),
        "model": _compute_binary_metrics(y_true, y_pred_model, model_ms),
    }
