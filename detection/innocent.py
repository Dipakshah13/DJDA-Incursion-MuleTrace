"""Innocent counter-checks ('Could this be innocent?') for MuleTrace."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from detection.features import build_features
from detection.rules import _filter_as_of


@dataclass
class InnocentHit:
    """A single counter-check reason suggesting an account might be honest."""

    account_id: str
    code: str
    text: str
    txn_ids: list[str] = field(default_factory=list)


def check_innocent(
    frames: dict[str, pd.DataFrame],
    account_ids: Optional[list[str]] = None,
    as_of: Optional[pd.Timestamp] = None,
    features: Optional[pd.DataFrame] = None,
) -> dict[str, list[InnocentHit]]:
    """Run innocent counter-checks per account up to ``as_of``."""
    accounts = frames["accounts"]
    txns, _, ref_time = _filter_as_of(frames, as_of)
    feat = features if features is not None else build_features(frames, as_of=ref_time)

    target_ids = (
        [str(a) for a in account_ids]
        if account_ids is not None
        else accounts["account_id"].astype(str).tolist()
    )

    acc_meta = accounts.set_index("account_id")
    # Pre-group transactions per account
    acc_txns: dict[str, pd.DataFrame] = {}
    if not txns.empty:
        for col in ("sender_id", "receiver_id"):
            for acc, grp in txns.groupby(col, sort=False):
                k = str(acc)
                acc_txns[k] = grp if k not in acc_txns else pd.concat([acc_txns[k], grp])

    results: dict[str, list[InnocentHit]] = {}
    for aid in target_ids:
        hits: list[InnocentHit] = []
        if aid not in acc_meta.index:
            results[aid] = hits
            continue

        htype = str(acc_meta.at[aid, "holder_type"])
        age_days = float(feat.at[aid, "account_age_days"]) if aid in feat.index else 0.0
        dwell_min = float(feat.at[aid, "median_dwell_minutes"]) if aid in feat.index else 0.0
        in_tot = float(feat.at[aid, "in_total"]) if aid in feat.index else 0.0
        out_tot = float(feat.at[aid, "out_total"]) if aid in feat.index else 0.0

        # 1. Account over a year old
        if age_days >= 365.0:
            years = age_days / 365.25
            hits.append(
                InnocentHit(
                    account_id=aid,
                    code="ACCOUNT_OVER_1_YEAR",
                    text=f"Account has been open for {years:.1f} years ({int(age_days)} days).",
                )
            )

        # 2. Merchant or payroll account
        if htype in ("merchant", "payroll"):
            hits.append(
                InnocentHit(
                    account_id=aid,
                    code="MERCHANT_OR_PAYROLL",
                    text=f"Registered as a {htype} account, which naturally has high transaction volume.",
                )
            )

        # 3. Money stays for hours
        if in_tot > 0 and out_tot > 0 and dwell_min >= 120.0:
            hours = dwell_min / 60.0
            hits.append(
                InnocentHit(
                    account_id=aid,
                    code="MONEY_STAYS_HOURS",
                    text=f"Funds typically stay in the account for {hours:.1f} hours before leaving.",
                )
            )

        # 4 & 5. Transaction-history checks (repeat counterparties & steady volume)
        df_a = acc_txns.get(aid)
        if df_a is not None and not df_a.empty:
            df_a = df_a.drop_duplicates(subset=["txn_id"]).sort_values("timestamp")
            # Same counterparties across >=14 days / repeat cadence
            cp_series = df_a.apply(
                lambda r: str(r["receiver_id"]) if str(r["sender_id"]) == aid else str(r["sender_id"]),
                axis=1,
            )
            df_a = df_a.assign(_cp=cp_series)
            repeat_tids: list[str] = []
            repeat_cps = 0
            for _, cp_grp in df_a.groupby("_cp", sort=False):
                if len(cp_grp) >= 2:
                    span_days = (cp_grp["timestamp"].max() - cp_grp["timestamp"].min()).total_seconds() / 86400.0
                    if span_days >= 14.0:
                        repeat_cps += 1
                        repeat_tids.extend(cp_grp["txn_id"].astype(str).head(3).tolist())
            if repeat_cps >= 1:
                hits.append(
                    InnocentHit(
                        account_id=aid,
                        code="SAME_COUNTERPARTIES_MONTHLY",
                        text=f"Transacts repeatedly with {repeat_cps} established counterparty(ies) over >=14 days.",
                        txn_ids=repeat_tids[:5],
                    )
                )

            # Similar volume before (last 7d vs earlier 7d+ baseline)
            cutoff_7d = ref_time - pd.Timedelta(days=7)
            recent_df = df_a[df_a["timestamp"] > cutoff_7d]
            earlier_df = df_a[df_a["timestamp"] <= cutoff_7d]
            if not recent_df.empty and len(earlier_df) >= 3:
                early_span = max(
                    1.0,
                    (cutoff_7d - earlier_df["timestamp"].min()).total_seconds() / 86400.0,
                )
                early_daily = float(earlier_df["amount"].sum()) / early_span
                recent_daily = float(recent_df["amount"].sum()) / 7.0
                if early_daily > 0 and 0.5 <= (recent_daily / early_daily) <= 2.0:
                    hits.append(
                        InnocentHit(
                            account_id=aid,
                            code="SIMILAR_VOLUME_BEFORE",
                            text=(
                                f"Recent daily volume (₹{recent_daily:,.0f}) is consistent with "
                                f"earlier baseline (₹{early_daily:,.0f})."
                            ),
                        )
                    )

        results[aid] = hits

    return results
