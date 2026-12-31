"""Hold suggestion and analyst sign-off service (Golden Hour rescue)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.database.models import Account, Complaint, Hold
from app.services.trace import trace_complaint

MIN_HOLD_AMOUNT = 500


def get_rescue_plan(
    db: Session,
    complaint_id: str,
    at: datetime | None = None,
) -> dict[str, Any]:
    """Run FIFO trace for ``complaint_id`` and upsert idempotent hold suggestions."""
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Complaint '{complaint_id}' not found.",
        )

    trace = trace_complaint(db, complaint, at=at)
    accounts = {a.account_id: a for a in db.query(Account).all()}
    existing_holds = {
        h.account_id: h
        for h in db.query(Hold).filter(Hold.complaint_id == complaint_id).all()
    }

    candidates: list[tuple[float, dict[str, Any]]] = []
    for aid, disp_amt in trace["per_account_disputed"].items():
        if disp_amt < MIN_HOLD_AMOUNT:
            continue
        acc = accounts.get(aid)
        if acc is None:
            continue
        risk = int(round(acc.risk_score or 0))
        htype = (acc.account_type or "").lower()
        looks_genuine = (htype in {"merchant", "payroll"}) and not bool(acc.is_flagged)

        hold = existing_holds.get(aid)
        if hold is None:
            hold_id = f"H_{complaint_id}_{aid}"
            hold = Hold(
                hold_id=hold_id,
                complaint_id=complaint_id,
                account_id=aid,
                amount=int(disp_amt),
                status="suggested",
            )
            db.add(hold)
            existing_holds[aid] = hold
        elif hold.status == "suggested":
            hold.amount = int(disp_amt)

        priority_score = disp_amt * (risk / 100.0 + 0.1)
        candidates.append(
            (
                priority_score,
                {
                    "hold_id": hold.hold_id,
                    "account_id": aid,
                    "amount": int(min(hold.amount, disp_amt)),
                    "risk": risk,
                    "looks_genuine": looks_genuine,
                    "status": hold.status,
                    "decided_at": hold.decided_at.isoformat() if hold.decided_at else None,
                    "note": hold.note,
                    "txn_ids": trace["disputed_txns_by_account"].get(aid, []),
                },
            )
        )

    db.commit()
    candidates.sort(key=lambda item: item[0], reverse=True)

    return {
        "complaint_id": trace["complaint_id"],
        "at": trace["at"],
        "disputed": trace["disputed"],
        "recoverable": trace["recoverable"],
        "cashed_out": trace["cashed_out"],
        "holds": [item[1] for item in candidates],
        "timeline": trace["timeline"],
    }


def decide_hold(
    db: Session,
    hold_id: str,
    decision: str,
    note: str | None = None,
) -> dict[str, Any]:
    """Approve or reject a hold after rechecking current disputed balance."""
    if decision not in {"approved", "rejected"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Decision status must be 'approved' or 'rejected'.",
        )

    hold = db.get(Hold, hold_id)
    if hold is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Hold '{hold_id}' not found.",
        )

    if decision == "approved":
        complaint = db.get(Complaint, hold.complaint_id)
        if complaint is not None:
            latest = trace_complaint(db, complaint)
            avail = latest["per_account_disputed"].get(hold.account_id, 0)
            if avail < MIN_HOLD_AMOUNT:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Disputed balance on {hold.account_id} is now ₹{avail} (< ₹{MIN_HOLD_AMOUNT}).",
                )
            hold.amount = min(int(hold.amount), int(avail))

    hold.status = decision
    hold.decided_at = datetime.now(timezone.utc)
    hold.note = note
    db.commit()
    db.refresh(hold)

    return {
        "hold_id": hold.hold_id,
        "complaint_id": hold.complaint_id,
        "account_id": hold.account_id,
        "amount": hold.amount,
        "status": hold.status,
        "decided_at": hold.decided_at.isoformat() if hold.decided_at else None,
        "note": hold.note,
    }
