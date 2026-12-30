"""Tests for detection.evaluate (Step 10: rules vs. model evaluation)."""

from pathlib import Path

from detection import evaluate, load_data


def test_evaluate_contract_and_model_beats_rules_on_test_split():
    frames = load_data(Path("data/generated"))
    res = evaluate(frames)

    expected_keys = {"precision", "recall", "f1", "false_alert_rate", "latency_ms"}
    assert set(res.keys()) == {"rules", "model"}
    assert set(res["rules"].keys()) == expected_keys
    assert set(res["model"].keys()) == expected_keys

    for section in ("rules", "model"):
        assert 0.0 <= res[section]["precision"] <= 1.0
        assert 0.0 <= res[section]["recall"] <= 1.0
        assert 0.0 <= res[section]["f1"] <= 1.0
        assert 0.0 <= res[section]["false_alert_rate"] <= 1.0
        assert res[section]["latency_ms"] > 0.0

    # Model should have higher F1 and lower false-alert rate than raw rules alone
    assert res["model"]["f1"] >= res["rules"]["f1"]
    assert res["model"]["false_alert_rate"] <= res["rules"]["false_alert_rate"]
