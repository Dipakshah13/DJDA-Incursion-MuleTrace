"""Tests for Phase 4 accounts, transactions, alerts, and metrics endpoints."""

from pathlib import Path

from app.database.models import Account, Alert, Evidence


def _ingest_sample_data(client) -> None:
    """Helper to load the synthetic CSV into the test database."""
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"
    with sample_csv.open("rb") as fh:
        res = client.post(
            "/api/v1/data/ingest",
            files={"file": ("synthetic_transactions.csv", fh, "text/csv")},
        )
    assert res.status_code == 200


def test_accounts_list_filter_and_detail(test_client) -> None:
    """Accounts endpoint should list ingested accounts, support search, and return 404 on unknown ID."""
    client, _ = test_client
    _ingest_sample_data(client)

    list_res = client.get("/api/v1/accounts?limit=5&offset=0")
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["total"] == 15
    assert len(body["items"]) == 5

    search_res = client.get("/api/v1/accounts?search=SYNTH_ACC_002")
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1

    detail_res = client.get("/api/v1/accounts/SYNTH_ACC_002")
    assert detail_res.status_code == 200
    assert detail_res.json()["account_id"] == "SYNTH_ACC_002"

    missing_res = client.get("/api/v1/accounts/DOES_NOT_EXIST")
    assert missing_res.status_code == 404


def test_transactions_list_filter_and_detail(test_client) -> None:
    """Transactions endpoint should support account filtering, pagination, and 404 handling."""
    client, _ = test_client
    _ingest_sample_data(client)

    list_res = client.get("/api/v1/transactions?account_id=SYNTH_ACC_002")
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["total"] == 5
    for item in body["items"]:
        assert "SYNTH_ACC_002" in (item["sender_account"], item["receiver_account"])

    detail_res = client.get("/api/v1/transactions/SYNTH_TX_001")
    assert detail_res.status_code == 200
    assert detail_res.json()["amount"] == 48500.0

    missing_res = client.get("/api/v1/transactions/TX_UNKNOWN")
    assert missing_res.status_code == 404


def test_alerts_and_metrics_endpoints(test_client) -> None:
    """Alerts and metrics endpoints should reflect stored alerts, flagged accounts, and transactions."""
    client, TestingSession = test_client
    _ingest_sample_data(client)

    with TestingSession() as db:
        acc = db.get(Account, "SYNTH_ACC_002")
        assert acc is not None
        acc.is_flagged = True
        acc.risk_score = 91.0
        acc.risk_level = "HIGH"

        alert = Alert(
            alert_id="ALT_TEST_001",
            account_id="SYNTH_ACC_002",
            risk_score=91.0,
            risk_level="HIGH",
            signals=["Rapid fan-in and fan-out"],
            model_version="v1",
        )
        ev = Evidence(
            evidence_id="EV_TEST_001",
            alert_id="ALT_TEST_001",
            evidence_type="TRANSACTION_PATTERN",
            related_transaction_ids=["SYNTH_TX_001", "SYNTH_TX_002"],
            description="Multiple rapid inflows and outflows.",
        )
        db.add_all([alert, ev])
        db.commit()

    alerts_res = client.get("/api/v1/alerts?risk_level=HIGH")
    assert alerts_res.status_code == 200
    alerts_body = alerts_res.json()
    assert alerts_body["total"] == 1
    assert alerts_body["items"][0]["evidence_ids"] == ["EV_TEST_001"]

    alert_detail = client.get("/api/v1/alerts/ALT_TEST_001")
    assert alert_detail.status_code == 200
    assert alert_detail.json()["risk_score"] == 91.0

    missing_alert = client.get("/api/v1/alerts/NO_SUCH_ALERT")
    assert missing_alert.status_code == 404

    metrics_res = client.get("/api/v1/metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["total_accounts"] == 15
    assert metrics["total_transactions"] == 15
    assert metrics["flagged_accounts"] == 1
    assert metrics["total_alerts"] == 1
    assert metrics["high_risk_alerts"] == 1
    assert metrics["total_transaction_volume"] > 0

