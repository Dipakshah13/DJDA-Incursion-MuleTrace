"""Data ingestion API routes."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.ingestion import IngestionSummary
from app.services.ingestion_service import ingest_transactions_csv, ingest_transactions_json

router = APIRouter(prefix="/data", tags=["Data Ingestion"])


@router.post(
    "/ingest",
    response_model=IngestionSummary,
    status_code=status.HTTP_200_OK,
    summary="Ingest transaction records from a CSV or JSON file",
)
async def ingest_csv(
    file: UploadFile = File(...),
    replace: bool = Query(default=False, description="Clear existing data before importing"),
    db: Session = Depends(get_db),
) -> IngestionSummary:
    """Validate and load a CSV or JSON of transactions into the database."""
    name = (file.filename or "").lower()
    content = await file.read()
    if name.endswith(".json"):
        return ingest_transactions_json(db=db, file_bytes=content, replace=replace)
    if name and not name.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv and .json files are supported.",
        )
    return ingest_transactions_csv(db=db, file_bytes=content, replace=replace)

