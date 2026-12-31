"""Pydantic schemas defining the ML integration contract and detection endpoints."""

from typing import Literal
from pydantic import BaseModel, Field


RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class MLTransactionInput(BaseModel):
    """Transaction record passed to the ML detection module."""

    transaction_id: str
    sender_account: str
    receiver_account: str
    amount: float
    timestamp: str
    channel: str | None = None
    device_id: str | None = None


class MLDetectionInput(BaseModel):
    """Agreed input payload sent to the ML module for one account."""

    account_id: str
    transactions: list[MLTransactionInput]


class MLDetectionOutput(BaseModel):
    """Agreed output payload returned by the ML module.

    Note: risk_score and risk_level are investigative risk indicators,
    not proof of fraud.
    """

    account_id: str
    risk_score: float = Field(ge=0.0, le=100.0)
    confidence: float = Field(default=0.0, ge=0.0, le=100.0)
    risk_level: RiskLevel
    signals: list[str] = []
    model_version: str
    is_mock: bool = False


class DetectionRunRequest(BaseModel):
    """Request body for triggering ML detection."""

    account_id: str | None = Field(
        default=None,
        description="Optional account ID to evaluate. If omitted, evaluates all stored accounts.",
    )


class DetectionRunResponse(BaseModel):
    """Summary and predictions returned after running detection."""

    status: str
    accounts_evaluated: int
    alerts_created: int
    results: list[MLDetectionOutput]

