"""Per-account feature engineering for MuleTrace detection."""

from __future__ import annotations

from collections import deque
from typing import Optional

import numpy as np
import pandas as pd

from detection.rules import _filter_as_of, compute_shift_scores

FEATURE_COLUMNS = [
    "in_total",
    "out_total",
    "in_count",
    "out_count",
    "unique_senders",
    "unique_receivers",
    "unique_counterparties",
    "median_dwell_minutes",
    "pass_through_share",
    "pass_through_1h",
    "pass_through_24h",
    "pass_through_72h",
    "max_fan_out_10m",
    "max_fan_out_1h",
    "max_fan_out_24h",
    "max_fan_out_72h",
    "max_fan_in_10m",
    "max_fan_in_1h",
    "max_fan_in_24h",
    "max_fan_in_72h",
    "chain_2hop_count",
    "split_merge_score",
    "out_in_ratio",
    "account_age_days",
    "max_device_accounts",
    "shift_score",
    "is_payroll",
    "is_external",
]

DEFAULT_NO_DWELL_MINUTES = 10_080.0  # 7 days for accounts without matched outflows


def _fifo_dwell_and_passthrough(
    txns: pd.DataFrame,
) -> tuple[
    dict[str, float],
    dict[str, float],
    dict[str, float],
    dict[str, float],
    dict[str, float],
]:
    """Compute median FIFO dwell (min) and 10m / 1h / 24h / 72h pass-through shares."""
    median_dwell: dict[str, float] = {}
    pt_10m: dict[str, float] = {}
    pt_1h: dict[str, float] = {}
    pt_24h: dict[str, float] = {}
    pt_72h: dict[str, float] = {}
    if txns.empty:
        return median_dwell, pt_10m, pt_1h, pt_24h, pt_72h

    inflows_by_acc = txns.sort_values("timestamp").groupby("receiver_id", sort=False)
    outflows_by_acc = {
        acc: grp.sort_values("timestamp")
        for acc, grp in txns.groupby("sender_id", sort=False)
    }

    for acc, in_grp in inflows_by_acc:
        acc_str = str(acc)
        total_in = int(in_grp["amount"].sum())
        out_grp = outflows_by_acc.get(acc)
        if out_grp is None or out_grp.empty:
            median_dwell[acc_str] = DEFAULT_NO_DWELL_MINUTES
            pt_10m[acc_str] = pt_1h[acc_str] = pt_24h[acc_str] = pt_72h[acc_str] = 0.0
            continue

        queue: deque[list[object]] = deque()
        in_rows = [[row.timestamp, int(row.amount)] for row in in_grp.itertuples(index=False)]
        in_idx = 0
        n_in = len(in_rows)
        dwell_minutes: list[float] = []
        fast_10m = fast_1h = fast_24h = fast_72h = 0

        for out_row in out_grp.itertuples(index=False):
            out_ts = out_row.timestamp
            out_rem = int(out_row.amount)

            while in_idx < n_in and in_rows[in_idx][0] <= out_ts:
                queue.append(in_rows[in_idx])
                in_idx += 1

            while out_rem > 0 and queue:
                head = queue[0]
                in_ts = head[0]
                rem_in = int(head[1])
                take = min(rem_in, out_rem)
                head[1] = rem_in - take
                out_rem -= take

                delta_min = (out_ts - in_ts).total_seconds() / 60.0
                dwell_minutes.append(delta_min)
                if delta_min <= 10.0:
                    fast_10m += take
                if delta_min <= 60.0:
                    fast_1h += take
                if delta_min <= 1440.0:
                    fast_24h += take
                if delta_min <= 4320.0:
                    fast_72h += take

                if head[1] == 0:
                    queue.popleft()

        median_dwell[acc_str] = (
            float(np.median(dwell_minutes)) if dwell_minutes else DEFAULT_NO_DWELL_MINUTES
        )
        denom = float(total_in) if total_in > 0 else 1.0
        pt_10m[acc_str] = float(min(1.0, fast_10m / denom))
        pt_1h[acc_str] = float(min(1.0, fast_1h / denom))
        pt_24h[acc_str] = float(min(1.0, fast_24h / denom))
        pt_72h[acc_str] = float(min(1.0, fast_72h / denom))

    return median_dwell, pt_10m, pt_1h, pt_24h, pt_72h


def _max_distinct_in_windows(
    txns: pd.DataFrame, group_col: str, cp_col: str, windows_min: tuple[int, ...]
) -> dict[str, list[int]]:
    """Max distinct counterparties in sliding windows (in minutes) per account."""
    out: dict[str, list[int]] = {}
    if txns.empty:
        return out
    deltas = [pd.Timedelta(minutes=w) for w in windows_min]

    for acc, grp in txns.groupby(group_col, sort=False):
        ordered = grp.sort_values("timestamp")
        times = ordered["timestamp"].tolist()
        cps = ordered[cp_col].astype(str).tolist()
        best_list: list[int] = []
        for delta in deltas:
            counts: dict[str, int] = {}
            left = 0
            best = 0
            for right in range(len(times)):
                c_r = cps[right]
                counts[c_r] = counts.get(c_r, 0) + 1
                while times[right] - times[left] > delta:
                    c_l = cps[left]
                    counts[c_l] -= 1
                    if counts[c_l] == 0:
                        del counts[c_l]
                    left += 1
                if len(counts) > best:
                    best = len(counts)
            best_list.append(best)
        out[str(acc)] = best_list
    return out


def _chain_and_split_merge(
    txns: pd.DataFrame,
) -> tuple[dict[str, float], dict[str, float]]:
    """Compute 2-hop chain forwarding count and split-then-merge participation score."""
    chain_cnt: dict[str, float] = {}
    split_merge: dict[str, float] = {}
    if txns.empty:
        return chain_cnt, split_merge

    win_72h = pd.Timedelta(hours=72)
    inflows: dict[str, list[tuple[pd.Timestamp, str]]] = {}
    outflows: dict[str, list[tuple[pd.Timestamp, str]]] = {}

    for row in txns.sort_values("timestamp").itertuples(index=False):
        s, r, ts = str(row.sender_id), str(row.receiver_id), row.timestamp
        inflows.setdefault(r, []).append((ts, s))
        outflows.setdefault(s, []).append((ts, r))

    # 2-hop chain count: u -> acc -> v within 72h with u != v
    for acc, in_list in inflows.items():
        out_list = outflows.get(acc, [])
        if not out_list:
            continue
        cnt = 0
        for in_ts, u in in_list:
            for out_ts, v in out_list:
                if out_ts >= in_ts and (out_ts - in_ts) <= win_72h and u != v:
                    cnt += 1
                    break
        if cnt > 0:
            chain_cnt[acc] = float(cnt)

    # Split-then-merge: acc splits to >=2 distinct intermediaries that each forward to a common sink within 72h
    for acc, out_list in outflows.items():
        if len(out_list) < 2:
            continue
        sink_hits: dict[str, set[str]] = {}
        for out_ts, mid in out_list:
            for mid_out_ts, sink in outflows.get(mid, []):
                if mid_out_ts >= out_ts and (mid_out_ts - out_ts) <= win_72h and sink != acc:
                    sink_hits.setdefault(sink, set()).add(mid)
        best_merge = max((len(mids) for mids in sink_hits.values()), default=0)
        if best_merge >= 2:
            split_merge[acc] = float(best_merge)
            for mids in sink_hits.values():
                if len(mids) >= 2:
                    for mid in mids:
                        split_merge[mid] = max(split_merge.get(mid, 0.0), float(len(mids)))

    return chain_cnt, split_merge


def build_features(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp] = None
) -> pd.DataFrame:
    """Build numeric feature DataFrame indexed by ``account_id`` using only data <= ``as_of``."""
    accounts = frames["accounts"]
    txns, acc_dev, ref_time = _filter_as_of(frames, as_of)

    acc_ids = accounts["account_id"].astype(str).tolist()
    feat = pd.DataFrame(index=pd.Index(acc_ids, name="account_id"))

    for col in FEATURE_COLUMNS:
        feat[col] = 0.0
    feat["median_dwell_minutes"] = DEFAULT_NO_DWELL_MINUTES

    opened = accounts.set_index("account_id")["opened_at"]
    age_days = ((ref_time - opened).dt.total_seconds() / 86400.0).clip(lower=0.0)
    feat.loc[age_days.index.astype(str), "account_age_days"] = age_days.to_numpy(dtype=np.float64)

    htypes = accounts.set_index("account_id")["holder_type"].astype(str)
    feat["is_merchant"] = (htypes.reindex(feat.index) == "merchant").astype(np.float64)
    feat["is_payroll"] = (htypes.reindex(feat.index) == "payroll").astype(np.float64)
    feat["is_external"] = (htypes.reindex(feat.index) == "external").astype(np.float64)

    dev_to_accs: dict[str, set[str]] = {}
    acc_to_devs: dict[str, set[str]] = {}
    for row in acc_dev.itertuples(index=False):
        a, d = str(row.account_id), str(row.device_id)
        dev_to_accs.setdefault(d, set()).add(a)
        acc_to_devs.setdefault(a, set()).add(d)

    if not txns.empty:
        valid_dev = txns[txns["device_id"].notna() & (txns["device_id"].astype(str) != "")]
        for row in valid_dev.itertuples(index=False):
            a, d = str(row.sender_id), str(row.device_id)
            dev_to_accs.setdefault(d, set()).add(a)
            acc_to_devs.setdefault(a, set()).add(d)

    for a, devs in acc_to_devs.items():
        if a in feat.index:
            feat.at[a, "max_device_accounts"] = float(max(len(dev_to_accs[d]) for d in devs))

    if txns.empty:
        return feat[FEATURE_COLUMNS]

    in_grp = txns.groupby("receiver_id", sort=False)
    feat.loc[in_grp["amount"].sum().index.astype(str), "in_total"] = in_grp["amount"].sum().to_numpy(dtype=np.float64)
    feat.loc[in_grp["txn_id"].count().index.astype(str), "in_count"] = in_grp["txn_id"].count().to_numpy(dtype=np.float64)
    feat.loc[in_grp["sender_id"].nunique().index.astype(str), "unique_senders"] = in_grp["sender_id"].nunique().to_numpy(dtype=np.float64)

    out_grp = txns.groupby("sender_id", sort=False)
    feat.loc[out_grp["amount"].sum().index.astype(str), "out_total"] = out_grp["amount"].sum().to_numpy(dtype=np.float64)
    feat.loc[out_grp["txn_id"].count().index.astype(str), "out_count"] = out_grp["txn_id"].count().to_numpy(dtype=np.float64)
    feat.loc[out_grp["receiver_id"].nunique().index.astype(str), "unique_receivers"] = out_grp["receiver_id"].nunique().to_numpy(dtype=np.float64)

    cp_sets: dict[str, set[str]] = {}
    for row in txns.itertuples(index=False):
        s, r = str(row.sender_id), str(row.receiver_id)
        cp_sets.setdefault(s, set()).add(r)
        cp_sets.setdefault(r, set()).add(s)
    for a, cps in cp_sets.items():
        if a in feat.index:
            feat.at[a, "unique_counterparties"] = float(len(cps))

    feat["out_in_ratio"] = feat["out_total"] / np.maximum(feat["in_total"], 1.0)

    dwell_map, pt10, pt1h, pt24h, pt72h = _fifo_dwell_and_passthrough(txns)
    for a, val in dwell_map.items():
        if a in feat.index:
            feat.at[a, "median_dwell_minutes"] = val
    for col, mp in (
        ("pass_through_share", pt10),
        ("pass_through_1h", pt1h),
        ("pass_through_24h", pt24h),
        ("pass_through_72h", pt72h),
    ):
        for a, val in mp.items():
            if a in feat.index:
                feat.at[a, col] = val

    fan_out_map = _max_distinct_in_windows(txns, "sender_id", "receiver_id", (10, 60, 1440, 4320))
    for a, vals in fan_out_map.items():
        if a in feat.index:
            feat.at[a, "max_fan_out_10m"] = float(vals[0])
            feat.at[a, "max_fan_out_1h"] = float(vals[1])
            feat.at[a, "max_fan_out_24h"] = float(vals[2])
            feat.at[a, "max_fan_out_72h"] = float(vals[3])

    fan_in_map = _max_distinct_in_windows(txns, "receiver_id", "sender_id", (10, 60, 1440, 4320))
    for a, vals in fan_in_map.items():
        if a in feat.index:
            feat.at[a, "max_fan_in_10m"] = float(vals[0])
            feat.at[a, "max_fan_in_1h"] = float(vals[1])
            feat.at[a, "max_fan_in_24h"] = float(vals[2])
            feat.at[a, "max_fan_in_72h"] = float(vals[3])

    chain_map, sm_map = _chain_and_split_merge(txns)
    for a, val in chain_map.items():
        if a in feat.index:
            feat.at[a, "chain_2hop_count"] = val
    for a, val in sm_map.items():
        if a in feat.index:
            feat.at[a, "split_merge_score"] = val

    shift_scores = compute_shift_scores(frames, as_of=ref_time)
    for a, (score, _) in shift_scores.items():
        if a in feat.index:
            feat.at[a, "shift_score"] = score

    return feat[FEATURE_COLUMNS]
