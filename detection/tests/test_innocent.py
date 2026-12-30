"""Tests for detection.innocent (Step 8: innocent counter-checks)."""

from pathlib import Path

from detection.innocent import check_innocent
from detection.load import load_data

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_innocent_checks_fire_for_demo_merchant_and_old_victim():
    frames = load_data(FIXTURES_DIR)
    res = check_innocent(frames)

    merchant_codes = {h.code for h in res["ACC0005"]}
    assert "ACCOUNT_OVER_1_YEAR" in merchant_codes
    assert "MERCHANT_OR_PAYROLL" in merchant_codes

    victim_codes = {h.code for h in res["ACC0001"]}
    assert "ACCOUNT_OVER_1_YEAR" in victim_codes

    # New mule ACC0002 (opened 2026-11-01, fast pass-through) has no innocent doubts
    assert res["ACC0002"] == []
