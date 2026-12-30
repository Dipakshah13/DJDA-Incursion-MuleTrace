"""Rule-based detection engine for MuleTrace (the five behavioral and device rules)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

from detection.config import (
    FAN_IN_MIN_SENDERS,
    FAN_IN_WINDOW_MINUTES,
    FAN_OUT_MIN_RECEIVERS,
    FAN_OUT_WINDOW_MINUTES,
    PASS_THROUGH_LOOKBACK_HOURS,
    PASS_THROUGH_MIN_INFLOW_24H,
    PASS_THROUGH_MIN_RATIO,
    PASS_THROUGH_WINDOW_MINUTES,
    SHARED_DEVICE_MIN_ACCOUNTS,
    SHIFT_AMOUNT_BINS,
    SHIFT_JSD_THRESHOLD,
    SHIFT_MIN_PAST_TXNS,
    SHIFT_RECENT_HOURS,
)

ALL_RULE_CODES = (
    "PASS_THROUGH",
    "FAN_OUT",
    "FAN_IN",
    "SHARED_DEVICE",
    "SHIFT",
)


@dataclass
class RuleHit:
    """Represents a single fired rule for an account with supporting evidence."""

    account_id: str
    code: str
    text: str
    txn_ids: list[str] = field(default_factory=list)
    device_ids: list[str] = field(default_factory=list)


def _filter_as_of(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp]
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    """Filter transactions and account_devices up to ``as_of``."""
    txns = frames["transactions"]
    acc_dev = frames["account_devices"]
    if txns.empty:
        ref_time = as_of if as_of is not None else pd.Timestamp.now(tz="Asia/Kolkata")
        return txns, acc_dev, ref_time

    if as_of is None:
        ref_time = txns["timestamp"].max()
    else:
        ref_time = pd.Timestamp(as_of)
        if ref_time.tzinfo is None and txns["timestamp"].dt.tz is not None:
            ref_time = ref_time.tz_localize(txns["timestamp"].dt.tz)

    txns_f = txns[txns["timestamp"] <= ref_time]
    if acc_dev.empty:
        acc_dev_f = acc_dev
    else:
        acc_dev_f = acc_dev[acc_dev["first_seen"] <= ref_time]
    return txns_f, acc_dev_f, ref_time


def _check_pass_through(txns: pd.DataFrame) -> list[RuleHit]:
    """Detect accounts where >=80% of >=10,000 INR inflow in 24h leaves within 10 min (FIFO)."""
    hits: list[RuleHit] = []
    if txns.empty:
        return hits

    window_ns = pd.Timedelta(minutes=PASS_THROUGH_WINDOW_MINUTES)
    lookback = pd.Timedelta(hours=PASS_THROUGH_LOOKBACK_HOURS)

    inflows_by_acc = txns.sort_values("timestamp").groupby("receiver_id", sort=False)
    outflows_by_acc = {
        acc: grp.sort_values("timestamp")
        for acc, grp in txns.groupby("sender_id", sort=False)
    }

    for acc, in_grp in inflows_by_acc:
        out_grp = outflows_by_acc.get(acc)
        if out_grp is None or out_grp.empty:
            continue

        # FIFO queue of inflows: [timestamp, remaining_amount, txn_id, original_amount, fast_matched_amount]
        in_records = [
            [row.timestamp, int(row.amount), str(row.txn_id), int(row.amount), 0, []]
            for row in in_grp.itertuples(index=False)
        ]
        queue: deque[int] = deque()
        in_idx = 0
        n_in = len(in_records)

        for out_row in out_grp.itertuples(index=False):
            out_ts = out_row.timestamp
            out_rem = int(out_row.amount)
            out_id = str(out_row.txn_id)

            while in_idx < n_in and in_records[in_idx][0] <= out_ts:
                queue.append(in_idx)
                in_idx += 1

            while out_rem > 0 and queue:
                head_idx = queue[0]
                rec = in_records[head_idx]
                take = min(rec[1], out_rem)
                rec[1] -= take
                out_rem -= take
                if out_ts - rec[0] <= window_ns:
                    rec[4] += take
                    rec[5].append(out_id)
                if rec[1] == 0:
                    queue.popleft()

        # Check sliding 24h windows ending at each inflow timestamp
        best_ratio = 0.0
        best_inflow = 0
        best_fast = 0
        best_txns: list[str] = []

        left = 0
        win_in = 0
        win_fast = 0
        for right in range(n_in):
            r_ts, _, _, r_orig, r_fast, _ = in_records[right]
            win_in += r_orig
            win_fast += r_fast
            while r_ts - in_records[left][0] > lookback:
                win_in -= in_records[left][3]
                win_fast -= in_records[left][4]
                left += 1

            if win_in >= PASS_THROUGH_MIN_INFLOW_24H and win_in > 0:
                ratio = win_fast / win_in
                if ratio >= PASS_THROUGH_MIN_RATIO and ratio >= best_ratio:
                    best_ratio = ratio
                    best_inflow = win_in
                    best_fast = win_fast
                    txns_set: list[str] = []
                    seen: set[str] = set()
                    for k in range(left, right + 1):
                        if in_records[k][4] > 0:
                            for tid in [in_records[k][2], *in_records[k][5]]:
                                if tid not in seen:
                                    seen.add(tid)
                                    txns_set.append(tid)
                    best_txns = txns_set

        if best_inflow >= PASS_THROUGH_MIN_INFLOW_24H and best_ratio >= PASS_THROUGH_MIN_RATIO:
            pct = round(best_ratio * 100)
            hits.append(
                RuleHit(
                    account_id=str(acc),
                    code="PASS_THROUGH",
                    text=(
                        f"Potential risk: {pct}% of ₹{best_inflow:,} received in 24h "
                        f"(₹{best_fast:,}) left within {PASS_THROUGH_WINDOW_MINUTES} minutes."
                    ),
                    txn_ids=best_txns,
                )
            )

    return hits


def _check_fan_window(
    txns: pd.DataFrame,
    group_col: str,
    counterparty_col: str,
    min_counterparties: int,
    window_minutes: int,
    code: str,
    direction_label: str,
) -> list[RuleHit]:
    """Sliding-window check for FAN_OUT or FAN_IN."""
    hits: list[RuleHit] = []
    if txns.empty:
        return hits

    window = pd.Timedelta(minutes=window_minutes)

    for acc, grp in txns.groupby(group_col, sort=False):
        if len(grp) < min_counterparties:
            continue
        ordered = grp.sort_values("timestamp")
        times = ordered["timestamp"].tolist()
        cps = ordered[counterparty_col].astype(str).tolist()
        tids = ordered["txn_id"].astype(str).tolist()

        counts: dict[str, int] = {}
        left = 0
        best_cp_count = 0
        best_txns: list[str] = []

        for right in range(len(times)):
            cp_r = cps[right]
            counts[cp_r] = counts.get(cp_r, 0) + 1
            while times[right] - times[left] > window:
                cp_l = cps[left]
                counts[cp_l] -= 1
                if counts[cp_l] == 0:
                    del counts[cp_l]
                left += 1

            if len(counts) >= min_counterparties and len(counts) > best_cp_count:
                best_cp_count = len(counts)
                best_txns = tids[left : right + 1]

        if best_cp_count >= min_counterparties:
            hits.append(
                RuleHit(
                    account_id=str(acc),
                    code=code,
                    text=(
                        f"Potential risk: {best_cp_count} distinct {direction_label} "
                        f"within {window_minutes} minutes."
                    ),
                    txn_ids=best_txns,
                )
            )

    return hits


def _check_shared_device(
    txns: pd.DataFrame, acc_dev: pd.DataFrame
) -> list[RuleHit]:
    """Detect devices linked to >=3 distinct accounts."""
    device_accounts: dict[str, set[str]] = {}
    device_acc_txns: dict[tuple[str, str], list[str]] = {}

    for row in acc_dev.itertuples(index=False):
        dev = str(row.device_id)
        acc = str(row.account_id)
        device_accounts.setdefault(dev, set()).add(acc)

    valid_dev_txns = txns[txns["device_id"].notna() & (txns["device_id"].astype(str) != "")]
    for row in valid_dev_txns.itertuples(index=False):
        dev = str(row.device_id)
        acc = str(row.sender_id)
        tid = str(row.txn_id)
        device_accounts.setdefault(dev, set()).add(acc)
        device_acc_txns.setdefault((dev, acc), []).append(tid)

    # Collect per-account shared devices
    acc_shared: dict[str, list[tuple[str, int, list[str]]]] = {}
    for dev, accs in device_accounts.items():
        if len(accs) >= SHARED_DEVICE_MIN_ACCOUNTS:
            for acc in accs:
                tids = device_acc_txns.get((dev, acc), [])
                acc_shared.setdefault(acc, []).append((dev, len(accs), tids))

    hits: list[RuleHit] = []
    for acc, entries in acc_shared.items():
        entries.sort(key=lambda x: x[1], reverse=True)
        devs = [e[0] for e in entries]
        max_n = entries[0][1]
        tids: list[str] = []
        for _, _, t_list in entries:
            tids.extend(t_list)
        hits.append(
            RuleHit(
                account_id=acc,
                code="SHARED_DEVICE",
                text=(
                    f"Potential risk: device {devs[0]} is shared across "
                    f"{max_n} accounts."
                ),
                txn_ids=tids,
                device_ids=devs,
            )
        )
    return hits


def _bucket_distribution(df: pd.DataFrame) -> np.ndarray:
    """Compute normalized distribution over (amount_bin x 6h_time_block) buckets."""
    n_amt = len(SHIFT_AMOUNT_BINS) - 1
    n_time = 4  # 6-hour blocks: 0-5, 6-11, 12-17, 18-23
    hist = np.zeros(n_amt * n_time, dtype=np.float64)
    if df.empty:
        return hist

    amt_idx = np.digitize(df["amount"].to_numpy(dtype=np.float64), SHIFT_AMOUNT_BINS[1:-1], right=False)
    time_idx = df["timestamp"].dt.hour.to_numpy(dtype=np.int64) // 6
    flat_idx = amt_idx * n_time + time_idx
    np.add.at(hist, flat_idx, 1.0)
    total = hist.sum()
    if total > 0:
        hist /= total
    return hist


def jsd_base2(p: np.ndarray, q: np.ndarray) -> float:
    """Jensen-Shannon divergence using log base 2, in [0, 1]."""
    m = 0.5 * (p + q)
    div = 0.0
    for dist in (p, q):
        mask = (dist > 0) & (m > 0)
        if np.any(mask):
            div += 0.5 * float(np.sum(dist[mask] * np.log2(dist[mask] / m[mask])))
    return float(np.clip(div, 0.0, 1.0))


def compute_shift_scores(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp] = None
) -> dict[str, tuple[float, list[str]]]:
    """Compute JSD SHIFT score and recent txn_ids for every account."""
    txns, _, ref_time = _filter_as_of(frames, as_of)
    accounts = frames["accounts"]
    cutoff = ref_time - pd.Timedelta(hours=SHIFT_RECENT_HOURS)

    if txns.empty:
        return {str(a): (0.0, []) for a in accounts["account_id"]}

    recent_all = txns[txns["timestamp"] > cutoff]
    past_all = txns[txns["timestamp"] <= cutoff]

    # Build per-account transaction views (both sent and received)
    recent_by_acc: dict[str, pd.DataFrame] = {}
    for acc_col in ("sender_id", "receiver_id"):
        for acc, grp in recent_all.groupby(acc_col, sort=False):
            key = str(acc)
            recent_by_acc[key] = (
                grp if key not in recent_by_acc else pd.concat([recent_by_acc[key], grp])
            )

    past_by_acc: dict[str, pd.DataFrame] = {}
    for acc_col in ("sender_id", "receiver_id"):
        for acc, grp in past_all.groupby(acc_col, sort=False):
            key = str(acc)
            past_by_acc[key] = (
                grp if key not in past_by_acc else pd.concat([past_by_acc[key], grp])
            )

    # Precompute peer distributions by holder_type for new accounts (< 5 past txns)
    acc_type_map = dict(
        zip(accounts["account_id"].astype(str), accounts["holder_type"].astype(str))
    )
    new_cutoff = ref_time - pd.Timedelta(days=90)
    new_accounts = set(
        accounts.loc[accounts["opened_at"] >= new_cutoff, "account_id"].astype(str)
    )
    peer_dists: dict[str, np.ndarray] = {}
    for htype in accounts["holder_type"].astype(str).unique():
        type_accs = {a for a, t in acc_type_map.items() if t == htype}
        new_type_accs = type_accs & new_accounts
        pool_accs = new_type_accs if new_type_accs else type_accs
        peer_txns = past_all[
            past_all["sender_id"].astype(str).isin(pool_accs)
            | past_all["receiver_id"].astype(str).isin(pool_accs)
        ]
        if not peer_txns.empty:
            peer_dists[htype] = _bucket_distribution(peer_txns)

    results: dict[str, tuple[float, list[str]]] = {}
    for acc in accounts["account_id"].astype(str):
        rec_df = recent_by_acc.get(acc)
        if rec_df is None or rec_df.empty:
            results[acc] = (0.0, [])
            continue
        rec_df = rec_df.drop_duplicates(subset=["txn_id"])
        p_recent = _bucket_distribution(rec_df)

        past_df = past_by_acc.get(acc)
        if past_df is not None:
            past_df = past_df.drop_duplicates(subset=["txn_id"])

        if past_df is not None and len(past_df) >= SHIFT_MIN_PAST_TXNS:
            q_base = _bucket_distribution(past_df)
        else:
            htype = acc_type_map.get(acc, "individual")
            q_base = peer_dists.get(htype)
            if q_base is None:
                results[acc] = (0.0, [])
                continue

        score = jsd_base2(p_recent, q_base)
        tids = rec_df["txn_id"].astype(str).tolist()
        results[acc] = (score, tids)

    return results


def _check_shift(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp]
) -> list[RuleHit]:
    """Flag accounts whose last 24h behavior diverges sharply (JSD >= 0.5)."""
    scores = compute_shift_scores(frames, as_of=as_of)
    hits: list[RuleHit] = []
    for acc, (score, tids) in scores.items():
        if score >= SHIFT_JSD_THRESHOLD and tids:
            hits.append(
                RuleHit(
                    account_id=acc,
                    code="SHIFT",
                    text=(
                        f"Potential risk: recent 24h activity shifted sharply "
                        f"from baseline (JSD={score:.2f})."
                    ),
                    txn_ids=tids,
                )
            )
    return hits


def run_rules(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp] = None
) -> dict[str, list[RuleHit]]:
    """Run all five detection rules up to ``as_of`` and return hits per account_id."""
    txns, acc_dev, ref_time = _filter_as_of(frames, as_of)

    all_hits: list[RuleHit] = []
    all_hits.extend(_check_pass_through(txns))
    all_hits.extend(
        _check_fan_window(
            txns,
            group_col="sender_id",
            counterparty_col="receiver_id",
            min_counterparties=FAN_OUT_MIN_RECEIVERS,
            window_minutes=FAN_OUT_WINDOW_MINUTES,
            code="FAN_OUT",
            direction_label="receivers",
        )
    )
    all_hits.extend(
        _check_fan_window(
            txns,
            group_col="receiver_id",
            counterparty_col="sender_id",
            min_counterparties=FAN_IN_MIN_SENDERS,
            window_minutes=FAN_IN_WINDOW_MINUTES,
            code="FAN_IN",
            direction_label="senders",
        )
    )
    all_hits.extend(_check_shared_device(txns, acc_dev))
    all_hits.extend(_check_shift(frames, as_of=ref_time))

    by_account: dict[str, list[RuleHit]] = {}
    for hit in all_hits:
        by_account.setdefault(hit.account_id, []).append(hit)
    return by_account
