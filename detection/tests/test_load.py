"""Tests for detection.load (Step 1: load and validate)."""

from pathlib import Path

import pandas as pd
import pytest

from detection.load import DataValidationError, load_data, validate_frames

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_load_demo_fixtures_succeeds():
    frames = load_data(FIXTURES_DIR)
    assert set(frames.keys()) == {
        "accounts",
        "devices",
        "account_devices",
        "beneficiaries",
        "transactions",
        "complaints",
        "labels",
    }
    assert len(frames["accounts"]) == 6
    assert len(frames["transactions"]) == 5
    assert frames["transactions"]["amount"].dtype == "int64"
    assert pd.api.types.is_datetime64_any_dtype(frames["transactions"]["timestamp"])


def test_reject_duplicate_txn_id():
    frames = load_data(FIXTURES_DIR)
    frames["transactions"] = pd.concat(
        [frames["transactions"], frames["transactions"].iloc[[0]]],
        ignore_index=True,
    )
    with pytest.raises(DataValidationError, match="duplicate transaction ID"):
        validate_frames(frames)


@pytest.mark.parametrize("bad_amount", [0, -500])
def test_reject_non_positive_amount(bad_amount):
    frames = load_data(FIXTURES_DIR)
    frames["transactions"].loc[0, "amount"] = bad_amount
    with pytest.raises(DataValidationError, match="amount <= 0"):
        validate_frames(frames)


def test_reject_unknown_account_in_transactions():
    frames = load_data(FIXTURES_DIR)
    frames["transactions"].loc[0, "receiver_id"] = "ACC9999"
    with pytest.raises(DataValidationError, match="unknown receiver account"):
        validate_frames(frames)


def test_reject_bad_timestamp():
    frames = load_data(FIXTURES_DIR)
    raw = {k: v.copy() for k, v in frames.items()}
    raw["transactions"]["timestamp"] = raw["transactions"]["timestamp"].astype(str)
    raw["transactions"].loc[0, "timestamp"] = "not-a-date"
    with pytest.raises(DataValidationError, match="invalid timestamp"):
        validate_frames(raw)


def test_allows_missing_device_id_in_transactions():
    frames = load_data(FIXTURES_DIR)
    frames["transactions"].loc[0, "device_id"] = None
    validated = validate_frames(frames)
    assert pd.isna(validated["transactions"].loc[0, "device_id"])
