"""Transaction API routes."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.transaction import TransactionListResponse, TransactionResponse
from app.services.alert_service import get_transaction_by_id, list_transactions

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=TransactionListResponse, summary="List transactions")
def read_transactions(
    account_id: str | None = Query(
        default=None, description="Filter transactions where account is sender or receiver"
    ),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    """Retrieve stored transactions with optional account filter and pagination."""
    return list_transactions(db=db, account_id=account_id, limit=limit, offset=offset)


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Get transaction details",
)
def read_transaction(transaction_id: str, db: Session = Depends(get_db)) -> TransactionResponse:
    """Retrieve a single transaction by ID."""
    return get_transaction_by_id(db=db, transaction_id=transaction_id)

