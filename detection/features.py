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
    "out_in_ratio",
    "account_age_days",
    "max_device_accounts",
    "shift_score",
    "is_merchant",
    "is_payroll",
    "is_external",
]

DEFAULT_NO_DWELL_MINUTES = 10_080.0  # 7 days for accounts without matched outflows


def _fifo_dwell_and_passthrough(
    txns: pd.DataFrame,
) -> tuple[dict[str, float], dict[str, float]]:
    """Compute per-account median FIFO dwell time (minutes) and 10-min pass-through share."""
    median_dwell: dict[str, float] = {}
    pt_share: dict[str, float] = {}
    if txns.empty:
        return median_dwell, pt_share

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
            pt_share[acc_str] = 0.0
            continue

        queue: deque[list[object]] = deque()
        in_rows = [
            [row.timestamp, int(row.amount)]
            for row in in_grp.itertuples(index=False)
        ]
        in_idx = 0
        n_in = len(in_rows)
        dwell_minutes: list[float] = []
        fast_out_amount = 0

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
                    fast_out_amount += take

                if head[1] == 0:
                    queue.popleft()

        median_dwell[acc_str] = (
            float(np.median(dwell_minutes)) if dwell_minutes else DEFAULT_NO_DWELL_MINUTES
        )
        pt_share[acc_str] = (
            float(min(1.0, fast_out_amount / total_in)) if total_in > 0 else 0.0
        )

    return median_dwell, pt_share


def build_features(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp] = None
) -> pd.DataFrame:
    """Build numeric feature DataFrame indexed by ``account_id`` using only data <= ``as_of``."""
    accounts = frames["accounts"]
    txns, acc_dev, ref_time = _filter_as_of(frames, as_of)

    acc_ids = accounts["account_id"].astype(str).tolist()
    feat = pd.DataFrame(index=pd.Index(acc_ids, name="account_id"))

    # Initialize numeric columns
    for col in FEATURE_COLUMNS:
        feat[col] = 0.0
    feat["median_dwell_minutes"] = DEFAULT_NO_DWELL_MINUTES

    # Account age & holder_type flags
    opened = accounts.set_index("account_id")["opened_at"]
    age_days = ((ref_time - opened).dt.total_seconds() / 86400.0).clip(lower=0.0)
    feat.loc[age_days.index.astype(str), "account_age_days"] = age_days.to_numpy(dtype=np.float64)

    htypes = accounts.set_index("account_id")["holder_type"].astype(str)
    feat["is_merchant"] = (htypes.reindex(feat.index) == "merchant").astype(np.float64)
    feat["is_payroll"] = (htypes.reindex(feat.index) == "payroll").astype(np.float64)
    feat["is_external"] = (htypes.reindex(feat.index) == "external").astype(np.float64)

    # Device sharing up to as_of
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
            feat.at[a, "max_device_accounts"] = float(
                max(len(dev_to_accs[d]) for d in devs)
            )

    if txns.empty:
        return feat[FEATURE_COLUMNS]

    # Incoming aggregates
    in_grp = txns.groupby("receiver_id", sort=False)
    in_tot = in_grp["amount"].sum()
    in_cnt = in_grp["txn_id"].count()
    in_uniq = in_grp["sender_id"].nunique()

    feat.loc[in_tot.index.astype(str), "in_total"] = in_tot.to_numpy(dtype=np.float64)
    feat.loc[in_cnt.index.astype(str), "in_count"] = in_cnt.to_numpy(dtype=np.float64)
    feat.loc[in_uniq.index.astype(str), "unique_senders"] = in_uniq.to_numpy(dtype=np.float64)

    # Outgoing aggregates
    out_grp = txns.groupby("sender_id", sort=False)
    out_tot = out_grp["amount"].sum()
    out_cnt = out_grp["txn_id"].count()
    out_uniq = out_grp["receiver_id"].nunique()

    feat.loc[out_tot.index.astype(str), "out_total"] = out_tot.to_numpy(dtype=np.float64)
    feat.loc[out_cnt.index.astype(str), "out_count"] = out_cnt.to_numpy(dtype=np.float64)
    feat.loc[out_uniq.index.astype(str), "unique_receivers"] = out_uniq.to_numpy(dtype=np.float64)

    # Unique counterparties (union of senders and receivers)
    cp_sets: dict[str, set[str]] = {}
    for row in txns.itertuples(index=False):
        s, r = str(row.sender_id), str(row.receiver_id)
        cp_sets.setdefault(s, set()).add(r)
        cp_sets.setdefault(r, set()).add(s)
    for a, cps in cp_sets.items():
        if a in feat.index:
            feat.at[a, "unique_counterparties"] = float(len(cps))

    # Out/in ratio
    feat["out_in_ratio"] = feat["out_total"] / np.maximum(feat["in_total"], 1.0)

    # Dwell time & pass-through share
    dwell_map, pt_map = _fifo_dwell_and_passthrough(txns)
    for a, val in dwell_map.items():
        if a in feat.index:
            feat.at[a, "median_dwell_minutes"] = val
    for a, val in pt_map.items():
        if a in feat.index:
            feat.at[a, "pass_through_share"] = val

    # SHIFT score
    shift_scores = compute_shift_scores(frames, as_of=ref_time)
    for a, (score, _) in shift_scores.items():
        if a in feat.index:
            feat.at[a, "shift_score"] = score

    return feat[FEATURE_COLUMNS]
