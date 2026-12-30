"""Tests for detection.rings (Step 8: Ring DNA and Sleeper Watchlist)."""

from pathlib import Path

from detection.load import load_data
from detection.rings import detect_rings_and_watchlist

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_demo_ring_dna_and_watchlist():
    frames = load_data(FIXTURES_DIR)
    # Suppose ACC0002, ACC0003, ACC0004 are alerted; ACC0005 & ACC0006 are not
    alerted = {"ACC0002", "ACC0003", "ACC0004"}
    rings, watchlist, acc_to_ring = detect_rings_and_watchlist(frames, alerted)

    assert len(rings) == 1
    ring = rings[0]
    assert ring["ring_id"] == "RING001"
    assert ring["size"] == 3
    assert ring["shape"] == "fan_out"
    assert "DEV0002" in ring["shared_devices"]
    assert set(ring["members"]) == alerted
    assert acc_to_ring["ACC0002"] == "RING001"
    assert isinstance(watchlist, list)


def test_watchlist_catches_unalerted_sleeper_on_shared_device():
    frames = load_data(Path("data/generated"))
    labels = frames["labels"].set_index("account_id")
    mules = set(labels[labels["is_mule"] == "1"].index.astype(str))
    sleepers = set(labels[labels["role"] == "sleeper"].index.astype(str))

    rings, watchlist, _ = detect_rings_and_watchlist(frames, mules)
    assert len(rings) >= 20
    watch_ids = {w["account_id"] for w in watchlist}
    # At least some sleepers sharing a ring device must appear on the watchlist
    assert len(watch_ids & sleepers) > 0
