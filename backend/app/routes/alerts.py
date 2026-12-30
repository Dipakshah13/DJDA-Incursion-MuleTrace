"""Alert API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.alert import AlertListResponse, AlertResponse
from app.services.alert_service import get_alert_by_id, list_alerts

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=AlertListResponse, summary="List alerts")
def read_alerts(
    risk_level: str | None = Query(default=None, description="Filter by risk level"),
    status: str | None = Query(default=None, description="Filter by investigation status"),
    account_id: str | None = Query(default=None, description="Filter by account ID"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> AlertListResponse:
    """Retrieve suspicious-account and network alerts."""
    return list_alerts(
        db=db,
        risk_level=risk_level,
        alert_status=status,
        account_id=account_id,
        limit=limit,
        offset=offset,
    )


@router.get("/{alert_id}", response_model=AlertResponse, summary="Get alert details")
def read_alert(alert_id: str, db: Session = Depends(get_db)) -> AlertResponse:
    """Retrieve a single alert by ID along with evidence references."""
    return get_alert_by_id(db=db, alert_id=alert_id)

