"""Tests for data.generate (Step 3: synthetic dataset generator)."""

from detection.load import load_data


def test_generate_dataset_validates_and_has_expected_scale(tmp_path):
    from data.generate import generate_dataset

    counts = generate_dataset(output_dir=tmp_path, seed=42)
    assert counts["accounts"] == 2000
    assert counts["transactions"] > 5000

    frames = load_data(tmp_path)
    labels = frames["labels"]
    mules = labels[labels["is_mule"] == "1"]
    assert len(mules) >= 120
    assert mules["ring_id"].nunique() == 30
    # Missing device IDs should exist in transactions
    assert frames["transactions"]["device_id"].isna().any()
    # Sleepers should exist
    assert (labels["role"] == "sleeper").any()
