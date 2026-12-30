"""Data ingestion API routes."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.ingestion import IngestionSummary
from app.services.ingestion_service import ingest_transactions_csv

router = APIRouter(prefix="/data", tags=["Data Ingestion"])


@router.post(
    "/ingest",
    response_model=IngestionSummary,
    status_code=status.HTTP_200_OK,
    summary="Ingest transaction records from a CSV file",
)
async def ingest_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> IngestionSummary:
    """Validate and load a CSV of transactions into SQLite."""
    if file.filename and not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported.",
        )

    content = await file.read()
    return ingest_transactions_csv(db=db, file_bytes=content)

