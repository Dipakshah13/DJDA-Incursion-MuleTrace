"""Unsupervised anomaly detection using scikit-learn Isolation Forest."""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from detection.config import RANDOM_SEED
from detection.features import FEATURE_COLUMNS


class AnomalyDetector:
    """Isolation Forest wrapper that outputs outlier scores in [0, 1]."""

    def __init__(self, contamination: float = 0.05, random_state: int = RANDOM_SEED) -> None:
        self.scaler = StandardScaler()
        self.model = IsolationForest(
            n_estimators=150,
            contamination=contamination,
            random_state=random_state,
            n_jobs=-1,
        )
        self.is_fitted = False

    def fit(self, features: pd.DataFrame) -> "AnomalyDetector":
        X = features[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        self.is_fitted = True
        return self

    def score(self, features: pd.DataFrame) -> dict[str, float]:
        """Return per-account outlier score in [0.0, 1.0] (higher = more anomalous)."""
        if features.empty:
            return {}
        if len(features) < 2:
            return {str(idx): 0.0 for idx in features.index}

        X = features[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
        if not self.is_fitted:
            self.fit(features)
        X_scaled = self.scaler.transform(X)
        # decision_function > 0 for inliers, < 0 for outliers; shift so boundary=0.5
        raw = 0.5 - self.model.decision_function(X_scaled)
        clipped = np.clip(raw, 0.0, 1.0)
        return {str(idx): float(val) for idx, val in zip(features.index, clipped)}


def score_anomalies(
    features: pd.DataFrame, detector: Optional[AnomalyDetector] = None
) -> dict[str, float]:
    """Convenience helper to score accounts using a fitted or fresh AnomalyDetector."""
    det = detector if detector is not None else AnomalyDetector()
    return det.score(features)
