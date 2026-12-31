"""Tests for Phase 5 ML integration, detection service, and error handling."""

from pathlib import Path

from app.database.models import Account, Alert, Evidence
from app.services.detection_service import run_detection
from app.services.ml_adapter import ExternalMLAdapter, MLIntegrationError


def _ingest_sample_data(client) -> None:
    """Load the synthetic CSV into the test database."""
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"
    with sample_csv.open("rb") as fh:
        res = client.post(
            "/api/v1/data/ingest",
            files={"file": ("synthetic_transactions.csv", fh, "text/csv")},
        )
    assert res.status_code == 200


def test_detection_run_stores_predictions_and_alerts(test_client) -> None:
    """Running detection with the mock adapter should evaluate accounts and persist alerts."""
    client, TestingSession = test_client
    _ingest_sample_data(client)

    res = client.post("/api/v1/detection/run", json={"account_id": "SYNTH_ACC_002"})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    assert body["accounts_evaluated"] == 1
    assert body["alerts_created"] == 1
    assert body["results"][0]["account_id"] == "SYNTH_ACC_002"
    assert body["results"][0]["is_mock"] is False
    assert 0.0 <= body["results"][0]["confidence"] <= 100.0

    with TestingSession() as db:
        acc = db.get(Account, "SYNTH_ACC_002")
        assert acc is not None
        assert acc.is_flagged is True
        assert db.query(Alert).count() == 1
        assert db.query(Evidence).count() == 1

    results_res = client.get("/api/v1/detection/results")
    assert results_res.status_code == 200
    assert results_res.json()["total"] == 1


def test_detection_handles_invalid_ml_response(test_client) -> None:
    """An invalid ML output payload should return HTTP 502 without crashing."""
    client, TestingSession = test_client
    _ingest_sample_data(client)

    class BrokenSchemaAdapter:
        def predict(self, _payload):
            return {"account_id": "SYNTH_ACC_002", "risk_score": "not-a-number"}

    with TestingSession() as db:
        import pytest
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            run_detection(db=db, account_id="SYNTH_ACC_002", adapter=BrokenSchemaAdapter())
        assert exc_info.value.status_code == 502


def test_detection_handles_unavailable_ml_module(test_client) -> None:
    """Missing external ML module should raise HTTP 503 cleanly."""
    client, TestingSession = test_client
    _ingest_sample_data(client)

    with TestingSession() as db:
        import pytest
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            run_detection(db=db, account_id="SYNTH_ACC_002", adapter=ExternalMLAdapter())
        assert exc_info.value.status_code == 503

