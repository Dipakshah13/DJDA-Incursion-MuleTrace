"""Investigation evidence API route."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.alert import AlertEvidenceDetailResponse
from app.services.alert_service import get_evidence_for_alert

router = APIRouter(prefix="/evidence", tags=["Evidence"])


@router.get(
    "/{alert_id}",
    response_model=AlertEvidenceDetailResponse,
    summary="Get investigation evidence for an alert",
)
def read_alert_evidence(
    alert_id: str,
    db: Session = Depends(get_db),
) -> AlertEvidenceDetailResponse:
    """Return stored evidence, related transactions, connected accounts, and ML signals."""
    return get_evidence_for_alert(db=db, alert_id=alert_id)

