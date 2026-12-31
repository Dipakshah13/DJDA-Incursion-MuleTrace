"""Tests for Beat the System (sandbox) and Case Autopilot (summary)."""

from pathlib import Path
import pytest

from app.database.models import Transaction
from app.services.summary import generate_case_summary


def test_sandbox_simulate_in_memory_leaves_db_unchanged(test_client) -> None:
    client, TestingSession = test_client
    with TestingSession() as db:
        before_count = db.query(Transaction).count()

    res = client.post(
        "/api/v1/sandbox/simulate",
        json={
            "amount": 100000,
            "splits": 3,
            "hops": 2,
            "delay_minutes": 4,
            "shared_device": True,
            "cashout_percent": 20,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert 79990 <= body["recoverable"] <= 80010
    assert len(body["nodes"]) > 0
    assert len(body["edges"]) > 0

    with TestingSession() as db:
        assert db.query(Transaction).count() == before_count


def test_case_summary_template_and_rejects_invented_ids(test_client, monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    client, TestingSession = test_client
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"
    with sample_csv.open("rb") as fh:
        assert client.post("/api/v1/data/ingest", files={"file": ("s.csv", fh, "text/csv")}).status_code == 200
    assert client.post("/api/v1/detection/run", json={}).status_code == 200

    alerts = client.get("/api/v1/alerts").json()["items"]
    aid = alerts[0]["alert_id"]

    res = client.post(f"/api/v1/cases/{aid}/summary")
    assert res.status_code == 200
    assert res.json()["source"] == "template"
    assert len(res.json()["sentences"]) >= 1

    # Invented ID must be rejected
    with TestingSession() as db:
        with pytest.raises(ValueError, match="unknown ID"):
            generate_case_summary(
                db,
                alert_id=aid,
                llm_override=lambda _p: [{"text": "Fake claim", "ids": ["INVENTED_ID_999"]}],
            )
