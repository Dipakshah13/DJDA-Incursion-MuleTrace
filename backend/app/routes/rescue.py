"""Complaints, Golden Hour rescue, and hold decision routes."""

from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Account, Complaint, Transaction, User
from app.services.holds import decide_hold, get_rescue_plan
from app.services.security import require_roles

router = APIRouter(tags=["Rescue"])


class ComplaintCreate(BaseModel):
    complaint_id: str = Field(min_length=1, max_length=64)
    victim_account: str = Field(min_length=1, max_length=64)
    txn_id: str = Field(min_length=1, max_length=64)
    reported_at: datetime


class HoldDecisionRequest(BaseModel):
    status: str = Field(pattern="^(approved|rejected)$")
    note: str | None = Field(default=None, max_length=500)


@router.get("/complaints", summary="List filed complaints")
def list_complaints(db: Session = Depends(get_db)) -> dict[str, list[dict[str, str]]]:
    rows = db.query(Complaint).order_by(Complaint.reported_at.desc()).all()
    return {
        "complaints": [
            {
                "complaint_id": c.complaint_id,
                "victim_account": c.victim_account,
                "txn_id": c.txn_id,
                "reported_at": c.reported_at.isoformat(),
            }
            for c in rows
        ]
    }


@router.post("/complaints", status_code=status.HTTP_201_CREATED, summary="Create a complaint")
def create_complaint(payload: ComplaintCreate, db: Session = Depends(get_db)) -> dict[str, str]:
    if db.get(Account, payload.victim_account) is None:
        raise HTTPException(status_code=404, detail="Victim account not found.")
    if db.get(Transaction, payload.txn_id) is None:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    existing = db.get(Complaint, payload.complaint_id)
    if existing is not None:
        return {
            "complaint_id": existing.complaint_id,
            "victim_account": existing.victim_account,
            "txn_id": existing.txn_id,
            "reported_at": existing.reported_at.isoformat(),
        }
    c = Complaint(
        complaint_id=payload.complaint_id,
        victim_account=payload.victim_account,
        txn_id=payload.txn_id,
        reported_at=payload.reported_at,
    )
    db.add(c)
    db.commit()
    return {
        "complaint_id": c.complaint_id,
        "victim_account": c.victim_account,
        "txn_id": c.txn_id,
        "reported_at": c.reported_at.isoformat(),
    }


@router.get("/rescue/{complaint_id}", summary="Trace disputed funds and suggest holds")
def rescue_complaint(
    complaint_id: str,
    at: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return get_rescue_plan(db, complaint_id=complaint_id, at=at)


@router.post("/holds/{hold_id}/decision", summary="Approve or reject a suggested hold")
def post_hold_decision(
    hold_id: str,
    payload: HoldDecisionRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("supervisor")),
) -> dict:
    return decide_hold(db, hold_id=hold_id, decision=payload.status, note=payload.note)
