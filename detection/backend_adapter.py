"""Adapter bridging the backend's per-account MLDetectionInput contract to detection/."""

from __future__ import annotations

from typing import Any

import pandas as pd

from detection.anomaly import score_anomalies
from detection.config import ARTIFACTS_DIR
from detection.features import build_features
from detection.load import validate_frames
from detection.model import MuleModelBundle
from detection.rules import run_rules
from detection.scoring import compute_completeness, score_accounts

_CACHED_BUNDLE: MuleModelBundle | None = None
_BUNDLE_LOADED = False


def _get_bundle() -> MuleModelBundle | None:
    global _CACHED_BUNDLE, _BUNDLE_LOADED
    if not _BUNDLE_LOADED:
        _CACHED_BUNDLE = MuleModelBundle.load(ARTIFACTS_DIR)
        _BUNDLE_LOADED = True
    return _CACHED_BUNDLE


def _risk_level(risk: int) -> str:
    if risk >= 85:
        return "CRITICAL"
    if risk >= 70:
        return "HIGH"
    if risk >= 45:
        return "MEDIUM"
    return "LOW"


def predict_account(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one account from backend MLDetectionInput dict and return MLDetectionOutput dict."""
    account_id = str(payload["account_id"])
    raw_txns = payload.get("transactions", [])

    if not raw_txns:
        return {
            "account_id": account_id,
            "risk_score": 0.0,
            "risk_level": "LOW",
            "signals": ["No transactions recorded for this account."],
            "model_version": "muletrace-xgb-v1",
            "is_mock": False,
        }

    # Build minimal contract-compliant DataFrames for this account's neighborhood
    acc_ids: set[str] = {account_id}
    dev_ids: set[str] = set()
    txn_rows: list[dict[str, Any]] = []
    ben_ids: set[str] = set()

    for tx in raw_txns:
        s = str(tx["sender_account"])
        r = str(tx["receiver_account"])
        acc_ids.add(s)
        acc_ids.add(r)
        ben_ids.add(r)
        dev = tx.get("device_id")
        if dev:
            dev_ids.add(str(dev))
        txn_rows.append(
            {
                "txn_id": str(tx["transaction_id"]),
                "sender_id": s,
                "receiver_id": r,
                "amount": max(1, int(round(float(tx["amount"])))),
                "timestamp": str(tx["timestamp"]),
                "channel": str(tx.get("channel") or "UPI"),
                "device_id": str(dev) if dev else None,
                "beneficiary_id": f"BEN_{r}",
            }
        )

    earliest_ts = min(t["timestamp"] for t in txn_rows)
    frames = validate_frames(
        {
            "accounts": pd.DataFrame(
                [
                    {
                        "account_id": aid,
                        "holder_type": "individual",
                        "opened_at": earliest_ts,
                        "opening_balance": 0,
                    }
                    for aid in sorted(acc_ids)
                ]
            ),
            "devices": pd.DataFrame(
                [{"device_id": did, "device_type": "android"} for did in sorted(dev_ids)],
                columns=["device_id", "device_type"],
            ),
            "account_devices": pd.DataFrame(
                columns=["account_id", "device_id", "first_seen"]
            ),
            "beneficiaries": pd.DataFrame(
                [
                    {"beneficiary_id": f"BEN_{aid}", "account_id": aid}
                    for aid in sorted(ben_ids)
                ]
            ),
            "transactions": pd.DataFrame(txn_rows),
            "complaints": pd.DataFrame(
                columns=["complaint_id", "victim_account", "txn_id", "reported_at"]
            ),
        }
    )

    rule_hits = run_rules(frames)
    features = build_features(frames)
    outliers = score_anomalies(features)
    bundle = _get_bundle()
    probs = bundle.predict_proba(features) if bundle is not None else None
    shap_map = bundle.explain_top3(features) if bundle is not None else {}
    comp = compute_completeness(frames)

    scored = score_accounts(
        account_ids=[account_id],
        rule_hits=rule_hits,
        outlier_scores=outliers,
        probabilities=probs,
        completeness_map=comp,
    )[account_id]

    signals = [h.text for h in rule_hits.get(account_id, [])]
    for sig in shap_map.get(account_id, []):
        if sig["direction"] == "increases_risk":
            signals.append(f"ML signal: {sig['feature']}={sig['value']} (+{sig['impact']})")
    if not signals:
        signals.append("Baseline account activity; no high-risk rules triggered.")

    return {
        "account_id": account_id,
        "risk_score": float(scored.risk),
        "confidence": round(float(scored.confidence) * 100.0, 1),
        "risk_level": _risk_level(scored.risk),
        "signals": signals,
        "model_version": "muletrace-xgb-v1" if bundle is not None else "muletrace-rules-fallback",
        "is_mock": False,
    }
