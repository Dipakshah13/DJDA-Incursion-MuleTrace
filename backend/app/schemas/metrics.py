"""Pydantic schema for dashboard metrics."""

from pydantic import BaseModel


class MetricsResponse(BaseModel):
    """Aggregate statistics computed directly from stored SQLite data."""

    total_accounts: int
    total_transactions: int
    flagged_accounts: int
    total_alerts: int
    high_risk_alerts: int
    total_transaction_volume: float

