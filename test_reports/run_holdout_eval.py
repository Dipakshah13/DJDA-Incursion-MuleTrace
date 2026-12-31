"""Final holdout evaluation comparing old backup model vs new model on unused seeds (201..212)."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from detection import run_detection, validate_frames

BASE_TS = pd.Timestamp("2026-11-01T09:00:00+05:30")
OLD_ARTIFACTS = Path(os.getenv("OLD_ARTIFACTS_DIR", "detection/artifacts_backup"))
NEW_ARTIFACTS = Path("detection/artifacts")


def _base_tables(n_accounts: int = 120, seed: int = 201) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    accounts, devices, acc_dev, bens = [], [], [], []
    for i in range(1, n_accounts + 1):
        aid = f"HACC{i:04d}"
        did = f"HDEV{i:04d}"
        accounts.append(
            {
                "account_id": aid,
                "holder_type": "individual",
                "opened_at": (BASE_TS - pd.Timedelta(days=int(rng.integers(45, 850)))).isoformat(),
                "opening_balance": 50000,
            }
        )
        devices.append({"device_id": did, "device_type": "android"})
        acc_dev.append({"account_id": aid, "device_id": did, "first_seen": BASE_TS.isoformat()})
        bens.append({"beneficiary_id": f"HBEN{i:04d}", "account_id": aid})
    return {
        "accounts": accounts,
        "devices": devices,
        "account_devices": acc_dev,
        "beneficiaries": bens,
        "transactions": [],
        "complaints": [],
    }


def _add_background(tbl: dict[str, Any], rng: np.random.Generator, count: int = 260) -> None:
    accs = [a["account_id"] for a in tbl["accounts"]]
    idx = len(tbl["transactions"]) + 1
    for _ in range(count):
        s, r = rng.choice(accs, size=2, replace=False)
        ts = BASE_TS + pd.Timedelta(days=int(rng.integers(0, 26)), hours=int(rng.integers(8, 21)))
        tbl["transactions"].append(
            {
                "txn_id": f"HTXN{idx:06d}",
                "sender_id": str(s),
                "receiver_id": str(r),
                "amount": int(rng.integers(250, 3800)),
                "timestamp": ts.isoformat(),
                "channel": "UPI",
                "device_id": None,
                "beneficiary_id": f"HBEN_{r}",
            }
        )
        idx += 1


def _eval_both(tbl: dict[str, Any], target_ids: set[str]) -> dict[str, dict[str, Any]]:
    dfs = {k: pd.DataFrame(v) for k, v in tbl.items()}
    if dfs["complaints"].empty:
        dfs["complaints"] = pd.DataFrame(columns=["complaint_id", "victim_account", "txn_id", "reported_at"])
    if dfs["account_devices"].empty:
        dfs["account_devices"] = pd.DataFrame(columns=["account_id", "device_id", "first_seen"])
    frames = validate_frames(dfs)
    res: dict[str, dict[str, Any]] = {}
    for label, art_dir in (("old", OLD_ARTIFACTS), ("new", NEW_ARTIFACTS)):
        t0 = time.perf_counter()
        out = run_detection(frames, artifacts_dir=art_dir)
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        alerted = {a["account_id"] for a in out.get("alerts", [])}
        reviewed = {a["account_id"] for a in out.get("review", [])}
        n_tgt = max(len(target_ids), 1)
        a_hits = len(target_ids & alerted)
        r_hits = len(target_ids & reviewed)
        res[label] = {
            "n": len(target_ids),
            "alert_hits": a_hits,
            "alert_rate": a_hits / n_tgt,
            "review_hits": r_hits,
            "review_rate": r_hits / n_tgt,
            "combined_rate": (a_hits + r_hits) / n_tgt,
            "ms": ms,
        }
    return res


def main() -> None:
    scenarios: list[tuple[str, str, dict[str, Any], set[str]]] = []

    # 1. Slow mules (6h - 60h delays) - seed 201
    rng = np.random.default_rng(201)
    tbl = _base_tables(130, 201)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(30):
        m = f"HACC{k+1:04d}"
        mules.add(m)
        victim = f"HACC{101 + (k % 25):04d}"
        ext = f"HACC{71 + (k % 25):04d}"
        t0 = BASE_TS + pd.Timedelta(days=int(rng.integers(2, 20)), hours=10)
        amt = int(rng.integers(22_000, 95_000))
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": victim, "receiver_id": m, "amount": amt, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": f"HDEV{101+(k%25):04d}", "beneficiary_id": f"HBEN_{m}"})
        tid += 1
        t1 = t0 + pd.Timedelta(hours=int(rng.integers(6, 60)))
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": m, "receiver_id": ext, "amount": int(amt * float(rng.uniform(0.80, 0.94))), "timestamp": t1.isoformat(), "channel": "IMPS", "device_id": f"HDEV{k+1:04d}", "beneficiary_id": f"HBEN_{ext}"})
        tid += 1
    scenarios.append(("Slow mules (6h-60h)", "Mule Recall", tbl, mules))

    # 2. Small amounts (Rs 1,000 - 7,500) - seed 202
    rng = np.random.default_rng(202)
    tbl = _base_tables(130, 202)
    _add_background(tbl, rng, 250)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(30):
        m = f"HACC{k+1:04d}"
        mules.add(m)
        victim = f"HACC{101 + (k % 25):04d}"
        ext = f"HACC{71 + (k % 25):04d}"
        t0 = BASE_TS + pd.Timedelta(days=int(rng.integers(2, 20)), hours=14)
        amt = int(rng.integers(1_000, 7_500))
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": victim, "receiver_id": m, "amount": amt, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": f"HBEN_{m}"})
        tid += 1
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": m, "receiver_id": ext, "amount": int(amt * 0.88), "timestamp": (t0 + pd.Timedelta(minutes=12)).isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": f"HBEN_{ext}"})
        tid += 1
    scenarios.append(("Small amounts (1k-7.5k)", "Mule Recall", tbl, mules))

    # 3. Split-then-merge (6 branches) - seed 203
    rng = np.random.default_rng(203)
    tbl = _base_tables(130, 203)
    _add_background(tbl, rng, 220)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for r in range(4):
        entry = f"HACC{r*8+1:04d}"
        agg = f"HACC{r*8+8:04d}"
        mules.update({entry, agg})
        t0 = BASE_TS + pd.Timedelta(days=5 + r * 4, hours=11)
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": f"HACC{110+r:04d}", "receiver_id": entry, "amount": 90_000, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": f"HBEN_{entry}"})
        tid += 1
        for b in range(6):
            mid = f"HACC{r*8+2+b:04d}"
            mules.add(mid)
            tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": entry, "receiver_id": mid, "amount": 14_500, "timestamp": (t0 + pd.Timedelta(minutes=8+b*3)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": f"HBEN_{mid}"})
            tid += 1
            tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": mid, "receiver_id": agg, "amount": 13_500, "timestamp": (t0 + pd.Timedelta(minutes=25+b*4)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": f"HBEN_{agg}"})
            tid += 1
    scenarios.append(("Split-then-merge (6 branches)", "Mule Recall", tbl, mules))

    # 4. Long chains (7 hops) - seed 204
    rng = np.random.default_rng(204)
    tbl = _base_tables(130, 204)
    _add_background(tbl, rng, 220)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for r in range(5):
        chain = [f"HACC{r*7+1+i:04d}" for i in range(7)]
        mules.update(chain)
        t_cur = BASE_TS + pd.Timedelta(days=3 + r * 3, hours=12)
        amt = 80_000
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": f"HACC{115+r:04d}", "receiver_id": chain[0], "amount": amt, "timestamp": t_cur.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": f"HBEN_{chain[0]}"})
        tid += 1
        for i in range(6):
            t_cur = t_cur + pd.Timedelta(minutes=int(rng.integers(25, 110)))
            amt = int(amt * 0.90)
            tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": chain[i], "receiver_id": chain[i+1], "amount": amt, "timestamp": t_cur.isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": f"HBEN_{chain[i+1]}"})
            tid += 1
    scenarios.append(("Long chains (7 hops)", "Mule Recall", tbl, mules))

    # 5. Mules disguised as merchants - seed 205
    rng = np.random.default_rng(205)
    tbl = _base_tables(130, 205)
    _add_background(tbl, rng, 220)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(20):
        m = f"HACC{k+1:04d}"
        mules.add(m)
        tbl["accounts"][k]["holder_type"] = "merchant"
        t0 = BASE_TS + pd.Timedelta(days=4 + (k % 15), hours=15)
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": f"HACC{95+(k%20):04d}", "receiver_id": m, "amount": 55_000, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": f"HBEN_{m}"})
        tid += 1
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": m, "receiver_id": f"HACC{65+(k%20):04d}", "amount": 49_500, "timestamp": (t0 + pd.Timedelta(minutes=10)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": f"HBEN_EXT{k}"})
        tid += 1
    scenarios.append(("Mules disguised as merchants", "Mule Recall", tbl, mules))

    # 6. Missing devices (all device_id=None on fast mules) - seed 206
    rng = np.random.default_rng(206)
    tbl = _base_tables(120, 206)
    tbl["account_devices"] = []
    _add_background(tbl, rng, 200)
    mules = set()
    tid = len(tbl["transactions"]) + 1
    for k in range(20):
        m = f"HACC{k+1:04d}"
        mules.add(m)
        t0 = BASE_TS + pd.Timedelta(days=3 + (k % 14), hours=13)
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": f"HACC{95+(k%20):04d}", "receiver_id": m, "amount": 45_000, "timestamp": t0.isoformat(), "channel": "UPI", "device_id": None, "beneficiary_id": f"HBEN_{m}"})
        tid += 1
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": m, "receiver_id": f"HACC{65+(k%20):04d}", "amount": 41_000, "timestamp": (t0 + pd.Timedelta(minutes=7)).isoformat(), "channel": "IMPS", "device_id": None, "beneficiary_id": f"HBEN_EXT{k}"})
        tid += 1
    scenarios.append(("Missing devices (all None)", "Mule Recall", tbl, mules))

    # 7. Honest: Payroll - seed 207
    rng = np.random.default_rng(207)
    tbl = _base_tables(120, 207)
    _add_background(tbl, rng, 200)
    pay = {f"HACC{i:04d}" for i in range(1, 11)}
    tid = len(tbl["transactions"]) + 1
    for i, p in enumerate(sorted(pay)):
        for e in range(10):
            emp = f"HACC{21 + (i*8 + e) % 90:04d}"
            tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": p, "receiver_id": emp, "amount": 35_000, "timestamp": (BASE_TS + pd.Timedelta(days=2, hours=10, minutes=e)).isoformat(), "channel": "NEFT", "device_id": f"HDEV{i+1:04d}", "beneficiary_id": f"HBEN_{emp}"})
            tid += 1
    scenarios.append(("Honest: Payroll", "Honest FAR", tbl, pay))

    # 8. Honest: Festival sales - seed 208
    rng = np.random.default_rng(208)
    tbl = _base_tables(120, 208)
    _add_background(tbl, rng, 200)
    fest = {f"HACC{i:04d}" for i in range(1, 16)}
    tid = len(tbl["transactions"]) + 1
    for i, f in enumerate(sorted(fest)):
        for s in range(5):
            merch = f"HACC{100 + (s % 15):04d}"
            tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": f, "receiver_id": merch, "amount": int(rng.integers(8_000, 24_000)), "timestamp": (BASE_TS + pd.Timedelta(days=15, hours=18, minutes=s*15)).isoformat(), "channel": "UPI", "device_id": f"HDEV{i+1:04d}", "beneficiary_id": f"HBEN_{merch}"})
            tid += 1
    scenarios.append(("Honest: Festival sales", "Honest FAR", tbl, fest))

    # 9. Honest: Rent collectors - seed 209
    rng = np.random.default_rng(209)
    tbl = _base_tables(120, 209)
    _add_background(tbl, rng, 200)
    rcs = {f"HACC{i:04d}" for i in range(1, 11)}
    tid = len(tbl["transactions"]) + 1
    for i, rc in enumerate(sorted(rcs)):
        for t in range(5):
            ten = f"HACC{30 + i*6 + t:04d}"
            tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": ten, "receiver_id": rc, "amount": int(rng.integers(12_000, 22_000)), "timestamp": (BASE_TS + pd.Timedelta(days=3 + (t % 2), hours=11, minutes=t*3)).isoformat(), "channel": "UPI", "device_id": f"HDEV{30+i*6+t:04d}", "beneficiary_id": f"HBEN_{rc}"})
            tid += 1
    scenarios.append(("Honest: Rent collectors", "Honest FAR", tbl, rcs))

    # 10. Honest: Family shared devices - seed 210
    rng = np.random.default_rng(210)
    tbl = _base_tables(120, 210)
    fam = {f"HACC{i:04d}" for i in range(1, 41)}
    for k in range(10):
        shared_dev = f"HFAMDEV{k:03d}"
        tbl["devices"].append({"device_id": shared_dev, "device_type": "android"})
        for j in range(4):
            aid = f"HACC{k*4+j+1:04d}"
            tbl["account_devices"].append({"account_id": aid, "device_id": shared_dev, "first_seen": BASE_TS.isoformat()})
    _add_background(tbl, rng, 220)
    scenarios.append(("Honest: Family shared devices", "Honest FAR", tbl, fam))

    # 11. Honest: Large one-off transfers - seed 211
    rng = np.random.default_rng(211)
    tbl = _base_tables(120, 211)
    _add_background(tbl, rng, 200)
    big = {f"HACC{i:04d}" for i in range(1, 26)}
    tid = len(tbl["transactions"]) + 1
    for i, b in enumerate(sorted(big)):
        tbl["transactions"].append({"txn_id": f"HTXN{tid:06d}", "sender_id": b, "receiver_id": f"HACC{60+i:04d}", "amount": int(rng.integers(55_000, 125_000)), "timestamp": (BASE_TS + pd.Timedelta(days=10 + (i % 10), hours=16)).isoformat(), "channel": "NEFT", "device_id": f"HDEV{i+1:04d}", "beneficiary_id": f"HBEN_{60+i}"})
        tid += 1
    scenarios.append(("Honest: Large one-offs", "Honest FAR", tbl, big))

    lines = [
        "# Final Holdout Evaluation (`stress_after.md`)",
        "",
        "Unused seeds `201..211`, comparing **Old Model** (`artifacts_backup_v2`) vs **New Model** (`detection/artifacts`).",
        "",
        "| Scenario | Metric | N | Old Alert (>=50) | New Alert (>=50) | New Review (30-49) | New Alert+Review | Latency (New ms) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, mtype, tbl, tgt in scenarios:
        r = _eval_both(tbl, tgt)
        o, n = r["old"], r["new"]
        lines.append(
            f"| {name} | {mtype} | {n['n']} | "
            f"{o['alert_hits']}/{o['n']} ({o['alert_rate']:.1%}) | "
            f"{n['alert_hits']}/{n['n']} ({n['alert_rate']:.1%}) | "
            f"{n['review_hits']}/{n['n']} ({n['review_rate']:.1%}) | "
            f"{n['combined_rate']:.1%} | {n['ms']} |"
        )

    out_path = Path("test_reports/stress_after.md")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
