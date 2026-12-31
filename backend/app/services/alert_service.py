"""Service functions for querying accounts, transactions, alerts, and dashboard metrics."""

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database.models import Account, Alert, Transaction
from app.schemas.account import AccountListResponse, AccountResponse
from app.schemas.alert import (
    AlertEvidenceDetailResponse,
    AlertListResponse,
    AlertResponse,
    EvidenceResponse,
)
from app.schemas.metrics import MetricsResponse
from app.schemas.transaction import TransactionListResponse, TransactionResponse
from app.services.security import mask_name


def list_accounts(
    db: Session,
    search: str | None = None,
    flagged_only: bool = False,
    risk_level: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> AccountListResponse:
    """Return paginated accounts with optional search and risk filters."""
    query = db.query(Account)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(Account.account_id.ilike(pattern), Account.account_holder.ilike(pattern))
        )
    if flagged_only:
        query = query.filter(Account.is_flagged.is_(True))
    if risk_level:
        query = query.filter(Account.risk_level == risk_level.strip().upper())

    total = query.count()
    rows = (
        query.order_by(Account.risk_score.desc(), Account.account_id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = []
    for row in rows:
        item = AccountResponse.model_validate(row)
        item.account_holder = mask_name(item.account_holder)
        items.append(item)
    return AccountListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


def get_account_by_id(db: Session, account_id: str) -> AccountResponse:
    """Return a single account or raise HTTP 404."""
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Account '{account_id}' not found.",
        )
    return AccountResponse.model_validate(account)


def list_transactions(
    db: Session,
    account_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> TransactionListResponse:
    """Return paginated transactions, optionally filtered by sender or receiver account."""
    query = db.query(Transaction)
    if account_id:
        query = query.filter(
            or_(
                Transaction.sender_account == account_id,
                Transaction.receiver_account == account_id,
            )
        )

    total = query.count()
    rows = (
        query.order_by(Transaction.timestamp.desc(), Transaction.transaction_id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return TransactionListResponse(
        items=[TransactionResponse.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_transaction_by_id(db: Session, transaction_id: str) -> TransactionResponse:
    """Return a single transaction or raise HTTP 404."""
    tx = db.get(Transaction, transaction_id)
    if tx is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction '{transaction_id}' not found.",
        )
    return TransactionResponse.model_validate(tx)


def _serialize_alert(alert: Alert) -> AlertResponse:
    """Convert an Alert ORM object into an AlertResponse with evidence IDs."""
    return AlertResponse(
        alert_id=alert.alert_id,
        account_id=alert.account_id,
        network_id=alert.network_id,
        risk_score=alert.risk_score,
        confidence=round(float(alert.account.confidence or 0.0), 1) if alert.account else 0.0,
        risk_level=alert.risk_level,
        signals=alert.signals or [],
        model_version=alert.model_version,
        status=alert.status,
        created_at=alert.created_at,
        evidence_ids=[ev.evidence_id for ev in alert.evidence_items],
    )


def list_alerts(
    db: Session,
    risk_level: str | None = None,
    alert_status: str | None = None,
    account_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> AlertListResponse:
    """Return paginated alerts with optional filters."""
    query = db.query(Alert)
    if risk_level:
        query = query.filter(Alert.risk_level == risk_level.strip().upper())
    if alert_status:
        query = query.filter(Alert.status == alert_status.strip().upper())
    if account_id:
        query = query.filter(Alert.account_id == account_id)

    total = query.count()
    rows = (
        query.order_by(Alert.risk_score.desc(), Alert.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return AlertListResponse(
        items=[_serialize_alert(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_alert_by_id(db: Session, alert_id: str) -> AlertResponse:
    """Return a single alert or raise HTTP 404."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert '{alert_id}' not found.",
        )
    return _serialize_alert(alert)


def get_evidence_for_alert(db: Session, alert_id: str) -> AlertEvidenceDetailResponse:
    """Return structured evidence, related transactions, and connected accounts for an alert."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert '{alert_id}' not found.",
        )

    evidence_items = [EvidenceResponse.model_validate(ev) for ev in alert.evidence_items]
    tx_ids: list[str] = []
    seen_tx_ids: set[str] = set()
    for ev in alert.evidence_items:
        for tx_id in ev.related_transaction_ids or []:
            if tx_id not in seen_tx_ids:
                seen_tx_ids.add(tx_id)
                tx_ids.append(tx_id)

    related_txs: list[Transaction] = []
    if tx_ids:
        related_txs = (
            db.query(Transaction)
            .filter(Transaction.transaction_id.in_(tx_ids))
            .order_by(Transaction.timestamp.asc())
            .all()
        )

    connected_set: set[str] = set()
    for tx in related_txs:
        if tx.sender_account != alert.account_id:
            connected_set.add(tx.sender_account)
        if tx.receiver_account != alert.account_id:
            connected_set.add(tx.receiver_account)

    return AlertEvidenceDetailResponse(
        alert_id=alert.alert_id,
        account_id=alert.account_id,
        risk_score=alert.risk_score,
        risk_level=alert.risk_level,
        model_version=alert.model_version,
        signals=alert.signals or [],
        evidence_items=evidence_items,
        related_transactions=[TransactionResponse.model_validate(tx) for tx in related_txs],
        connected_accounts=sorted(connected_set),
    )


def get_dashboard_metrics(db: Session) -> MetricsResponse:
    """Compute live prototype metrics from stored SQLite records."""
    total_accounts = db.query(func.count(Account.account_id)).scalar() or 0
    total_transactions = db.query(func.count(Transaction.transaction_id)).scalar() or 0
    flagged_accounts = (
        db.query(func.count(Account.account_id)).filter(Account.is_flagged.is_(True)).scalar() or 0
    )
    total_alerts = db.query(func.count(Alert.alert_id)).scalar() or 0
    high_risk_alerts = (
        db.query(func.count(Alert.alert_id))
        .filter(Alert.risk_level.in_(["HIGH", "CRITICAL"]))
        .scalar()
        or 0
    )
    total_volume = db.query(func.coalesce(func.sum(Transaction.amount), 0.0)).scalar() or 0.0

    return MetricsResponse(
        total_accounts=int(total_accounts),
        total_transactions=int(total_transactions),
        flagged_accounts=int(flagged_accounts),
        total_alerts=int(total_alerts),
        high_risk_alerts=int(high_risk_alerts),
        total_transaction_volume=float(total_volume),
    )

