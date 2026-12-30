"""Tests for detection.features (Step 4: per-account feature engineering)."""

from pathlib import Path

import pandas as pd

from detection.features import FEATURE_COLUMNS, build_features
from detection.load import load_data

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_build_features_demo_values_and_no_leakage_columns():
    frames = load_data(FIXTURES_DIR)
    feat = build_features(frames)

    assert list(feat.columns) == FEATURE_COLUMNS
    assert len(feat) == 6
    assert not feat.isna().any().any()

    # Never include PII or label columns as features
    forbidden = {"is_mule", "ring_id", "role", "holder_name", "account_number", "account_id"}
    assert forbidden.isdisjoint(set(feat.columns))

    # ACC0002 received 100,000 and sent 100,000 within 3-4 minutes
    assert feat.loc["ACC0002", "in_total"] == 100_000
    assert feat.loc["ACC0002", "out_total"] == 100_000
    assert feat.loc["ACC0002", "pass_through_share"] == 1.0
    assert 3.0 <= feat.loc["ACC0002", "median_dwell_minutes"] <= 4.0

    # ACC0003 and ACC0004 share DEV0002
    assert feat.loc["ACC0003", "max_device_accounts"] == 2.0


def test_build_features_respects_as_of():
    frames = load_data(FIXTURES_DIR)
    # At 10:01 only TXN000001 (ACC0001 -> ACC0002) has happened
    feat_early = build_features(frames, as_of=pd.Timestamp("2026-12-01T10:01:00+05:30"))
    assert feat_early.loc["ACC0002", "in_total"] == 100_000
    assert feat_early.loc["ACC0002", "out_total"] == 0
    assert feat_early.loc["ACC0002", "pass_through_share"] == 0.0
