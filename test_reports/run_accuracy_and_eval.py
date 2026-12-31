"""Run current model on detection/tests/fixtures/accuracy/ and run evaluate() on data/generated."""

from __future__ import annotations

import json
from pathlib import Path

from detection import evaluate, load_data, run_detection
from detection.anomaly import score_anomalies
from detection.config import ARTIFACTS_DIR
from detection.features import build_features
from detection.model import MuleModelBundle
from detection.rules import run_rules
from detection.scoring import compute_completeness, score_accounts


def main() -> None:
    frames = load_data(Path("detection/tests/fixtures/accuracy"))
    out = run_detection(frames)
    alerted = {a["account_id"] for a in out["alerts"]}
    reviewed = {a["account_id"] for a in out.get("review", [])}

    # Get per-account confidence & rules_fired for every account
    features = build_features(frames)
    rule_hits = run_rules(frames)
    bundle = MuleModelBundle.load(ARTIFACTS_DIR)
    probs = bundle.predict_proba(features) if bundle is not None else None
    outliers = score_anomalies(features)
    scored = score_accounts(
        account_ids=list(out["scores"].keys()),
        rule_hits=rule_hits,
        outlier_scores=outliers,
        probabilities=probs,
        completeness_map=compute_completeness(frames),
    )

    lines = [
        "# Accuracy Fixtures Results (Current Model)",
        "",
        "| account_id | risk | confidence | rules_fired | alerted | review |",
        "|---|---:|---:|---|---|---|",
    ]
    for aid in sorted(out["scores"]):
        risk = out["scores"][aid]
        sc = scored[aid]
        rules = ",".join(r.code for r in rule_hits.get(aid, [])) or "-"
        al = "yes" if aid in alerted else "no"
        rv = "yes" if aid in reviewed else "no"
        lines.append(f"| {aid} | {risk} | {sc.confidence} | {rules} | {al} | {rv} |")

    Path("test_reports/accuracy_after.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    ev = evaluate(load_data(Path("data/generated")))
    print("\n--- EVALUATE() ---")
    print(json.dumps(ev, indent=2))


if __name__ == "__main__":
    main()
