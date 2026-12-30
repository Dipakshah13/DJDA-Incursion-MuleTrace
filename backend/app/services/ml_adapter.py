"""ML integration adapters.

Separates the temporary mock adapter from real ML module execution so the
ML developer can plug in their Python detector without modifying routes.
"""

import sys
from pathlib import Path
from typing import Any, Protocol

from app.core.config import settings
from app.schemas.detection import MLDetectionInput


class MLIntegrationError(Exception):
    """Raised when the ML module is unavailable or fails during inference."""


class MLAdapter(Protocol):
    """Interface that any ML detector adapter must implement."""

    def predict(self, payload: MLDetectionInput) -> dict[str, Any]:
        """Return a raw prediction dictionary matching MLDetectionOutput."""


class MockMLAdapter:
    """TEMPORARY MOCK ADAPTER for integration testing only.

    Does NOT represent a trained ML model. Computes a simple deterministic
    heuristic from transaction volume/count so end-to-end APIs can be tested
    until Developer 3's ML module is connected.
    """

    model_version = "mock-v1"

    def predict(self, payload: MLDetectionInput) -> dict[str, Any]:
        """Return a deterministic mock risk assessment for an account."""
        txs = payload.transactions
        tx_count = len(txs)
        total_amount = sum(t.amount for t in txs)
        inflow_count = sum(1 for t in txs if t.receiver_account == payload.account_id)
        outflow_count = sum(1 for t in txs if t.sender_account == payload.account_id)

        signals: list[str] = []
        score = 15.0

        if tx_count >= 4:
            score += 30.0
            signals.append(f"[MOCK] High transaction velocity ({tx_count} transfers)")
        if inflow_count >= 2 and outflow_count >= 1:
            score += 30.0
            signals.append("[MOCK] Rapid pass-through (both inflows and outflows observed)")
        if total_amount >= 100_000:
            score += 20.0
            signals.append(f"[MOCK] Elevated cumulative volume ({total_amount:,.2f})")

        score = min(score, 95.0)
        if score >= 80:
            risk_level = "HIGH"
        elif score >= 50:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        if not signals:
            signals.append("[MOCK] Baseline transaction activity")

        return {
            "account_id": payload.account_id,
            "risk_score": score,
            "risk_level": risk_level,
            "signals": signals,
            "model_version": self.model_version,
            "is_mock": True,
        }


class ExternalMLAdapter:
    """Adapter for Developer 3's real Python ML detection module."""

    def predict(self, payload: MLDetectionInput) -> dict[str, Any]:
        """Invoke the external ML module or raise MLIntegrationError if unavailable."""
        try:
            # Expected integration hook once ML module is added to the repo:
            # from ml.detector import predict_account
            from ml.detector import predict_account  # type: ignore[import-not-found]
        except ImportError as exc:
            raise MLIntegrationError(
                "External ML module ('ml.detector.predict_account') is not installed or available."
            ) from exc

        try:
            return predict_account(payload.model_dump())
        except Exception as exc:
            raise MLIntegrationError(f"ML model execution failed: {exc}") from exc


class DetectionEngineAdapter:
    """Adapter invoking the real MuleTrace detection/ engine (XGBoost + Isolation Forest + Rules + SHAP)."""

    def predict(self, payload: MLDetectionInput) -> dict[str, Any]:
        repo_root = str(Path(__file__).resolve().parents[3])
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)
        try:
            from detection.backend_adapter import predict_account
        except ImportError as exc:
            raise MLIntegrationError(
                f"MuleTrace detection engine unavailable: {exc}"
            ) from exc

        try:
            return predict_account(payload.model_dump())
        except Exception as exc:
            raise MLIntegrationError(f"Detection engine execution failed: {exc}") from exc


def get_ml_adapter() -> MLAdapter:
    """Return the configured ML adapter (mock or real detection engine)."""
    if settings.use_mock_ml:
        return MockMLAdapter()
    return DetectionEngineAdapter()

