"""Pydantic schemas for CSV data ingestion responses."""

from pydantic import BaseModel


class RowValidationError(BaseModel):
    """Describes why a specific CSV row was rejected during ingestion."""

    row_number: int
    transaction_id: str | None = None
    reason: str


class IngestionSummary(BaseModel):
    """Summary returned after processing an uploaded transaction CSV."""

    status: str
    total_records: int
    valid_records: int
    invalid_records: int
    duplicate_records: int
    accounts_created: int
    errors: list[RowValidationError] = []

