"""In-memory 'Beat the System' simulator (sandbox.py) — never modifies the database."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import HTTPException, status
from pydantic import BaseModel, Field


class SandboxRequest(BaseModel):
    amount: int = Field(default=100000, ge=1000, le=10_000_000)
    splits: int = Field(default=3, ge=1, le=6)
    hops: int = Field(default=2, ge=1, le=4)
    delay_minutes: int = Field(default=5, ge=1, le=120)
    shared_device: bool = Field(default=True)
    cashout_percent: int = Field(default=20, ge=0, le=100)


def simulate_sandbox(req: SandboxRequest) -> dict[str, Any]:
    """Build synthetic ring in memory, run detection, and trace recoverable funds."""
    repo_root = Path(__file__).resolve().parents[3]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    from detection.load import validate_frames
    from detection.pipeline import run_detection

    base_ts = pd.Timestamp("2026-12-30T10:00:00+05:30")
    victim = "SBX_VICTIM"
    entry = "SBX_MULE_0"
    ext = "SBX_EXT"

    accounts = [
        {"account_id": victim, "holder_type": "individual", "opened_at": "2024-01-01T00:00:00+05:30", "opening_balance": req.amount},
        {"account_id": entry, "holder_type": "individual", "opened_at": "2026-11-01T00:00:00+05:30", "opening_balance": 0},
        {"account_id": ext, "holder_type": "external", "opened_at": "2022-01-01T00:00:00+05:30", "opening_balance": 0},
    ]
    txns = [
        {
            "txn_id": "SBX_TXN_000",
            "sender_id": victim,
            "receiver_id": entry,
            "amount": req.amount,
            "timestamp": base_ts.isoformat(),
            "channel": "UPI",
            "device_id": "SBX_DEV_V",
            "beneficiary_id": "SBX_BEN_0",
        }
    ]
    devices = [{"device_id": "SBX_DEV_V", "device_type": "android"}]
    acc_devs = [{"account_id": victim, "device_id": "SBX_DEV_V", "first_seen": "2024-01-01T00:00:00+05:30"}]
    bens = [{"beneficiary_id": "SBX_BEN_0", "account_id": entry}]

    mule_ids = [entry]
    txn_counter = 1
    per_branch = max(1, req.amount // req.splits)
    shared_dev_id = "SBX_DEV_RING"
    if req.shared_device:
        devices.append({"device_id": shared_dev_id, "device_type": "android"})
        acc_devs.append({"account_id": entry, "device_id": shared_dev_id, "first_seen": base_ts.isoformat()})

    for b in range(req.splits):
        prev = entry
        branch_amt = per_branch if b < req.splits - 1 else max(1, req.amount - per_branch * (req.splits - 1))
        for h in range(1, req.hops + 1):
            node = f"SBX_MULE_{b+1}_{h}"
            mule_ids.append(node)
            accounts.append({"account_id": node, "holder_type": "individual", "opened_at": "2026-11-15T00:00:00+05:30", "opening_balance": 0})
            bens.append({"beneficiary_id": f"SBX_BEN_{node}", "account_id": node})
            dev_id = shared_dev_id if req.shared_device else f"SBX_DEV_{node}"
            if not req.shared_device:
                devices.append({"device_id": dev_id, "device_type": "android"})
            acc_devs.append({"account_id": node, "device_id": dev_id, "first_seen": base_ts.isoformat()})

            ts = base_ts + pd.Timedelta(minutes=req.delay_minutes * h + b)
            txns.append(
                {
                    "txn_id": f"SBX_TXN_{txn_counter:03d}",
                    "sender_id": prev,
                    "receiver_id": node,
                    "amount": branch_amt,
                    "timestamp": ts.isoformat(),
                    "channel": "IMPS",
                    "device_id": dev_id,
                    "beneficiary_id": f"SBX_BEN_{node}",
                }
            )
            txn_counter += 1
            prev = node

        if req.cashout_percent > 0:
            cash_amt = max(1, int(round(branch_amt * (req.cashout_percent / 100.0))))
            ts_cash = base_ts + pd.Timedelta(minutes=req.delay_minutes * (req.hops + 1) + b)
            txns.append(
                {
                    "txn_id": f"SBX_TXN_{txn_counter:03d}",
                    "sender_id": prev,
                    "receiver_id": ext,
                    "amount": cash_amt,
                    "timestamp": ts_cash.isoformat(),
                    "channel": "ATM",
                    "device_id": None,
                    "beneficiary_id": "SBX_BEN_EXT",
                }
            )
            txn_counter += 1

    bens.append({"beneficiary_id": "SBX_BEN_EXT", "account_id": ext})
    frames = validate_frames(
        {
            "accounts": pd.DataFrame(accounts),
            "devices": pd.DataFrame(devices),
            "account_devices": pd.DataFrame(acc_devs),
            "beneficiaries": pd.DataFrame(bens),
            "transactions": pd.DataFrame(txns),
            "complaints": pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"]),
        }
    )

    out = run_detection(frames)
    alerted = {a["account_id"] for a in out["alerts"]}
    caught = [m for m in mule_ids if m in alerted]
    missed = [m for m in mule_ids if m not in alerted]

    cashed_out = sum(t["amount"] for t in txns if t["receiver_id"] == ext)
    recoverable = max(0, req.amount - cashed_out)

    nodes = [
        {"id": a["account_id"], "type": a["holder_type"], "risk": out["scores"].get(a["account_id"], 0)}
        for a in accounts
    ]
    edges = [
        {
            "id": t["txn_id"],
            "source": t["sender_id"],
            "target": t["receiver_id"],
            "amount": t["amount"],
            "timestamp": t["timestamp"],
        }
        for t in txns
    ]
    return {
        "caught": caught,
        "missed": missed,
        "recoverable": recoverable,
        "nodes": nodes,
        "edges": edges,
    }
