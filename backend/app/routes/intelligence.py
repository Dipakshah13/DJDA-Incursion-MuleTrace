"""Routes for model metrics, innocent checks, Ring DNA, and Sleeper Watchlist."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Account, Alert, Evidence, Transaction

router = APIRouter(tags=["Intelligence"])

_CACHED_EVAL: dict[str, Any] | None = None


def _ensure_repo_on_path() -> Path:
    repo_root = Path(__file__).resolve().parents[3]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    return repo_root


def _db_to_frames(db: Session) -> dict[str, pd.DataFrame]:
    """Convert stored DB accounts & transactions into detection/ DataFrames."""
    accounts = db.query(Account).all()
    txns = db.query(Transaction).order_by(Transaction.timestamp.asc()).all()

    earliest = (
        min(t.timestamp for t in txns).isoformat()
        if txns
        else "2026-12-01T00:00:00+05:30"
    )
    acc_df = pd.DataFrame(
        [
            {
                "account_id": a.account_id,
                "holder_type": (a.account_type or "individual").lower()
                if (a.account_type or "").lower() in {"individual", "merchant", "payroll", "external"}
                else "individual",
                "opened_at": (a.created_at.isoformat() if a.created_at else earliest),
                "opening_balance": int(a.opening_balance or 0),
            }
            for a in accounts
        ]
    )
    if acc_df.empty:
        acc_df = pd.DataFrame(columns=["account_id", "holder_type", "opened_at", "opening_balance"])

    dev_ids = sorted({t.device_id for t in txns if t.device_id})
    dev_df = pd.DataFrame([{"device_id": d, "device_type": "android"} for d in dev_ids])
    if dev_df.empty:
        dev_df = pd.DataFrame(columns=["device_id", "device_type"])

    ben_ids = sorted({t.receiver_account for t in txns})
    ben_df = pd.DataFrame([{"beneficiary_id": f"BEN_{b}", "account_id": b} for b in ben_ids])
    if ben_df.empty:
        ben_df = pd.DataFrame(columns=["beneficiary_id", "account_id"])

    tx_df = pd.DataFrame(
        [
            {
                "txn_id": t.transaction_id,
                "sender_id": t.sender_account,
                "receiver_id": t.receiver_account,
                "amount": max(1, int(round(t.amount))),
                "timestamp": t.timestamp.isoformat(),
                "channel": t.channel or "UPI",
                "device_id": t.device_id,
                "beneficiary_id": f"BEN_{t.receiver_account}",
            }
            for t in txns
        ]
    )
    if tx_df.empty:
        tx_df = pd.DataFrame(
            columns=[
                "txn_id", "sender_id", "receiver_id", "amount",
                "timestamp", "channel", "device_id", "beneficiary_id",
            ]
        )

    _ensure_repo_on_path()
    from detection.load import validate_frames

    return validate_frames(
        {
            "accounts": acc_df,
            "devices": dev_df,
            "account_devices": pd.DataFrame(columns=["account_id", "device_id", "first_seen"]),
            "beneficiaries": ben_df,
            "transactions": tx_df,
            "complaints": pd.DataFrame(
                columns=["complaint_id", "victim_account", "txn_id", "reported_at"]
            ),
        }
    )


@router.get("/metrics/model", summary="Compare rules vs ML model on the test split")
def get_model_metrics() -> dict[str, Any]:
    global _CACHED_EVAL
    if _CACHED_EVAL is not None:
        return _CACHED_EVAL

    repo_root = _ensure_repo_on_path()
    data_dir = repo_root / "data" / "generated"
    if data_dir.is_dir():
        from detection import evaluate, load_data

        frames = load_data(data_dir)
        _CACHED_EVAL = evaluate(frames)
        return _CACHED_EVAL

    metrics_path = repo_root / "detection" / "artifacts" / "metrics.json"
    if metrics_path.is_file():
        return json.loads(metrics_path.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="Model evaluation metrics not available.")


@router.get("/watchlist", summary="Get unalerted sleeper watchlist accounts")
def get_watchlist(db: Session = Depends(get_db)) -> dict[str, list[dict[str, Any]]]:
    _ensure_repo_on_path()
    from detection.rings import detect_rings_and_watchlist

    frames = _db_to_frames(db)
    alerted = {a.account_id for a in db.query(Account).filter(Account.is_flagged.is_(True)).all()}
    _, watchlist, _ = detect_rings_and_watchlist(frames, alerted_accounts=alerted)
    return {"watchlist": watchlist}


@router.get("/rings", summary="Get connected mule rings (Ring DNA)")
def get_rings(db: Session = Depends(get_db)) -> dict[str, list[dict[str, Any]]]:
    _ensure_repo_on_path()
    from detection.rings import detect_rings_and_watchlist

    frames = _db_to_frames(db)
    alerted = {a.account_id for a in db.query(Account).filter(Account.is_flagged.is_(True)).all()}
    rings, _, _ = detect_rings_and_watchlist(frames, alerted_accounts=alerted)
    return {"rings": rings}


@router.get("/alerts/{alert_id}/details", summary="Get reasons, innocent doubts, gaps, and Ring DNA for an alert")
def get_alert_details(alert_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found.")

    _ensure_repo_on_path()
    from detection.innocent import check_innocent
    from detection.rings import detect_rings_and_watchlist

    frames = _db_to_frames(db)
    innocent_map = check_innocent(frames, account_ids=[alert.account_id])
    innocent = [
        {"code": h.code, "text": h.text, "txn_ids": h.txn_ids}
        for h in innocent_map.get(alert.account_id, [])
    ]

    alerted = {a.account_id for a in db.query(Account).filter(Account.is_flagged.is_(True)).all()}
    rings, _, acc_to_ring = detect_rings_and_watchlist(frames, alerted_accounts=alerted)
    rid = acc_to_ring.get(alert.account_id, "")
    ring_obj = next((r for r in rings if r["ring_id"] == rid), {})

    ev_items = db.query(Evidence).filter(Evidence.alert_id == alert_id).all()
    reasons = [
        {
            "evidence_id": e.evidence_id,
            "text": e.description,
            "txn_ids": e.related_transaction_ids or [],
        }
        for e in ev_items
    ]
    if not reasons and alert.signals:
        reasons = [{"evidence_id": alert.alert_id, "text": s, "txn_ids": []} for s in alert.signals]

    return {
        "alert_id": alert.alert_id,
        "account_id": alert.account_id,
        "risk_score": alert.risk_score,
        "risk_level": alert.risk_level,
        "reasons": reasons,
        "innocent": innocent,
        "gaps": [],
        "ring": ring_obj,
    }
