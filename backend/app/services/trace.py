"""FIFO lot-based money tracing for Golden Hour rescue."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import Account, Complaint, Transaction


@dataclass
class Lot:
    """A single FIFO balance lot marked as clean or disputed."""

    amount: int
    disputed: bool


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def trace_complaint(
    db: Session,
    complaint: Complaint,
    at: datetime | None = None,
) -> dict[str, Any]:
    """Trace disputed money using FIFO lots up to ``at`` (default: reported_at).

    Invariant: ``recoverable + cashed_out == disputed``.
    """
    cutoff = _as_utc(at) if at is not None else _as_utc(complaint.reported_at)

    accounts = {a.account_id: a for a in db.query(Account).all()}
    complained_txn = db.get(Transaction, complaint.txn_id)
    if complained_txn is None:
        raise ValueError(f"Complained transaction '{complaint.txn_id}' not found.")

    disputed_total = int(round(complained_txn.amount))
    txns = (
        db.query(Transaction)
        .order_by(Transaction.timestamp.asc(), Transaction.transaction_id.asc())
        .all()
    )

    # Initialize each account with one clean opening-balance lot
    queues: dict[str, deque[Lot]] = {}
    for aid, acc in accounts.items():
        q: deque[Lot] = deque()
        if (acc.opening_balance or 0) > 0:
            q.append(Lot(amount=int(acc.opening_balance), disputed=False))
        queues[aid] = q

    disputed_txns_by_account: dict[str, list[str]] = {}
    disputed_inflow_by_account: dict[str, int] = {}
    disputed_order: list[str] = []
    timeline: list[dict[str, Any]] = []
    cashed_out = 0
    complained_ts = _as_utc(complained_txn.timestamp)
    complained_seen = False

    def _current_recoverable() -> int:
        total = 0
        for aid, q in queues.items():
            acc = accounts.get(aid)
            if acc is not None and (acc.account_type or "").lower() == "external":
                continue
            total += sum(lot.amount for lot in q if lot.disputed)
        return total

    for tx in txns:
        tx_ts = _as_utc(tx.timestamp)
        if tx_ts > cutoff:
            break

        amt = int(round(tx.amount))
        sender = tx.sender_account
        receiver = tx.receiver_account
        q_send = queues.setdefault(sender, deque())
        q_recv = queues.setdefault(receiver, deque())

        if tx.transaction_id == complaint.txn_id:
            # Complained payment arrives as a disputed lot at receiver
            # Consume clean/existing lots from sender if available
            rem = amt
            while rem > 0 and q_send:
                head = q_send[0]
                take = min(head.amount, rem)
                head.amount -= take
                rem -= take
                if head.amount == 0:
                    q_send.popleft()

            q_recv.append(Lot(amount=disputed_total, disputed=True))
            disputed_txns_by_account.setdefault(receiver, []).append(tx.transaction_id)
            disputed_inflow_by_account[receiver] = disputed_inflow_by_account.get(receiver, 0) + disputed_total
            if receiver not in disputed_order:
                disputed_order.append(receiver)
            complained_seen = True
            recv_acc = accounts.get(receiver)
            if recv_acc is not None and (recv_acc.account_type or "").lower() == "external":
                cashed_out += disputed_total
            timeline.append(
                {
                    "time": tx.timestamp.isoformat(),
                    "recoverable": _current_recoverable(),
                }
            )
            continue

        # Normal transaction: consume oldest lots first, preserving disputed marks
        rem = amt
        moved_disputed = 0
        while rem > 0 and q_send:
            head = q_send[0]
            take = min(head.amount, rem)
            head.amount -= take
            rem -= take
            q_recv.append(Lot(amount=take, disputed=head.disputed))
            if head.disputed:
                moved_disputed += take
            if head.amount == 0:
                q_send.popleft()

        # If sender had no/insufficient pre-funded lots (e.g. opening_balance=0), move clean remainder
        if rem > 0:
            q_recv.append(Lot(amount=rem, disputed=False))

        if moved_disputed > 0:
            disputed_txns_by_account.setdefault(receiver, []).append(tx.transaction_id)
            disputed_inflow_by_account[receiver] = disputed_inflow_by_account.get(receiver, 0) + moved_disputed
            if receiver not in disputed_order:
                disputed_order.append(receiver)
            recv_acc = accounts.get(receiver)
            if recv_acc is not None and (recv_acc.account_type or "").lower() == "external":
                cashed_out += moved_disputed

        if complained_seen and tx_ts >= complained_ts:
            timeline.append(
                {
                    "time": tx.timestamp.isoformat(),
                    "recoverable": _current_recoverable(),
                }
            )

    if not complained_seen:
        disputed_total = 0

    per_account_disputed: dict[str, int] = {}
    for aid, q in queues.items():
        acc = accounts.get(aid)
        if acc is not None and (acc.account_type or "").lower() == "external":
            continue
        disp = sum(lot.amount for lot in q if lot.disputed)
        if disp > 0:
            per_account_disputed[aid] = disp

    recoverable = sum(per_account_disputed.values())
    return {
        "complaint_id": complaint.complaint_id,
        "at": cutoff.isoformat(),
        "disputed": disputed_total,
        "recoverable": recoverable,
        "cashed_out": cashed_out,
        "per_account_disputed": per_account_disputed,
        "disputed_txns_by_account": disputed_txns_by_account,
        "disputed_inflow_by_account": disputed_inflow_by_account,
        "disputed_order": disputed_order,
        "timeline": timeline,
    }
