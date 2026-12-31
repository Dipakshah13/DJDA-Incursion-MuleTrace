"""Graph service building Cytoscape.js networks from stored transactions."""

from collections import deque
from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.models import Account, Transaction
from app.schemas.graph import (
    CytoscapeEdge,
    CytoscapeEdgeData,
    CytoscapeNode,
    CytoscapeNodeData,
    GraphResponse,
)


def build_account_graph(
    db: Session,
    account_id: str,
    depth: int = 2,
    max_edges: int = 100,
    max_nodes: int = 60,
) -> GraphResponse:
    """Build a bounded (<= 60 nodes, 2 hops) Cytoscape.js graph around an account."""
    center = db.get(Account, account_id)
    if center is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Account '{account_id}' not found.",
        )

    visited_accounts: set[str] = {account_id}
    collected_txs: dict[str, Transaction] = {}
    queue: deque[tuple[str, int]] = deque([(account_id, 0)])

    while queue and len(collected_txs) < max_edges:
        current_acc, current_depth = queue.popleft()
        if current_depth >= depth:
            continue

        txs = (
            db.query(Transaction)
            .filter(
                or_(
                    Transaction.sender_account == current_acc,
                    Transaction.receiver_account == current_acc,
                )
            )
            .order_by(Transaction.timestamp.asc())
            .all()
        )

        for tx in txs:
            if tx.transaction_id not in collected_txs:
                if len(collected_txs) >= max_edges:
                    break
                collected_txs[tx.transaction_id] = tx

            for neighbor in (tx.sender_account, tx.receiver_account):
                if neighbor not in visited_accounts and len(visited_accounts) < max_nodes:
                    visited_accounts.add(neighbor)
                    queue.append((neighbor, current_depth + 1))

    collected_txs = {
        tid: tx
        for tid, tx in collected_txs.items()
        if tx.sender_account in visited_accounts and tx.receiver_account in visited_accounts
    }

    accounts = db.query(Account).filter(Account.account_id.in_(visited_accounts)).all()
    account_map = {acc.account_id: acc for acc in accounts}

    nodes: list[CytoscapeNode] = []
    for acc_id in sorted(visited_accounts):
        acc = account_map.get(acc_id)
        nodes.append(
            CytoscapeNode(
                data=CytoscapeNodeData(
                    id=acc_id,
                    label=acc_id,
                    type="account",
                    risk_score=acc.risk_score if acc else 0.0,
                    risk_level=acc.risk_level if acc else "LOW",
                    is_flagged=acc.is_flagged if acc else False,
                    is_center=(acc_id == account_id),
                )
            )
        )

    edges = [
        CytoscapeEdge(
            data=CytoscapeEdgeData(
                id=tx.transaction_id,
                source=tx.sender_account,
                target=tx.receiver_account,
                amount=tx.amount,
                timestamp=tx.timestamp.isoformat(),
                channel=tx.channel,
            )
        )
        for tx in collected_txs.values()
    ]

    return GraphResponse(
        center_account_id=account_id,
        nodes=nodes,
        edges=edges,
    )

