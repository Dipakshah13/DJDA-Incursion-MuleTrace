"""Stress test for MuleTrace detection engine across adversarial scenarios & edge cases."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from detection import DataValidationError, load_data, run_detection, validate_frames

BASE_TS = pd.Timestamp("2026-11-01T09:00:00+05:30")


def _base_tables(n_accounts: int = 100, seed: int = 101) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    accounts = []
    devices = []
    acc_dev = []
    bens = []
    for i in range(1, n_accounts + 1):
        aid = f"SACC{i:04d}"
        did = f"SDEV{i:04d}"
        accounts.append(
            {
                "account_id": aid,
                "holder_type": "individual",
                "opened_at": (BASE_TS - pd.Timedelta(days=int(rng.integers(30, 900)))).isoformat(),
                "opening_balance": 50000,
            }
        )
        devices.append({"device_id": did, "device_type": "android"})
        acc_dev.append({"account_id": aid, "device_id": did, "first_seen": BASE_TS.isoformat()})
        bens.append({"beneficiary_id": f"SBEN{i:04d}", "account_id": aid})
    return {
        "accounts": accounts,
        "devices": devices,
        "account_devices": acc_dev,
        "beneficiaries": bens,
        "transactions": [],
        "complaints": [],
    }


def _add_background(tbl: dict[str, Any], rng: np.random.Generator, count: int = 300) -> None:
    accs = [a["account_id"] for a in tbl["accounts"]]
    idx = len(tbl["transactions"]) + 1
    for _ in range(count):
        s, r = rng.choice(accs, size=2, replace=False)
        ts = BASE_TS + pd.Timedelta(days=int(rng.integers(0, 28)), hours=int(rng.integers(8, 21)))
        tbl["transactions"].append(
            {
                "txn_id": f"STXN{idx:06d}",
                "sender_id": str(s),
                "receiver_id": str(r),
                "amount": int(rng.integers(200, 4000)),
                "timestamp": ts.isoformat(),
                "channel": "UPI",
                "device_id": None,
                "beneficiary_id": f"SBEN_{r}",
            }
        )
        idx += 1


def _eval_scenario(tbl: dict[str, Any], target_ids: set[str], expect_mule: bool) -> tuple[float, int, float]:
    dfs = {k: pd.DataFrame(v) for k, v in tbl.items()}
    if dfs["complaints"].empty:
        dfs["complaints"] = pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"])
    frames = validate_frames(dfs)
    t0 = time.perf_counter()
    out = run_detection(frames)
    ms = (time.perf_counter() - t0) * 1000.0
    alerted = {a["account_id"] for a in out["alerts"]}
    hits = len(target_ids & alerted)
    rate = hits / max(len(target_ids), 1)
    return rate, hits, round(ms, 1)


def main() -> None:
    rows: list[str] = [
        "# Stress Test Before Improvements (`stress_before.md`)",
        "",
        "## 1. Adversarial Mule Scenarios & Honest Traps",
        "",
        "| Scenario | Type | Target Count | Alerted | Rate (Recall or FAR) | Latency (ms) |",
        "|---|---|---:|---:|---:|---:|",
    ]

    # 1. Slow mules (hours to days: 4h - 48h)
    rng = np.random.default_rng(101)
    tbl = _base_tables(120, 101)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(30):
        m = f"SACC{k+1:04d}"
        mules.add(m)
        t0 = BASE_TS + pd.Timedelta(days=10 + (k % 15), hours=10)
        delay_h = int(rng.integers(4, 48))
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": "SACC0099", "receiver_id": m, "amount": 45000, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0001"})
        tid += 1
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": m, "receiver_id": "SACC0100", "amount": 42000, "timestamp": (t0 + pd.Timedelta(hours=delay_h)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": "SBEN0100"})
        tid += 1
    rate, hits, ms = _eval_scenario(tbl, mules, True)
    rows.append(f"| Slow mules (4h–48h) | Mule Recall | {len(mules)} | {hits} | {rate:.4f} | {ms} |")

    # 2. Small amount mules (1,500 - 8,500)
    rng = np.random.default_rng(102)
    tbl = _base_tables(120, 102)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(30):
        m = f"SACC{k+1:04d}"
        mules.add(m)
        t0 = BASE_TS + pd.Timedelta(days=12, hours=11)
        amt = int(rng.integers(1500, 8500))
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": "SACC0099", "receiver_id": m, "amount": amt, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0001"})
        tid += 1
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": m, "receiver_id": "SACC0100", "amount": int(amt * 0.9), "timestamp": (t0 + pd.Timedelta(minutes=5)).isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0100"})
        tid += 1
    rate, hits, ms = _eval_scenario(tbl, mules, True)
    rows.append(f"| Small amounts (₹1.5k–₹8.5k) | Mule Recall | {len(mules)} | {hits} | {rate:.4f} | {ms} |")

    # 3. Split transfers (4-6 branches)
    rng = np.random.default_rng(103)
    tbl = _base_tables(120, 103)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(25):
        m = f"SACC{k+1:04d}"
        mules.add(m)
        t0 = BASE_TS + pd.Timedelta(days=14, hours=12)
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": "SACC0099", "receiver_id": m, "amount": 60000, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0001"})
        tid += 1
        for b in range(5):
            tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": m, "receiver_id": f"SACC{50+b:04d}", "amount": 11000, "timestamp": (t0 + pd.Timedelta(minutes=b+2)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": "SBEN0050"})
            tid += 1
    rate, hits, ms = _eval_scenario(tbl, mules, True)
    rows.append(f"| Split transfers (5 branches) | Mule Recall | {len(mules)} | {hits} | {rate:.4f} | {ms} |")

    # 4. Long chains (6 hops)
    rng = np.random.default_rng(104)
    tbl = _base_tables(120, 104)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for r_i in range(5):
        chain = [f"SACC{r_i*6 + j + 1:04d}" for j in range(6)]
        mules.update(chain)
        t0 = BASE_TS + pd.Timedelta(days=15 + r_i, hours=14)
        amt = 50000
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": "SACC0099", "receiver_id": chain[0], "amount": amt, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0001"})
        tid += 1
        for j in range(5):
            amt = int(amt * 0.92)
            tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": chain[j], "receiver_id": chain[j+1], "amount": amt, "timestamp": (t0 + pd.Timedelta(minutes=(j+1)*4)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": "SBEN0002"})
            tid += 1
    rate, hits, ms = _eval_scenario(tbl, mules, True)
    rows.append(f"| Long chains (6 hops) | Mule Recall | {len(mules)} | {hits} | {rate:.4f} | {ms} |")

    # 5. Merchant-lookalike mules (holder_type = merchant)
    rng = np.random.default_rng(105)
    tbl = _base_tables(120, 105)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(20):
        tbl["accounts"][k]["holder_type"] = "merchant"
        m = tbl["accounts"][k]["account_id"]
        mules.add(m)
        t0 = BASE_TS + pd.Timedelta(days=16, hours=15)
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": "SACC0099", "receiver_id": m, "amount": 55000, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0001"})
        tid += 1
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": m, "receiver_id": "SACC0100", "amount": 50000, "timestamp": (t0 + pd.Timedelta(minutes=4)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": "SBEN0100"})
        tid += 1
    rate, hits, ms = _eval_scenario(tbl, mules, True)
    rows.append(f"| Mules disguised as merchants | Mule Recall | {len(mules)} | {hits} | {rate:.4f} | {ms} |")

    # 6. Honest Traps (Payroll, Festival, Rent, Family devices, Large one-off)
    # 6a. Payroll
    rng = np.random.default_rng(106)
    tbl = _base_tables(120, 106)
    _add_background(tbl, rng, 200)
    traps = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(10):
        tbl["accounts"][k]["holder_type"] = "payroll"
        p_acc = tbl["accounts"][k]["account_id"]
        traps.add(p_acc)
        t0 = BASE_TS + pd.Timedelta(days=20, hours=10)
        for e in range(12):
            tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": p_acc, "receiver_id": f"SACC{20+e:04d}", "amount": 35000, "timestamp": (t0 + pd.Timedelta(minutes=e)).isoformat(), "channel": "NEFT", "device_id": None, "beneficiary_id": "SBEN0020"})
            tid += 1
    rate, hits, ms = _eval_scenario(tbl, traps, False)
    rows.append(f"| Payroll trap | Honest FAR | {len(traps)} | {hits} | {rate:.4f} | {ms} |")

    # 6b. Family shared devices (10 families of 4)
    rng = np.random.default_rng(107)
    tbl = _base_tables(120, 107)
    _add_background(tbl, rng, 200)
    traps = set()
    for f in range(10):
        f_dev = f"FAM_DEV_{f}"
        tbl["devices"].append({"device_id": f_dev, "device_type": "android"})
        for j in range(4):
            aid = f"SACC{f*4 + j + 1:04d}"
            traps.add(aid)
            tbl["account_devices"].append({"account_id": aid, "device_id": f_dev, "first_seen": BASE_TS.isoformat()})
    rate, hits, ms = _eval_scenario(tbl, traps, False)
    rows.append(f"| Family shared devices (10x4) | Honest FAR | {len(traps)} | {hits} | {rate:.4f} | {ms} |")

    # 6c. Large one-off honest transfers (80k - 250k)
    rng = np.random.default_rng(108)
    tbl = _base_tables(120, 108)
    _add_background(tbl, rng, 200)
    traps = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(25):
        aid = f"SACC{k+1:04d}"
        traps.add(aid)
        tbl["transactions"].append({"txn_id": f"STXN{tid:06d}", "sender_id": aid, "receiver_id": f"SACC{k+30:04d}", "amount": int(rng.integers(80000, 250000)), "timestamp": (BASE_TS + pd.Timedelta(days=22, hours=13)).isoformat(), "channel": "NEFT", "device_id": None, "beneficiary_id": "SBEN0030"})
        tid += 1
    rate, hits, ms = _eval_scenario(tbl, traps, False)
    rows.append(f"| Large one-off transfers | Honest FAR | {len(traps)} | {hits} | {rate:.4f} | {ms} |")

    # 7. Edge cases & 20,000 transactions scale test
    rows.extend(["", "## 2. Edge Cases & 20,000-Transaction Scale Test", ""])

    # Empty transactions
    empty_tbl = _base_tables(5, 109)
    empty_frames = validate_frames({
        "accounts": pd.DataFrame(empty_tbl["accounts"]),
        "devices": pd.DataFrame(empty_tbl["devices"]),
        "account_devices": pd.DataFrame(empty_tbl["account_devices"]),
        "beneficiaries": pd.DataFrame(empty_tbl["beneficiaries"]),
        "transactions": pd.DataFrame(columns=["txn_id", "sender_id", "receiver_id", "amount", "timestamp", "channel", "device_id", "beneficiary_id"]),
        "complaints": pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"]),
    })
    out_empty = run_detection(empty_frames)
    rows.append(f"- **Empty transactions**: PASS (alerts={len(out_empty['alerts'])}, scores={len(out_empty['scores'])})")

    # Duplicate txn_id
    dup_tbl = _base_tables(5, 110)
    dup_tbl["transactions"] = [
        {"txn_id": "DUP1", "sender_id": "SACC0001", "receiver_id": "SACC0002", "amount": 500, "timestamp": BASE_TS.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0002"},
        {"txn_id": "DUP1", "sender_id": "SACC0001", "receiver_id": "SACC0002", "amount": 500, "timestamp": BASE_TS.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0002"},
    ]
    dup_ok = False
    try:
        validate_frames({k: pd.DataFrame(v) for k, v in dup_tbl.items() if v} | {"complaints": pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"])})
    except DataValidationError:
        dup_ok = True
    rows.append(f"- **Duplicate txn_id rejection**: {'PASS' if dup_ok else 'FAIL'}")

    # Bad timestamp
    bad_tbl = _base_tables(5, 111)
    bad_tbl["transactions"] = [
        {"txn_id": "BAD1", "sender_id": "SACC0001", "receiver_id": "SACC0002", "amount": 500, "timestamp": "not-a-timestamp", "channel": "UPI", "device_id": None, "beneficiary_id": "SBEN0002"},
    ]
    bad_ok = False
    try:
        validate_frames({k: pd.DataFrame(v) for k, v in bad_tbl.items() if v} | {"complaints": pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"])})
    except DataValidationError:
        bad_ok = True
    rows.append(f"- **Bad timestamp rejection**: {'PASS' if bad_ok else 'FAIL'}")

    # 20,000 transactions scale test
    rng_20k = np.random.default_rng(112)
    tbl_20k = _base_tables(1500, 112)
    _add_background(tbl_20k, rng_20k, 20000)
    frames_20k = validate_frames({
        "accounts": pd.DataFrame(tbl_20k["accounts"]),
        "devices": pd.DataFrame(tbl_20k["devices"]),
        "account_devices": pd.DataFrame(tbl_20k["account_devices"]),
        "beneficiaries": pd.DataFrame(tbl_20k["beneficiaries"]),
        "transactions": pd.DataFrame(tbl_20k["transactions"]),
        "complaints": pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"]),
    })
    t0 = time.perf_counter()
    out_20k = run_detection(frames_20k)
    ms_20k = round((time.perf_counter() - t0) * 1000.0, 1)
    rows.append(f"- **20,000 transactions scale test**: PASS ({ms_20k} ms, alerts={len(out_20k['alerts'])})")

    Path("test_reports/stress_before.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
