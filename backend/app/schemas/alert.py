"""Pydantic schemas for Alert and Evidence endpoints."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict

from app.schemas.transaction import TransactionResponse


class EvidenceResponse(BaseModel):
    """Serialized representation of an investigation evidence record."""

    model_config = ConfigDict(from_attributes=True)

    evidence_id: str
    alert_id: str
    evidence_type: str
    related_transaction_ids: list[str]
    description: str
    created_at: datetime


class AlertResponse(BaseModel):
    """Serialized representation of a suspicious-account or network alert."""

    model_config = ConfigDict(from_attributes=True)

    alert_id: str
    account_id: str
    network_id: str | None = None
    risk_score: float
    confidence: float = 0.0
    risk_level: str
    signals: list[str]
    model_version: str | None = None
    status: str
    created_at: datetime
    evidence_ids: list[str] = []


class AlertListResponse(BaseModel):
    """Paginated list of alerts."""

    items: list[AlertResponse]
    total: int
    limit: int
    offset: int


class AlertEvidenceDetailResponse(BaseModel):
    """Structured investigation evidence for a specific alert."""

    alert_id: str
    account_id: str
    risk_score: float
    confidence: float = 0.0
    risk_level: str
    model_version: str | None = None
    signals: list[str]
    evidence_items: list[EvidenceResponse]
    related_transactions: list[TransactionResponse]
    connected_accounts: list[str]

