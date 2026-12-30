"""Risk and confidence scoring for MuleTrace."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd

from detection.config import FALLBACK_ANOMALY_WEIGHT, FALLBACK_RULE_WEIGHT
from detection.rules import ALL_RULE_CODES, RuleHit, _filter_as_of

N_RULES = len(ALL_RULE_CODES)


@dataclass
class AccountScore:
    """Computed risk, confidence, and provisional status for an account."""

    account_id: str
    risk: int
    confidence: float
    provisional: bool
    rules_share: float
    outlier: float
    probability: Optional[float]


def compute_completeness(
    frames: dict[str, pd.DataFrame], as_of: Optional[pd.Timestamp] = None
) -> dict[str, float]:
    """Compute per-account data completeness in [0, 1] based on transaction & device telemetry."""
    accounts = frames["accounts"]
    txns, _, _ = _filter_as_of(frames, as_of)

    acc_txns: dict[str, list[bool]] = {}
    if not txns.empty:
        has_dev = txns["device_id"].notna() & (txns["device_id"].astype(str) != "")
        for row, dev_ok in zip(txns.itertuples(index=False), has_dev):
            acc_txns.setdefault(str(row.sender_id), []).append(bool(dev_ok))
            acc_txns.setdefault(str(row.receiver_id), []).append(bool(dev_ok))

    out: dict[str, float] = {}
    for aid in accounts["account_id"].astype(str):
        flags = acc_txns.get(aid)
        if not flags:
            out[aid] = 0.5
        else:
            dev_ratio = sum(flags) / len(flags)
            out[aid] = float(0.7 + 0.3 * dev_ratio)
    return out


def score_accounts(
    account_ids: list[str],
    rule_hits: dict[str, list[RuleHit]],
    outlier_scores: dict[str, float],
    probabilities: Optional[dict[str, float]],
    completeness_map: Optional[dict[str, float]] = None,
) -> dict[str, AccountScore]:
    """Compute risk (0-100) and signal-agreement confidence (0-1) per account."""
    results: dict[str, AccountScore] = {}
    provisional = probabilities is None

    for aid in account_ids:
        hits = rule_hits.get(aid, [])
        distinct_codes = {h.code for h in hits}
        rules_share = len(distinct_codes) / float(N_RULES)
        outlier = float(np.clip(outlier_scores.get(aid, 0.0), 0.0, 1.0))
        comp = float(np.clip((completeness_map or {}).get(aid, 1.0), 0.0, 1.0))

        if probabilities is not None and aid in probabilities:
            prob = float(np.clip(probabilities[aid], 0.0, 1.0))
            risk = int(np.clip(round(100.0 * prob), 0, 100))
            signals = [rules_share, outlier, prob]
        else:
            prob = None
            raw = FALLBACK_RULE_WEIGHT * rules_share + FALLBACK_ANOMALY_WEIGHT * outlier
            risk = int(np.clip(round(100.0 * raw), 0, 100))
            signals = [rules_share, outlier]

        pstd = float(np.std(signals, ddof=0))
        confidence = float(np.clip(comp * (1.0 - pstd / 0.5), 0.0, 1.0))
        results[aid] = AccountScore(
            account_id=aid,
            risk=risk,
            confidence=round(confidence, 4),
            provisional=provisional,
            rules_share=round(rules_share, 4),
            outlier=round(outlier, 4),
            probability=round(prob, 4) if prob is not None else None,
        )

    return results
