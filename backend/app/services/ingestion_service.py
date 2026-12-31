"""CSV transaction ingestion service with validation and duplicate protection."""

import io
import json
from datetime import datetime, timezone
import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.database.models import Account, Alert, Complaint, Evidence, Hold, Transaction
from app.schemas.ingestion import IngestionSummary, RowValidationError

REQUIRED_COLUMNS = {
    "transaction_id",
    "sender_account",
    "receiver_account",
    "amount",
    "timestamp",
}


def _clean_str(value: object) -> str | None:
    """Convert a pandas cell to a trimmed string, or None if missing/NaN."""
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text if text else None


def _parse_timestamp(value: object) -> datetime | None:
    """Parse a timestamp value into a timezone-aware UTC datetime."""
    if value is None or pd.isna(value):
        return None
    try:
        parsed = pd.to_datetime(value, utc=True)
        if pd.isna(parsed):
            return None
        return parsed.to_pydatetime().replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def _clear_existing_data(db: Session) -> None:
    """Remove prior dataset records so a new import does not mix with old data."""
    db.query(Hold).delete()
    db.query(Complaint).delete()
    db.query(Evidence).delete()
    db.query(Alert).delete()
    db.query(Transaction).delete()
    db.query(Account).delete()
    db.flush()


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [str(col).strip() for col in df.columns]
    alias_map = {
        "txn_id": "transaction_id",
        "sender_id": "sender_account",
        "receiver_id": "receiver_account",
    }
    rename = {k: v for k, v in alias_map.items() if k in df.columns and v not in df.columns}
    if rename:
        df = df.rename(columns=rename)
    return df


def ingest_transactions_json(
    db: Session, file_bytes: bytes, replace: bool = False
) -> IngestionSummary:
    """Parse, validate, and store transactions from a JSON list."""
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded JSON file is empty.",
        )
    try:
        payload = json.loads(file_bytes.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to parse JSON file: {exc}",
        ) from exc
    if isinstance(payload, dict) and isinstance(payload.get("transactions"), list):
        df = pd.DataFrame(payload["transactions"])
        summary = _ingest_dataframe(db=db, df=df, replace=replace)
        if isinstance(payload.get("accounts"), list):
            from app.database.models import Account
            for a in payload["accounts"]:
                acc = db.get(Account, str(a.get("account_id", "")).strip())
                if acc is not None:
                    if a.get("holder_type"):
                        acc.account_type = str(a["holder_type"])
                    if a.get("holder_name"):
                        acc.account_holder = str(a["holder_name"])
                    if a.get("opening_balance") is not None:
                        acc.opening_balance = int(float(a["opening_balance"]))
        if isinstance(payload.get("complaints"), list):
            from app.database.models import Complaint
            for c in payload["complaints"]:
                cid = str(c.get("complaint_id", "")).strip()
                if cid and db.get(Complaint, cid) is None:
                    ts = pd.to_datetime(c.get("reported_at"), utc=True).to_pydatetime()
                    db.add(
                        Complaint(
                            complaint_id=cid,
                            victim_account=str(c["victim_account"]).strip(),
                            txn_id=str(c["txn_id"]).strip(),
                            reported_at=ts,
                        )
                    )
        db.commit()
        return summary
    if not isinstance(payload, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="JSON file must contain an array of transaction objects.",
        )
    df = pd.DataFrame(payload)
    return _ingest_dataframe(db=db, df=df, replace=replace)


def ingest_transactions_csv(
    db: Session, file_bytes: bytes, replace: bool = False
) -> IngestionSummary:
    """Parse, validate, deduplicate, and store transactions from a CSV file."""
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded CSV file is empty.",
        )

    try:
        df = pd.read_csv(io.BytesIO(file_bytes))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to parse CSV file: {exc}",
        ) from exc

    return _ingest_dataframe(db=db, df=df, replace=replace)


def _ingest_dataframe(
    db: Session, df: pd.DataFrame, replace: bool = False
) -> IngestionSummary:
    if replace:
        _clear_existing_data(db)

    df = _normalize_columns(df)
    missing_cols = sorted(REQUIRED_COLUMNS - set(df.columns))
    if missing_cols:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required CSV columns: {', '.join(missing_cols)}",
        )

    total_records = len(df)
    if total_records == 0:
        return IngestionSummary(
            status="success",
            total_records=0,
            valid_records=0,
            invalid_records=0,
            duplicate_records=0,
            accounts_created=0,
            errors=[],
        )

    existing_tx_ids = {row[0] for row in db.query(Transaction.transaction_id).all()}
    existing_account_ids = {row[0] for row in db.query(Account.account_id).all()}

    seen_in_batch: set[str] = set()
    new_accounts: list[Account] = []
    new_transactions: list[Transaction] = []
    errors: list[RowValidationError] = []
    duplicate_records = 0

    for idx, row in df.iterrows():
        row_number = int(idx) + 2  # Account for 1-indexed header row
        tx_id = _clean_str(row.get("transaction_id"))
        sender = _clean_str(row.get("sender_account"))
        receiver = _clean_str(row.get("receiver_account"))

        if not tx_id or not sender or not receiver:
            errors.append(
                RowValidationError(
                    row_number=row_number,
                    transaction_id=tx_id,
                    reason="Missing required identifier (transaction_id, sender_account, or receiver_account).",
                )
            )
            continue

        if sender == receiver:
            errors.append(
                RowValidationError(
                    row_number=row_number,
                    transaction_id=tx_id,
                    reason="sender_account and receiver_account cannot be identical.",
                )
            )
            continue

        if tx_id in existing_tx_ids or tx_id in seen_in_batch:
            duplicate_records += 1
            errors.append(
                RowValidationError(
                    row_number=row_number,
                    transaction_id=tx_id,
                    reason="Duplicate transaction_id; record skipped.",
                )
            )
            continue

        try:
            raw_amount = row.get("amount")
            if raw_amount is None or pd.isna(raw_amount):
                raise ValueError("missing amount")
            amount = float(raw_amount)
            if amount <= 0:
                raise ValueError("amount must be greater than 0")
        except (ValueError, TypeError) as exc:
            errors.append(
                RowValidationError(
                    row_number=row_number,
                    transaction_id=tx_id,
                    reason=f"Invalid amount: {exc}.",
                )
            )
            continue

        timestamp = _parse_timestamp(row.get("timestamp"))
        if timestamp is None:
            errors.append(
                RowValidationError(
                    row_number=row_number,
                    transaction_id=tx_id,
                    reason="Invalid or missing timestamp.",
                )
            )
            continue

        seen_in_batch.add(tx_id)
        for acc_id in (sender, receiver):
            if acc_id not in existing_account_ids:
                existing_account_ids.add(acc_id)
                new_accounts.append(Account(account_id=acc_id))

        new_transactions.append(
            Transaction(
                transaction_id=tx_id,
                sender_account=sender,
                receiver_account=receiver,
                amount=amount,
                timestamp=timestamp,
                channel=_clean_str(row.get("channel")),
                device_id=_clean_str(row.get("device_id")),
                remarks=_clean_str(row.get("remarks")),
            )
        )

    if new_accounts:
        db.add_all(new_accounts)
    if new_transactions:
        db.add_all(new_transactions)
    if new_accounts or new_transactions:
        db.commit()

    valid_records = len(new_transactions)
    invalid_records = total_records - valid_records

    return IngestionSummary(
        status="success" if valid_records > 0 or total_records == 0 else "partial_failure",
        total_records=total_records,
        valid_records=valid_records,
        invalid_records=invalid_records,
        duplicate_records=duplicate_records,
        accounts_created=len(new_accounts),
        errors=errors,
    )

