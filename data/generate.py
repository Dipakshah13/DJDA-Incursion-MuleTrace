"""Synthetic dataset generator for MuleTrace India (seed 42).

Generates ~2,000 accounts over 30 days with 30 mule rings, honest look-alikes
(busy merchants, festival spikes, payroll, family shared phone, rent collector),
sleepers, and missing device IDs. All PII (holder_name, account_number) is
100% synthetic.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from detection.config import RANDOM_SEED

TZ = "+05:30"
BASE_START = pd.Timestamp("2026-11-01T00:00:00+05:30")

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Diya", "Saanvi", "Ananya", "Aadhya", "Pari", "Anika",
    "Navya", "Myra", "Sara", "Ira", "Rohan", "Vikram", "Priya", "Neha", "Kavya",
    "Siddharth", "Karan", "Meera", "Pooja", "Rahul",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Nair", "Reddy", "Iyer", "Gupta", "Mehta",
    "Joshi", "Kulkarni", "Deshmukh", "Singh", "Rao", "Malhotra", "Choudhary",
    "Bansal", "Agarwal", "Pillai", "Menon", "Das",
]
MERCHANT_NAMES = [
    "FreshMart Grocery", "Annapurna Kirana", "Metro Electronics", "Surya Pharma",
    "Spice Garden Cafe", "Bharat Textiles", "City Fuel Station", "Vani Book House",
    "Deccan Hardware", "Lotus Bakery",
]
PAYROLL_NAMES = [
    "Apex Tech Pvt Ltd", "Indus Logistics Ltd", "Sankalp Manufacturing",
    "Horizon BPO Services", "Kaveri Foods Pvt Ltd",
]


def _iso(ts: pd.Timestamp) -> str:
    return ts.isoformat()


def _synthetic_name(rng: np.random.Generator, holder_type: str, idx: int) -> str:
    if holder_type == "merchant":
        return f"{MERCHANT_NAMES[idx % len(MERCHANT_NAMES)]} #{idx}"
    if holder_type == "payroll":
        return f"{PAYROLL_NAMES[idx % len(PAYROLL_NAMES)]} #{idx}"
    if holder_type == "external":
        return f"External Cashout Node {idx}"
    return f"{FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]} {LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]}"


def generate_dataset(
    output_dir: Path | str = Path("data/generated"),
    seed: int = RANDOM_SEED,
    n_accounts: int = 2000,
    n_days: int = 30,
    n_rings: int = 30,
) -> dict[str, int]:
    """Generate synthetic MuleTrace CSVs in ``output_dir`` and return row counts."""
    rng = np.random.default_rng(seed)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # 1. Allocate account roles & holder types
    # Reserve last 40 accounts as external cashout nodes, 35 merchants, 10 payroll
    n_external = 40
    n_merchants = 35
    n_payroll = 10
    n_individuals = n_accounts - n_external - n_merchants - n_payroll

    accounts_rows: list[dict[str, Any]] = []
    acc_ids = [f"ACC{i:04d}" for i in range(1, n_accounts + 1)]
    acc_types: dict[str, str] = {}
    acc_opened: dict[str, pd.Timestamp] = {}

    for i, aid in enumerate(acc_ids):
        if i < n_individuals:
            htype = "individual"
            # Mix of old (>1 year) and newer accounts
            age_days = int(rng.integers(30, 1200))
            bal = int(rng.integers(5_000, 180_000))
        elif i < n_individuals + n_merchants:
            htype = "merchant"
            age_days = int(rng.integers(400, 1500))
            bal = int(rng.integers(50_000, 500_000))
        elif i < n_individuals + n_merchants + n_payroll:
            htype = "payroll"
            age_days = int(rng.integers(500, 1800))
            bal = int(rng.integers(500_000, 3_000_000))
        else:
            htype = "external"
            age_days = int(rng.integers(700, 2000))
            bal = 0

        opened_ts = BASE_START - pd.Timedelta(days=age_days, hours=int(rng.integers(0, 24)))
        acc_types[aid] = htype
        acc_opened[aid] = opened_ts
        accounts_rows.append(
            {
                "account_id": aid,
                "holder_type": htype,
                "opened_at": _iso(opened_ts),
                "opening_balance": bal,
                "holder_name": _synthetic_name(rng, htype, i + 1),
                "account_number": f"91{i + 1:010d}",
            }
        )

    individual_ids = acc_ids[:n_individuals]
    merchant_ids = acc_ids[n_individuals : n_individuals + n_merchants]
    payroll_ids = acc_ids[n_individuals + n_merchants : n_individuals + n_merchants + n_payroll]
    external_ids = acc_ids[n_individuals + n_merchants + n_payroll :]

    # 2. Devices and beneficiaries
    n_devices = 1650
    dev_ids = [f"DEV{i:04d}" for i in range(1, n_devices + 1)]
    dev_types = rng.choice(["android", "ios", "web", "pos"], size=n_devices, p=[0.65, 0.20, 0.10, 0.05])
    devices_rows = [{"device_id": did, "device_type": str(dt)} for did, dt in zip(dev_ids, dev_types)]

    acc_dev_rows: list[dict[str, Any]] = []
    acc_primary_dev: dict[str, str] = {}

    # Assign 1 primary device per non-external account
    for idx, aid in enumerate(individual_ids + merchant_ids + payroll_ids):
        did = dev_ids[idx % n_devices]
        acc_primary_dev[aid] = did
        first_seen = max(acc_opened[aid], BASE_START - pd.Timedelta(days=int(rng.integers(1, 90))))
        acc_dev_rows.append({"account_id": aid, "device_id": did, "first_seen": _iso(first_seen)})

    # Family phone look-alikes: 8 honest families of 3-4 accounts sharing 1 device
    family_accounts: set[str] = set()
    pool_idx = 0
    for f_idx in range(8):
        fam_size = int(rng.integers(3, 5))
        fam_dev = dev_ids[1500 + f_idx]
        for _ in range(fam_size):
            aid = individual_ids[pool_idx]
            pool_idx += 1
            family_accounts.add(aid)
            acc_primary_dev[aid] = fam_dev
            acc_dev_rows.append(
                {"account_id": aid, "device_id": fam_dev, "first_seen": _iso(acc_opened[aid])}
            )

    # Rent collector look-alikes: 6 honest individuals receiving monthly rent
    rent_collectors = individual_ids[pool_idx : pool_idx + 6]
    pool_idx += 6
    festival_accounts = individual_ids[pool_idx : pool_idx + 15]
    pool_idx += 15

    # Reserve honest individuals vs ring mules + sleepers
    available_for_rings = individual_ids[pool_idx:]
    rng.shuffle(available_for_rings)

    # 3. Build 30 mule rings spread across all 3 time splits:
    # Train: days 1-20 (18 rings), Calibrate: days 21-24 (5 rings), Test: days 25-30 (7 rings)
    n_rings = 30
    ring_days = (
        list(rng.integers(1, 19, size=18))
        + list(rng.integers(21, 24, size=5))
        + list(rng.integers(25, n_days - 1, size=7))
    )
    rng.shuffle(ring_days)

    labels_map: dict[str, tuple[int, str, str]] = {}
    ring_cursor = 0
    txns: list[dict[str, Any]] = []
    complaints: list[dict[str, Any]] = []
    txn_counter = 1
    cmp_counter = 1

    ben_map = {aid: f"BEN{i:04d}" for i, aid in enumerate(acc_ids, start=1)}
    beneficiaries_rows = [{"beneficiary_id": bid, "account_id": aid} for aid, bid in ben_map.items()]

    def add_txn(
        sender: str,
        receiver: str,
        amount: int,
        ts: pd.Timestamp,
        channel: str = "UPI",
        device_id: str | None = None,
    ) -> str:
        nonlocal txn_counter
        tid = f"TXN{txn_counter:06d}"
        txn_counter += 1
        # ~12% missing device IDs
        if device_id is None and rng.random() > 0.12:
            device_id = acc_primary_dev.get(sender)
        elif device_id == "":
            device_id = None
        txns.append(
            {
                "txn_id": tid,
                "sender_id": sender,
                "receiver_id": receiver,
                "amount": int(max(1, amount)),
                "timestamp": _iso(ts),
                "channel": channel,
                "device_id": device_id,
                "beneficiary_id": ben_map[receiver],
            }
        )
        return tid

    honest_pool = available_for_rings[300:]  # remaining honest individuals

    archetypes = ["fast", "slow", "small", "split_merge", "long_chain", "merchant_mule"]
    archetype_probs = [0.25, 0.25, 0.15, 0.12, 0.13, 0.10]

    for r_idx in range(n_rings):
        ring_id = f"RING{r_idx + 1:03d}"
        arch = str(rng.choice(archetypes, p=archetype_probs))
        ring_size = int(rng.integers(6, 9)) if arch == "long_chain" else int(rng.integers(4, 10))
        members = available_for_rings[ring_cursor : ring_cursor + ring_size]
        ring_cursor += ring_size

        # Optional sleeper account sharing a device with the ring (not transacting in ring)
        sleeper = available_for_rings[ring_cursor]
        ring_cursor += 1
        ring_dev = dev_ids[1520 + r_idx]

        # Some rings share a device across 3-4 members; some don't (harder cases)
        if rng.random() < 0.65:
            n_shared = min(len(members), int(rng.integers(3, 6)))
            for m in members[:n_shared]:
                acc_primary_dev[m] = ring_dev
                acc_dev_rows.append(
                    {
                        "account_id": m,
                        "device_id": ring_dev,
                        "first_seen": _iso(BASE_START + pd.Timedelta(days=int(ring_days[r_idx]) - 1)),
                    }
                )
            # Link sleeper to ring device
            acc_dev_rows.append(
                {
                    "account_id": sleeper,
                    "device_id": ring_dev,
                    "first_seen": _iso(BASE_START + pd.Timedelta(days=int(ring_days[r_idx]))),
                }
            )
        labels_map[sleeper] = (0, "", "sleeper")

        for m in members:
            labels_map[m] = (1, ring_id, "mule")

        # Make 1-2 members dormant accounts that wake up, and 1 new account
        for m in members[: min(2, len(members))]:
            acc_opened[m] = BASE_START - pd.Timedelta(days=int(rng.integers(300, 900)))
            old_ts = BASE_START - pd.Timedelta(days=int(rng.integers(30, 120)), hours=14)
            add_txn(m, honest_pool[int(rng.integers(0, len(honest_pool)))], int(rng.integers(200, 900)), old_ts, "UPI")
        if len(members) >= 3:
            acc_opened[members[2]] = BASE_START + pd.Timedelta(days=max(0, int(ring_days[r_idx]) - int(rng.integers(1, 7))))

        # If merchant-disguised mule, give small background customer inflows
        if arch == "merchant_mule":
            for m in members:
                for bd in range(max(0, int(ring_days[r_idx]) - 5), int(ring_days[r_idx]) + 1):
                    for _ in range(int(rng.integers(1, 4))):
                        cust = honest_pool[int(rng.integers(0, len(honest_pool)))]
                        bts = BASE_START + pd.Timedelta(days=bd, hours=int(rng.integers(10, 20)), minutes=int(rng.integers(0, 60)))
                        add_txn(cust, m, int(rng.integers(200, 1_800)), bts, channel="UPI")

        # Active ring event day
        day_offset = int(ring_days[r_idx])
        t0 = BASE_START + pd.Timedelta(
            days=day_offset,
            hours=int(rng.integers(9, 20)),
            minutes=int(rng.integers(0, 60)),
        )
        victim = honest_pool[int(rng.integers(0, len(honest_pool)))]
        if arch == "small":
            scam_amt = int(rng.integers(2_500, 10_000))
        else:
            scam_amt = int(rng.integers(15_000, 130_000))
        entry_mule = members[0]
        scam_tid = add_txn(victim, entry_mule, scam_amt, t0, channel="UPI")

        # File complaint for ~60% of rings
        if rng.random() < 0.60:
            complaints.append(
                {
                    "complaint_id": f"CMP{cmp_counter:03d}",
                    "victim_account": victim,
                    "txn_id": scam_tid,
                    "reported_at": _iso(t0 + pd.Timedelta(minutes=int(rng.integers(8, 45)))),
                }
            )
            cmp_counter += 1

        if arch == "slow":
            hop_min = (180, 1440)  # 3h to 24h per hop
            retain_factor = float(rng.uniform(0.75, 0.92))
        elif arch == "long_chain":
            hop_min = (15, 180)
            retain_factor = float(rng.uniform(0.82, 0.94))
        elif arch in ("split_merge", "merchant_mule"):
            hop_min = (10, 120)
            retain_factor = float(rng.uniform(0.78, 0.92))
        elif arch == "small":
            hop_min = (5, 90)
            retain_factor = float(rng.uniform(0.75, 0.90))
        else:
            hop_min = (2, 9)
            retain_factor = 0.90

        t_cur = t0
        aggregator = members[-1]
        max_end = BASE_START + pd.Timedelta(days=n_days, hours=23)

        if arch == "long_chain":
            cur_amt = scam_amt
            for i in range(len(members) - 1):
                t_cur = min(max_end, t_cur + pd.Timedelta(minutes=int(rng.integers(*hop_min))))
                cur_amt = max(500, int(cur_amt * retain_factor))
                add_txn(members[i], members[i + 1], cur_amt, t_cur, channel="IMPS")
        else:
            # Fan-out from entry_mule to layer mules, then fan-in to aggregator
            fan_targets = members[1 : min(len(members) - 1, 6)]
            if not fan_targets:
                fan_targets = [members[-1]]
            rem = scam_amt
            min_part = 400 if arch == "small" else 2000
            for idx_t, target in enumerate(fan_targets):
                part = rem // (len(fan_targets) - idx_t)
                jitter = int(rng.integers(-200, 200)) if arch == "small" else int(rng.integers(-1000, 1000))
                part = max(min_part, min(rem, part + jitter))
                rem -= part
                t_hop = min(max_end, t0 + pd.Timedelta(minutes=int(rng.integers(*hop_min))))
                add_txn(entry_mule, target, part, t_hop, channel="IMPS")
                if target != aggregator:
                    t_hop2 = min(max_end, t_hop + pd.Timedelta(minutes=int(rng.integers(*hop_min))))
                    add_txn(target, aggregator, max(300, int(part * retain_factor)), t_hop2, channel="IMPS")
                    t_cur = max(t_cur, t_hop2)

        # Cash-out from aggregator to external
        ext = external_ids[int(rng.integers(0, len(external_ids)))]
        cash_amt = max(500, int(scam_amt * float(rng.uniform(0.65, 0.90))))
        add_txn(
            aggregator,
            ext,
            cash_amt,
            min(max_end, t_cur + pd.Timedelta(minutes=int(rng.integers(5, 30)))),
            channel="ATM",
        )

    # 4. Honest background traffic over 30 days
    for aid in honest_pool:
        n_tx = int(rng.integers(4, 14))
        for _ in range(n_tx):
            d = int(rng.integers(0, n_days))
            hr = int(rng.integers(8, 22))
            ts = BASE_START + pd.Timedelta(days=d, hours=hr, minutes=int(rng.integers(0, 60)))
            if rng.random() < 0.65:
                recv = merchant_ids[int(rng.integers(0, len(merchant_ids)))]
                amt = int(rng.integers(120, 4_500))
            else:
                recv = honest_pool[int(rng.integers(0, len(honest_pool)))]
                if recv == aid:
                    continue
                # Occasional larger honest P2P transfers (rent, gifts, tuition) for realistic overlap
                amt = int(rng.integers(15_000, 75_000)) if rng.random() < 0.08 else int(rng.integers(300, 14_000))
            add_txn(aid, recv, amt, ts, channel="UPI")

    # 5. Honest look-alikes
    # 5a. Busy merchants: steady daily inflows from many customers, slow supplier payouts
    for mid in merchant_ids:
        for d in range(n_days):
            n_cust = int(rng.integers(5, 12))
            for _ in range(n_cust):
                cust = honest_pool[int(rng.integers(0, len(honest_pool)))]
                ts = BASE_START + pd.Timedelta(
                    days=d, hours=int(rng.integers(9, 22)), minutes=int(rng.integers(0, 60))
                )
                add_txn(cust, mid, int(rng.integers(150, 3_500)), ts, channel="UPI")
            if d % 3 == 0:
                ext = external_ids[int(rng.integers(0, len(external_ids)))]
                add_txn(
                    mid,
                    ext,
                    int(rng.integers(15_000, 45_000)),
                    BASE_START + pd.Timedelta(days=d, hours=21, minutes=30),
                    channel="NEFT",
                )

    # 5b. Payroll: bursts of salary payouts on day 1 and day 28
    employees = honest_pool[:120]
    for p_idx, pid in enumerate(payroll_ids):
        emp_slice = employees[p_idx * 10 : (p_idx + 1) * 10]
        for pay_day in (1, 28):
            t_pay = BASE_START + pd.Timedelta(days=pay_day, hours=10)
            for k, emp in enumerate(emp_slice):
                sal = int(rng.integers(25_000, 75_000))
                t_sal = t_pay + pd.Timedelta(minutes=k)
                add_txn(pid, emp, sal, t_sal, channel="NEFT")
                # Salary then rent + bill payments look-alike (1h-18h later)
                if k % 2 == 0:
                    rc = rent_collectors[k % len(rent_collectors)]
                    add_txn(
                        emp,
                        rc,
                        int(sal * float(rng.uniform(0.25, 0.40))),
                        t_sal + pd.Timedelta(hours=int(rng.integers(1, 14))),
                        channel="UPI",
                    )
                    for b_i in range(2):
                        add_txn(
                            emp,
                            merchant_ids[(k + b_i) % len(merchant_ids)],
                            int(rng.integers(1_200, 4_500)),
                            t_sal + pd.Timedelta(hours=int(rng.integers(2, 20))),
                            channel="UPI",
                        )

    # 5c. Rent collectors: monthly rent from 4-5 tenants around day 2-4 and day 25-27
    for rc_idx, rc in enumerate(rent_collectors):
        tenants = honest_pool[200 + rc_idx * 5 : 200 + (rc_idx + 1) * 5]
        for base_d in (2, 25):
            for t_idx, ten in enumerate(tenants):
                ts = BASE_START + pd.Timedelta(days=base_d + (t_idx % 2), hours=11, minutes=t_idx * 2)
                add_txn(ten, rc, int(rng.integers(12_000, 22_000)), ts, channel="UPI")
            # Property maintenance/mortgage payout 24h later
            add_txn(
                rc,
                external_ids[rc_idx % len(external_ids)],
                int(rng.integers(15_000, 35_000)),
                BASE_START + pd.Timedelta(days=base_d + 2, hours=16),
                channel="NEFT",
            )

    # 5d. Festival spike honest accounts: normal small txns, then shopping spikes on day 15 and day 26
    for fa in festival_accounts:
        for d in (2, 6, 10, 22):
            ts = BASE_START + pd.Timedelta(days=d, hours=15)
            add_txn(fa, merchant_ids[0], int(rng.integers(300, 1_200)), ts, channel="UPI")
        for spike_d in (15, 26):
            for s in range(4):
                ts = BASE_START + pd.Timedelta(days=spike_d, hours=18, minutes=s * 20)
                add_txn(
                    fa,
                    merchant_ids[int(rng.integers(0, len(merchant_ids)))],
                    int(rng.integers(8_000, 25_000)),
                    ts,
                    channel="UPI",
                )

    # 5e. Family phone accounts: normal spread-out transactions
    for fa in family_accounts:
        for d in (3, 12, 22):
            ts = BASE_START + pd.Timedelta(days=d, hours=17)
            add_txn(fa, merchant_ids[int(rng.integers(0, len(merchant_ids)))], int(rng.integers(250, 1500)), ts, channel="UPI")

    # 5f. Honest traders: multiple inflows followed by supplier payouts (kept in test & train)
    for tr_idx, tr in enumerate(honest_pool[260:272]):
        for d in (4, 11, 18, 26):
            for c_i in range(3):
                buyer = honest_pool[int(rng.integers(0, 180))]
                ts_in = BASE_START + pd.Timedelta(days=d, hours=10 + c_i * 2, minutes=int(rng.integers(0, 45)))
                add_txn(buyer, tr, int(rng.integers(4_000, 16_000)), ts_in, channel="UPI")
            add_txn(
                tr,
                merchant_ids[tr_idx % len(merchant_ids)],
                int(rng.integers(8_000, 20_000)),
                BASE_START + pd.Timedelta(days=d, hours=20),
                channel="IMPS",
            )

    # 6. Build labels.csv for every account
    labels_rows: list[dict[str, Any]] = []
    for aid in acc_ids:
        if aid in labels_map:
            is_m, rid, role = labels_map[aid]
        else:
            is_m, rid, role = 0, "", acc_types[aid]
        labels_rows.append(
            {"account_id": aid, "is_mule": is_m, "ring_id": rid, "role": role}
        )

    # Update accounts.csv with final opened_at and holder_type (including dormant/merchant ring accounts)
    for row in accounts_rows:
        row["opened_at"] = _iso(acc_opened[row["account_id"]])
        row["holder_type"] = acc_types[row["account_id"]]

    dfs = {
        "accounts": pd.DataFrame(accounts_rows),
        "devices": pd.DataFrame(devices_rows),
        "account_devices": pd.DataFrame(acc_dev_rows).drop_duplicates(subset=["account_id", "device_id"]),
        "beneficiaries": pd.DataFrame(beneficiaries_rows),
        "transactions": pd.DataFrame(txns).sort_values("timestamp").reset_index(drop=True),
        "complaints": pd.DataFrame(complaints).sort_values("reported_at").reset_index(drop=True),
        "labels": pd.DataFrame(labels_rows),
    }

    counts: dict[str, int] = {}
    for name, df in dfs.items():
        df.to_csv(out_path / f"{name}.csv", index=False)
        counts[name] = len(df)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic MuleTrace data.")
    parser.add_argument("--output", default="data/generated", help="Output directory")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="Random seed")
    args = parser.parse_args()
    counts = generate_dataset(output_dir=args.output, seed=args.seed)
    print("Generated synthetic dataset:", counts)


if __name__ == "__main__":
    main()
