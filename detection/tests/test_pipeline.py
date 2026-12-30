"""Tests for detection.pipeline (Step 9: run_detection contract & end-to-end)."""

from pathlib import Path

import pandas as pd

from detection import load_data, run_detection

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_pipeline_contract_on_demo_with_and_without_model(tmp_path):
    frames = load_data(FIXTURES_DIR)

    # With trained model
    out = run_detection(frames)
    assert {"scores", "alerts", "evidence", "rings", "watchlist"}.issubset(out.keys())
    assert set(out["scores"].keys()) == set(frames["accounts"]["account_id"])
    assert any(a["account_id"] == "ACC0002" for a in out["alerts"])
    assert all("guilty" not in a["headline"].lower() for a in out["alerts"])
    assert all("fraudster" not in a["headline"].lower() for a in out["alerts"])

    # Fallback mode (empty artifacts_dir -> no model file)
    out_fb = run_detection(frames, artifacts_dir=tmp_path)
    assert set(out_fb["scores"].keys()) == set(frames["accounts"]["account_id"])
    if out_fb["alerts"]:
        assert all(a["provisional"] is True for a in out_fb["alerts"])


def test_pipeline_as_of_and_busy_merchant_not_alerted():
    frames = load_data(Path("data/generated"))
    out = run_detection(frames)

    alerted_accs = {a["account_id"] for a in out["alerts"]}
    merchants = set(
        frames["accounts"]
        .loc[frames["accounts"]["holder_type"] == "merchant", "account_id"]
        .astype(str)
    )
    # Busy merchants should not be alerted
    assert len(alerted_accs & merchants) == 0

    # Early as_of should not alert future rings
    early_ts = pd.Timestamp("2026-11-01T00:05:00+05:30")
    out_early = run_detection(frames, as_of=early_ts)
    assert len(out_early["alerts"]) < len(out["alerts"])
