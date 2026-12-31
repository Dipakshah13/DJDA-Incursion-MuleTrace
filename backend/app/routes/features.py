"""Routes for Beat the System (sandbox) and Case Autopilot (summary)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.sandbox import SandboxRequest, simulate_sandbox
from app.services.summary import generate_case_summary

router = APIRouter(tags=["Sandbox & Summary"])


@router.post("/sandbox/simulate", summary="Run in-memory Beat the System simulation")
def post_sandbox_simulate(payload: SandboxRequest) -> dict:
    return simulate_sandbox(payload)


@router.post("/cases/{alert_id}/summary", summary="Generate evidence-grounded case summary")
def post_case_summary(alert_id: str, db: Session = Depends(get_db)) -> dict:
    return generate_case_summary(db, alert_id=alert_id)
