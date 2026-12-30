"""Tests for detection.model (Step 6: XGBoost, calibration, SHAP, time splits)."""

from pathlib import Path

from detection.load import load_data
from detection.model import (
    MuleModelBundle,
    _assign_time_splits,
    train_model,
)
from detection.features import build_features


def test_time_splits_are_disjoint_and_have_rings_in_every_split():
    frames = load_data(Path("data/generated"))
    _, splits = _assign_time_splits(frames)
    labels = frames["labels"].set_index("account_id")["is_mule"].astype(int)

    s_train, s_cal, s_test = set(splits["train"]), set(splits["calibrate"]), set(splits["test"])
    assert s_train.isdisjoint(s_cal)
    assert s_train.isdisjoint(s_test)
    assert s_cal.isdisjoint(s_test)

    assert labels.loc[splits["train"]].sum() > 0
    assert labels.loc[splits["calibrate"]].sum() > 0
    assert labels.loc[splits["test"]].sum() > 0


def test_train_save_load_and_shap_top3(tmp_path):
    metrics = train_model(
        data_dir=Path("data/generated"),
        artifacts_dir=tmp_path,
        device_arg="auto",
        benchmark_both=False,
    )
    assert (tmp_path / "xgb_model.json").is_file()
    assert (tmp_path / "model_meta.json").is_file()
    assert (tmp_path / "metrics.json").is_file()
    assert metrics["test_metrics"]["f1"] > 0.5

    bundle = MuleModelBundle.load(tmp_path)
    assert bundle is not None

    frames = load_data(Path("detection/tests/fixtures"))
    feat = build_features(frames)
    probs = bundle.predict_proba(feat)
    assert set(probs.keys()) == set(feat.index)
    for p in probs.values():
        assert 0.0 <= p <= 1.0

    explanations = bundle.explain_top3(feat)
    assert len(explanations["ACC0002"]) == 3
    for sig in explanations["ACC0002"]:
        assert {"feature", "impact", "direction", "value"}.issubset(sig.keys())
