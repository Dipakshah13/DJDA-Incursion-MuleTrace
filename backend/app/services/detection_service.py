"""Detection service orchestrating ML inference, validation, and alert/evidence storage."""

from uuid import uuid4
from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.models import Account, Alert, Evidence, Transaction
from app.schemas.detection import (
    DetectionRunResponse,
    MLDetectionInput,
    MLDetectionOutput,
    MLTransactionInput,
)
from app.services.ml_adapter import MLAdapter, MLIntegrationError, get_ml_adapter


def _build_ml_input(db: Session, account_id: str) -> MLDetectionInput:
    """Fetch stored transactions for an account and format them for the ML module."""
    txs = (
        db.query(Transaction)
        .filter(
            or_(
                Transaction.sender_account == account_id,
                Transaction.receiver_account == account_id,
            )
        )
        .order_by(Transaction.timestamp.asc())
        .all()
    )
    return MLDetectionInput(
        account_id=account_id,
        transactions=[
            MLTransactionInput(
                transaction_id=tx.transaction_id,
                sender_account=tx.sender_account,
                receiver_account=tx.receiver_account,
                amount=tx.amount,
                timestamp=tx.timestamp.isoformat(),
                channel=tx.channel,
                device_id=tx.device_id,
            )
            for tx in txs
        ],
    )


def run_detection(
    db: Session,
    account_id: str | None = None,
    adapter: MLAdapter | None = None,
) -> DetectionRunResponse:
    """Run ML detection for one account or all stored accounts and persist alerts."""
    active_adapter = adapter or get_ml_adapter()

    if account_id is not None:
        account = db.get(Account, account_id)
        if account is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Account '{account_id}' not found.",
            )
        target_accounts = [account]
    else:
        target_accounts = db.query(Account).order_by(Account.account_id.asc()).all()

    if not target_accounts:
        return DetectionRunResponse(
            status="success",
            accounts_evaluated=0,
            alerts_created=0,
            results=[],
        )

    results: list[MLDetectionOutput] = []
    alerts_created = 0

    for account in target_accounts:
        ml_input = _build_ml_input(db, account.account_id)

        try:
            raw_prediction = active_adapter.predict(ml_input)
        except MLIntegrationError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Unexpected ML adapter error: {exc}",
            ) from exc

        try:
            prediction = MLDetectionOutput.model_validate(raw_prediction)
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Invalid ML response format: {exc.errors()}",
            ) from exc

        is_flagged = prediction.risk_level in {"MEDIUM", "HIGH", "CRITICAL"}
        account.risk_score = prediction.risk_score
        account.confidence = prediction.confidence
        account.risk_level = prediction.risk_level
        account.is_flagged = is_flagged

        if is_flagged:
            alert_id = f"ALT_{uuid4().hex[:10].upper()}"
            alert = Alert(
                alert_id=alert_id,
                account_id=account.account_id,
                risk_score=prediction.risk_score,
                risk_level=prediction.risk_level,
                signals=prediction.signals,
                model_version=prediction.model_version,
                status="OPEN",
            )
            related_tx_ids = [t.transaction_id for t in ml_input.transactions]
            evidence = Evidence(
                evidence_id=f"EV_{uuid4().hex[:10].upper()}",
                alert_id=alert_id,
                evidence_type="ML_SIGNAL",
                related_transaction_ids=related_tx_ids,
                description=(
                    f"Risk score {prediction.risk_score}/100 ({prediction.risk_level}) "
                    f"via model '{prediction.model_version}'. Risk score indicates review priority, "
                    f"not proof of fraud. Signals: {'; '.join(prediction.signals)}"
                ),
            )
            db.add(alert)
            db.add(evidence)
            alerts_created += 1

        results.append(prediction)

    db.commit()

    return DetectionRunResponse(
        status="success",
        accounts_evaluated=len(results),
        alerts_created=alerts_created,
        results=results,
    )

