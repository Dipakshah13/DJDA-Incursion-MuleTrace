"""Dashboard metrics API route."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.metrics import MetricsResponse
from app.services.alert_service import get_dashboard_metrics

router = APIRouter(prefix="/metrics", tags=["Metrics"])


@router.get("", response_model=MetricsResponse, summary="Get dashboard metrics")
def read_metrics(db: Session = Depends(get_db)) -> MetricsResponse:
    """Return live aggregate statistics from stored database records."""
    return get_dashboard_metrics(db=db)

