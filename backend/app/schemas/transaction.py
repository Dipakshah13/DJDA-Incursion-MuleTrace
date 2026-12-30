"""Pydantic schemas for Transaction endpoints."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class TransactionResponse(BaseModel):
    """Serialized representation of a stored transaction."""

    model_config = ConfigDict(from_attributes=True)

    transaction_id: str
    sender_account: str
    receiver_account: str
    amount: float
    timestamp: datetime
    channel: str | None = None
    device_id: str | None = None
    remarks: str | None = None
    created_at: datetime


class TransactionListResponse(BaseModel):
    """Paginated list of transactions."""

    items: list[TransactionResponse]
    total: int
    limit: int
    offset: int

