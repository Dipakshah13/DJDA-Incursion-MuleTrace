"""Pydantic schemas for Account endpoints."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class AccountResponse(BaseModel):
    """Serialized representation of a stored account."""

    model_config = ConfigDict(from_attributes=True)

    account_id: str
    account_holder: str | None = None
    account_type: str | None = None
    ifsc_code: str | None = None
    risk_score: float
    risk_level: str
    is_flagged: bool
    created_at: datetime


class AccountListResponse(BaseModel):
    """Paginated list of accounts."""

    items: list[AccountResponse]
    total: int
    limit: int
    offset: int

