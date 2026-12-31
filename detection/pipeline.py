"""End-to-end MuleTrace detection pipeline (run_detection)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import pandas as pd

from detection.anomaly import score_anomalies
from detection.config import ALERT_RISK_THRESHOLD, ARTIFACTS_DIR, REVIEW_RISK_THRESHOLD
from detection.features import build_features
from detection.innocent import check_innocent
from detection.model import MuleModelBundle
from detection.rings import detect_rings_and_watchlist
from detection.rules import _filter_as_of, run_rules
from detection.scoring import compute_completeness, score_accounts


def run_detection(
    frames: dict[str, pd.DataFrame],
    as_of: Optional[pd.Timestamp] = None,
    artifacts_dir: Optional[Path | str] = ARTIFACTS_DIR,
) -> dict[str, Any]:
    """Run the full MuleTrace detection pipeline up to ``as_of``.

    Returns a dictionary matching Master Section 7:
    ``{"scores", "alerts", "evidence", "rings", "watchlist"}``.
    """
    txns, _, ref_time = _filter_as_of(frames, as_of)
    accounts = frames["accounts"]
    account_ids = accounts["account_id"].astype(str).tolist()

    # 1. Rules
    rule_hits = run_rules(frames, as_of=ref_time)

    # 2. Features & Isolation Forest
    features = build_features(frames, as_of=ref_time)
    outlier_scores = score_anomalies(features)

    # 3. Calibrated XGBoost + SHAP (or fallback if no model file)
    bundle = MuleModelBundle.load(artifacts_dir) if artifacts_dir is not None else None
    probabilities = bundle.predict_proba(features) if bundle is not None else None
    shap_signals = bundle.explain_top3(features) if bundle is not None else {}

    # 4. Scoring & confidence
    completeness = compute_completeness(frames, as_of=ref_time)
    scored = score_accounts(
        account_ids=account_ids,
        rule_hits=rule_hits,
        outlier_scores=outlier_scores,
        probabilities=probabilities,
        completeness_map=completeness,
    )

    scores_out = {aid: s.risk for aid, s in scored.items()}

    # Accounts with zero transactions up to as_of cannot have transaction-based mule alerts
    active_ids = {
        aid
        for aid in account_ids
        if aid in features.index
        and (features.at[aid, "in_count"] + features.at[aid, "out_count"]) > 0
    }
    for aid in account_ids:
        if aid not in active_ids:
            scores_out[aid] = min(scores_out[aid], 20)

    # 5. Select alerted (risk >= 50) and review-tier (30 <= risk < 50) active accounts
    alerted_ids = {
        aid for aid in active_ids if scores_out[aid] >= ALERT_RISK_THRESHOLD
    }
    review_ids = {
        aid
        for aid in active_ids
        if REVIEW_RISK_THRESHOLD <= scores_out[aid] < ALERT_RISK_THRESHOLD
    }

    # 6. Ring DNA & Sleeper Watchlist
    rings, watchlist, acc_to_ring = detect_rings_and_watchlist(
        frames, alerted_accounts=alerted_ids, as_of=ref_time
    )

    # 7. Innocent counter-checks for alerted accounts
    innocent_hits = check_innocent(
        frames, account_ids=sorted(alerted_ids), as_of=ref_time, features=features
    )

    # 8. Build alerts & evidence lists
    # Compute money_at_stake per account (incoming volume up to as_of)
    in_vol_map: dict[str, int] = {}
    missing_dev_accs: set[str] = set()
    if not txns.empty:
        in_sums = txns.groupby("receiver_id", sort=False)["amount"].sum()
        in_vol_map = {str(k): int(v) for k, v in in_sums.items()}
        no_dev = txns[txns["device_id"].isna() | (txns["device_id"].astype(str) == "")]
        missing_dev_accs = set(no_dev["sender_id"].astype(str)) | set(no_dev["receiver_id"].astype(str))

    alerts: list[dict[str, Any]] = []
    for aid in alerted_ids:
        s = scored[aid]
        hits = rule_hits.get(aid, [])
        money_at_stake = in_vol_map.get(aid, int(features.at[aid, "out_total"]) if aid in features.index else 0)
        if hits:
            top_codes = ", ".join(h.code for h in hits[:2])
            headline = f"Potential risk: triggered {top_codes} (risk {s.risk}/100)"
        else:
            headline = f"Potential risk: anomalous account behavior (risk {s.risk}/100)"
        if s.provisional:
            headline += " [provisional]"

        alerts.append(
            {
                "alert_id": f"ALT_{aid}",
                "account_id": aid,
                "ring_id": acc_to_ring.get(aid, ""),
                "risk": s.risk,
                "confidence": s.confidence,
                "money_at_stake": money_at_stake,
                "headline": headline,
                "status": "open",
                "provisional": s.provisional,
                "shap_signals": shap_signals.get(aid, []),
            }
        )

    # Priority queue ordering: highest risk first, then money at stake
    alerts.sort(key=lambda a: (-a["risk"], -a["money_at_stake"], a["account_id"]))

    evidence: list[dict[str, Any]] = []
    ev_idx = 1
    for alert in alerts:
        aid = alert["account_id"]
        alt_id = alert["alert_id"]

        for h in rule_hits.get(aid, []):
            evidence.append(
                {
                    "evidence_id": f"EV{ev_idx:04d}",
                    "alert_id": alt_id,
                    "kind": "reason",
                    "code": h.code,
                    "text": h.text,
                    "txn_ids": h.txn_ids,
                    "device_ids": h.device_ids,
                }
            )
            ev_idx += 1

        for inh in innocent_hits.get(aid, []):
            evidence.append(
                {
                    "evidence_id": f"EV{ev_idx:04d}",
                    "alert_id": alt_id,
                    "kind": "innocent",
                    "code": inh.code,
                    "text": inh.text,
                    "txn_ids": inh.txn_ids,
                    "device_ids": [],
                }
            )
            ev_idx += 1

        if aid in missing_dev_accs:
            evidence.append(
                {
                    "evidence_id": f"EV{ev_idx:04d}",
                    "alert_id": alt_id,
                    "kind": "gap",
                    "code": "MISSING_DEVICE_TELEMETRY",
                    "text": "Some transactions for this account lack device_id telemetry.",
                    "txn_ids": [],
                    "device_ids": [],
                }
            )
            ev_idx += 1

    review_list = sorted(
        [
            {
                "account_id": aid,
                "risk": scores_out[aid],
                "confidence": scored[aid].confidence,
                "status": "review",
            }
            for aid in review_ids
        ],
        key=lambda r: (-r["risk"], r["account_id"]),
    )

    return {
        "scores": scores_out,
        "alerts": alerts,
        "review": review_list,
        "evidence": evidence,
        "rings": rings,
        "watchlist": watchlist,
    }
