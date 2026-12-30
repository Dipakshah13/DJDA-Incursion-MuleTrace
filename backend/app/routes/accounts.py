"""Account API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.account import AccountListResponse, AccountResponse
from app.services.alert_service import get_account_by_id, list_accounts

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("", response_model=AccountListResponse, summary="List accounts")
def read_accounts(
    search: str | None = Query(default=None, description="Filter by account ID or holder"),
    flagged_only: bool = Query(default=False, description="Return only flagged accounts"),
    risk_level: str | None = Query(default=None, description="Filter by risk level (LOW/MEDIUM/HIGH/CRITICAL)"),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> AccountListResponse:
    """Retrieve stored accounts with optional filtering and pagination."""
    return list_accounts(
        db=db,
        search=search,
        flagged_only=flagged_only,
        risk_level=risk_level,
        limit=limit,
        offset=offset,
    )


@router.get("/{account_id}", response_model=AccountResponse, summary="Get account details")
def read_account(account_id: str, db: Session = Depends(get_db)) -> AccountResponse:
    """Retrieve a single account by ID."""
    return get_account_by_id(db=db, account_id=account_id)

