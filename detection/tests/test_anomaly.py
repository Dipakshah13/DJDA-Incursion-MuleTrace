"""Tests for detection.anomaly (Step 5: Isolation Forest)."""

from pathlib import Path

from detection.anomaly import AnomalyDetector, score_anomalies
from detection.features import build_features
from detection.load import load_data

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_anomaly_scores_bounded_0_to_1_on_demo():
    frames = load_data(FIXTURES_DIR)
    feat = build_features(frames)
    scores = score_anomalies(feat)

    assert set(scores.keys()) == set(feat.index)
    for val in scores.values():
        assert 0.0 <= val <= 1.0


def test_anomaly_detector_flags_mules_higher_than_median_honest():
    frames = load_data(Path("data/generated"))
    feat = build_features(frames)
    labels = frames["labels"].set_index("account_id")

    det = AnomalyDetector()
    scores = det.fit(feat).score(feat)

    mule_ids = labels[labels["is_mule"] == "1"].index
    honest_ids = labels[labels["is_mule"] == "0"].index
    avg_mule = sum(scores[a] for a in mule_ids) / len(mule_ids)
    avg_honest = sum(scores[a] for a in honest_ids) / len(honest_ids)

    assert avg_mule > avg_honest
