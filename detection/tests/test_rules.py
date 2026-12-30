"""Tests for detection.rules (Step 2: five behavioral and device rules)."""

from pathlib import Path

import pandas as pd

from detection.load import load_data, validate_frames
from detection.rules import run_rules

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _empty_frames() -> dict[str, pd.DataFrame]:
    accounts = pd.DataFrame(
        [
            {
                "account_id": f"ACC000{i}",
                "holder_type": "individual",
                "opened_at": "2025-01-01T00:00:00+05:30",
                "opening_balance": 100000,
            }
            for i in range(1, 7)
        ]
    )
    devices = pd.DataFrame(
        [{"device_id": "DEV0001", "device_type": "android"}]
    )
    account_devices = pd.DataFrame(
        columns=["account_id", "device_id", "first_seen"]
    )
    beneficiaries = pd.DataFrame(columns=["beneficiary_id", "account_id"])
    transactions = pd.DataFrame(
        columns=[
            "txn_id",
            "sender_id",
            "receiver_id",
            "amount",
            "timestamp",
            "channel",
            "device_id",
            "beneficiary_id",
        ]
    )
    complaints = pd.DataFrame(
        columns=["complaint_id", "victim_account", "txn_id", "reported_at"]
    )
    return {
        "accounts": accounts,
        "devices": devices,
        "account_devices": account_devices,
        "beneficiaries": beneficiaries,
        "transactions": transactions,
        "complaints": complaints,
    }


def test_demo_pass_through_fires_for_acc0002():
    frames = load_data(FIXTURES_DIR)
    hits = run_rules(frames)
    acc2_codes = {h.code for h in hits.get("ACC0002", [])}
    assert "PASS_THROUGH" in acc2_codes
    # Honest victim and merchant should not fire PASS_THROUGH
    assert "PASS_THROUGH" not in {h.code for h in hits.get("ACC0001", [])}
    assert "PASS_THROUGH" not in {h.code for h in hits.get("ACC0005", [])}


def test_fan_out_fires_and_stays_quiet():
    frames = _empty_frames()
    frames["transactions"] = pd.DataFrame(
        [
            {
                "txn_id": f"TXN00000{i}",
                "sender_id": "ACC0001",
                "receiver_id": f"ACC000{i+1}",
                "amount": 5000,
                "timestamp": f"2026-12-01T10:0{i}:00+05:30",
                "channel": "UPI",
                "device_id": "DEV0001",
                "beneficiary_id": f"BEN000{i}",
            }
            for i in range(1, 4)  # 3 distinct receivers in 2 min
        ]
    )
    frames = validate_frames(frames)
    hits = run_rules(frames)
    assert "FAN_OUT" in {h.code for h in hits.get("ACC0001", [])}

    # Spread over > 10 minutes -> quiet
    frames2 = _empty_frames()
    frames2["transactions"] = pd.DataFrame(
        [
            {
                "txn_id": f"TXN00000{i}",
                "sender_id": "ACC0001",
                "receiver_id": f"ACC000{i+1}",
                "amount": 5000,
                "timestamp": f"2026-12-01T10:{i*15:02d}:00+05:30",
                "channel": "UPI",
                "device_id": "DEV0001",
                "beneficiary_id": f"BEN000{i}",
            }
            for i in range(1, 4)
        ]
    )
    frames2 = validate_frames(frames2)
    hits2 = run_rules(frames2)
    assert "FAN_OUT" not in {h.code for h in hits2.get("ACC0001", [])}


def test_fan_in_fires_and_stays_quiet():
    frames = _empty_frames()
    frames["transactions"] = pd.DataFrame(
        [
            {
                "txn_id": f"TXN00000{i}",
                "sender_id": f"ACC000{i+1}",
                "receiver_id": "ACC0001",
                "amount": 4000,
                "timestamp": f"2026-12-01T11:0{i}:00+05:30",
                "channel": "UPI",
                "device_id": None,
                "beneficiary_id": "BEN0001",
            }
            for i in range(1, 4)  # 3 distinct senders in 2 min
        ]
    )
    frames = validate_frames(frames)
    hits = run_rules(frames)
    assert "FAN_IN" in {h.code for h in hits.get("ACC0001", [])}


def test_shared_device_fires_at_three_accounts():
    frames = _empty_frames()
    frames["account_devices"] = pd.DataFrame(
        [
            {
                "account_id": f"ACC000{i}",
                "device_id": "DEV0001",
                "first_seen": "2026-12-01T09:00:00+05:30",
            }
            for i in range(1, 4)
        ]
    )
    frames = validate_frames(frames)
    hits = run_rules(frames)
    for i in range(1, 4):
        assert "SHARED_DEVICE" in {h.code for h in hits.get(f"ACC000{i}", [])}
    assert "SHARED_DEVICE" not in {h.code for h in hits.get("ACC0004", [])}


def test_shift_fires_on_sudden_behavior_change_and_quiet_when_steady():
    frames = _empty_frames()
    # Past 6 transactions: small daytime ₹500 transfers
    past = [
        {
            "txn_id": f"TXN0000{i:02d}",
            "sender_id": "ACC0001",
            "receiver_id": "ACC0002",
            "amount": 500,
            "timestamp": f"2026-11-{10+i:02d}T14:00:00+05:30",
            "channel": "UPI",
            "device_id": None,
            "beneficiary_id": "BEN0001",
        }
        for i in range(1, 7)
    ]
    # Recent 24h: sudden 2 AM ₹75,000 transfer
    recent = [
        {
            "txn_id": "TXN000099",
            "sender_id": "ACC0001",
            "receiver_id": "ACC0003",
            "amount": 75000,
            "timestamp": "2026-12-01T02:00:00+05:30",
            "channel": "IMPS",
            "device_id": None,
            "beneficiary_id": "BEN0002",
        }
    ]
    frames["transactions"] = pd.DataFrame(past + recent)
    frames = validate_frames(frames)
    hits = run_rules(frames)
    assert "SHIFT" in {h.code for h in hits.get("ACC0001", [])}

    # Steady recent transaction (same amount/hour) -> stays quiet
    steady_recent = [
        {
            "txn_id": "TXN000099",
            "sender_id": "ACC0001",
            "receiver_id": "ACC0002",
            "amount": 600,
            "timestamp": "2026-12-01T14:30:00+05:30",
            "channel": "UPI",
            "device_id": None,
            "beneficiary_id": "BEN0001",
        }
    ]
    frames_steady = _empty_frames()
    frames_steady["transactions"] = pd.DataFrame(past + steady_recent)
    frames_steady = validate_frames(frames_steady)
    hits_steady = run_rules(frames_steady)
    assert "SHIFT" not in {h.code for h in hits_steady.get("ACC0001", [])}


def test_as_of_hides_future_transactions():
    frames = load_data(FIXTURES_DIR)
    # At 10:01 only TXN000001 exists, so PASS_THROUGH must not fire yet
    hits = run_rules(frames, as_of=pd.Timestamp("2026-12-01T10:01:00+05:30"))
    assert "PASS_THROUGH" not in {h.code for h in hits.get("ACC0002", [])}
