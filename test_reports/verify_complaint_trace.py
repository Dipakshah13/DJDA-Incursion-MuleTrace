"""Test complaint-linked FIFO trace on slow mules and 7-hop chains with complaints."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.database.connection import Base  # noqa: E402
from app.database.models import Account, Alert, Complaint, Hold, Transaction  # noqa: E402
from app.services.holds import get_rescue_plan  # noqa: E402


def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env(ROOT / "backend" / ".env")
BASE_TS = datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)


def _reset_tables(db) -> None:
    db.query(Hold).delete()
    db.query(Complaint).delete()
    db.query(Alert).delete()
    db.query(Transaction).delete()
    db.query(Account).delete()
    db.commit()


def run_scenario(db, name: str, seed: int, is_chain: bool) -> dict[str, int]:
    _reset_tables(db)
    rng = np.random.default_rng(seed)

    # 80 internal accounts
    for i in range(1, 81):
        db.add(
            Account(
                account_id=f"TACC{i:04d}",
                account_type="individual",
                opening_balance=0,
                risk_score=10.0,
                is_flagged=False,
            )
        )
    db.commit()

    txn_idx = 1

    def add_tx(s: str, r: str, amt: float, ts: datetime) -> str:
        nonlocal txn_idx
        tid = f"TTXN{txn_idx:06d}"
        txn_idx += 1
        db.add(
            Transaction(
                transaction_id=tid,
                sender_account=s,
                receiver_account=r,
                amount=amt,
                timestamp=ts,
                channel="IMPS",
            )
        )
        return tid

    # Honest background traffic
    for _ in range(120):
        s, r = rng.choice([f"TACC{i:04d}" for i in range(41, 81)], size=2, replace=False)
        add_tx(str(s), str(r), float(rng.integers(300, 3000)), BASE_TS + timedelta(hours=int(rng.integers(1, 200))))

    true_mules: set[str] = set()
    complaint_ids: list[str] = []

    if not is_chain:
        # 10 slow mule pairs (6h - 48h delays)
        for k in range(10):
            m1 = f"TACC{k*2+1:04d}"
            m2 = f"TACC{k*2+2:04d}"
            victim = f"TACC{60+k:04d}"
            true_mules.update({m1, m2})
            t0 = BASE_TS + timedelta(days=k, hours=10)
            scam_tid = add_tx(victim, m1, 50000.0, t0)
            t1 = t0 + timedelta(hours=int(rng.integers(6, 48)))
            add_tx(m1, m2, 45000.0, t1)
            db.flush()
            cid = f"TCMP_SLOW_{k+1:02d}"
            db.add(Complaint(complaint_id=cid, victim_account=victim, txn_id=scam_tid, reported_at=t1 + timedelta(hours=2)))
            complaint_ids.append(cid)
    else:
        # 5 x 7-hop chains
        for r in range(5):
            chain = [f"TACC{r*7+1+i:04d}" for i in range(7)]
            true_mules.update(chain)
            victim = f"TACC{65+r:04d}"
            t_cur = BASE_TS + timedelta(days=r * 2, hours=9)
            amt = 80000.0
            scam_tid = add_tx(victim, chain[0], amt, t_cur)
            for i in range(6):
                t_cur = t_cur + timedelta(minutes=int(rng.integers(20, 90)))
                amt = round(amt * 0.90)
                add_tx(chain[i], chain[i + 1], amt, t_cur)
            db.flush()
            cid = f"TCMP_CHAIN_{r+1:02d}"
            db.add(Complaint(complaint_id=cid, victim_account=victim, txn_id=scam_tid, reported_at=t_cur + timedelta(hours=1)))
            complaint_ids.append(cid)

    db.commit()

    reached_all: set[str] = set()
    for cid in complaint_ids:
        plan = get_rescue_plan(db, cid)
        for item in plan["complaint_linked_accounts"]:
            assert item["label"] == "Linked to complaint"
            assert item["max_hold_amount"] <= item["disputed_balance"]
            reached_all.add(item["account_id"])

    mules_reached = len(reached_all & true_mules)
    honest_listed = len(reached_all - true_mules)
    print(f"{name}: mules_reached={mules_reached}/{len(true_mules)}, honest_listed={honest_listed}")
    return {"total_mules": len(true_mules), "mules_reached": mules_reached, "honest_listed": honest_listed}


def main() -> None:
    test_url = os.getenv("TEST_DATABASE_URL")
    assert test_url, "TEST_DATABASE_URL must be set"
    engine = create_engine(test_url)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        run_scenario(db, "Slow mules (6h-48h)", 301, is_chain=False)
        run_scenario(db, "7-hop chains", 302, is_chain=True)
        _reset_tables(db)
    engine.dispose()


if __name__ == "__main__":
    main()
