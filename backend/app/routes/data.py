"""Data ingestion API routes."""

import csv
import io
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Account, Complaint, Transaction
from app.schemas.ingestion import IngestionSummary
from app.services.detection_service import run_detection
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


@router.post(
    "/load-demo",
    response_model=IngestionSummary,
    status_code=status.HTTP_200_OK,
    summary="One-click load of connected subset from data/generated/, detection, and complaints",
)
def load_demo_data(db: Session = Depends(get_db)) -> IngestionSummary:
    """Load a connected, UI-friendly subset of data/generated/transactions.csv and complaints.csv."""
    gen_dir = Path(__file__).resolve().parents[3] / "data" / "generated"
    tx_path = gen_dir / "transactions.csv"
    cmp_path = gen_dir / "complaints.csv"

    if not tx_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="data/generated/transactions.csv not found on server.",
        )

    complaints_rows: list[dict[str, str]] = []
    seed_accounts: set[str] = set()
    seed_txns: set[str] = set()
    if cmp_path.is_file():
        with cmp_path.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                complaints_rows.append(row)
                seed_accounts.add(row["victim_account"].strip())
                seed_txns.add(row["txn_id"].strip())

    with tx_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = reader.fieldnames or []
        all_rows = list(reader)

    # First include all complaint transactions and expand 1-2 hops so trails are intact,
    # capped at 350 rows for fast ingestion & crisp UI rendering.
    selected_rows: list[dict[str, str]] = []
    selected_ids: set[str] = set()

    for row in all_rows:
        tid = row["txn_id"].strip()
        if tid in seed_txns or row["sender_id"].strip() in seed_accounts:
            selected_rows.append(row)
            selected_ids.add(tid)
            seed_accounts.add(row["sender_id"].strip())
            seed_accounts.add(row["receiver_id"].strip())

    for row in all_rows:
        if len(selected_rows) >= 350:
            break
        tid = row["txn_id"].strip()
        if tid in selected_ids:
            continue
        if row["sender_id"].strip() in seed_accounts or row["receiver_id"].strip() in seed_accounts:
            selected_rows.append(row)
            selected_ids.add(tid)

    for row in all_rows:
        if len(selected_rows) >= 350:
            break
        tid = row["txn_id"].strip()
        if tid not in selected_ids:
            selected_rows.append(row)
            selected_ids.add(tid)

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(selected_rows)

    summary = ingest_transactions_csv(
        db=db,
        file_bytes=buf.getvalue().encode("utf-8"),
        replace=True,
    )
    run_detection(db=db)

    for row in complaints_rows:
        cid = row["complaint_id"].strip()
        v_acc = row["victim_account"].strip()
        tid = row["txn_id"].strip()
        if db.get(Complaint, cid) is not None:
            continue
        if db.get(Account, v_acc) is None or db.get(Transaction, tid) is None:
            continue
        db.add(
            Complaint(
                complaint_id=cid,
                victim_account=v_acc,
                txn_id=tid,
                reported_at=datetime.fromisoformat(row["reported_at"].strip()),
            )
        )
    db.commit()

    return summary

