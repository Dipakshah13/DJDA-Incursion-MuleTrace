"""End-to-end validation test covering the full 10-step MuleTrace India demo workflow."""

from pathlib import Path


def test_full_prototype_workflow(test_client) -> None:
    """Validate ingest -> accounts/txs -> detect -> alerts -> graph -> evidence -> metrics."""
    client, _ = test_client
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"

    # 1. Load synthetic transaction data
    with sample_csv.open("rb") as fh:
        ingest_res = client.post(
            "/api/v1/data/ingest",
            files={"file": ("synthetic_transactions.csv", fh, "text/csv")},
        )
    assert ingest_res.status_code == 200
    assert ingest_res.json()["valid_records"] == 15

    # 2. Retrieve accounts and transactions
    accounts_res = client.get("/api/v1/accounts")
    assert accounts_res.status_code == 200
    assert accounts_res.json()["total"] == 15

    txs_res = client.get("/api/v1/transactions")
    assert txs_res.status_code == 200
    assert txs_res.json()["total"] == 15

    # 3-5. Run detection across all accounts and store results
    detect_res = client.post("/api/v1/detection/run")
    assert detect_res.status_code == 200
    detect_body = detect_res.json()
    assert detect_body["accounts_evaluated"] == 15
    assert detect_body["alerts_created"] >= 1

    # 6. Retrieve alerts
    alerts_res = client.get("/api/v1/alerts")
    assert alerts_res.status_code == 200
    alerts_body = alerts_res.json()
    assert alerts_body["total"] == detect_body["alerts_created"]

    top_alert = alerts_body["items"][0]
    suspicious_account_id = top_alert["account_id"]
    alert_id = top_alert["alert_id"]

    # 7. Open suspicious account
    acc_res = client.get(f"/api/v1/accounts/{suspicious_account_id}")
    assert acc_res.status_code == 200
    assert acc_res.json()["is_flagged"] is True

    # 8-9. Retrieve Cytoscape transaction network
    graph_res = client.get(f"/api/v1/graph/{suspicious_account_id}")
    assert graph_res.status_code == 200
    graph_body = graph_res.json()
    assert len(graph_body["nodes"]) >= 2
    assert len(graph_body["edges"]) >= 1

    # 10. Retrieve investigation evidence
    ev_res = client.get(f"/api/v1/evidence/{alert_id}")
    assert ev_res.status_code == 200
    ev_body = ev_res.json()
    assert ev_body["alert_id"] == alert_id
    assert len(ev_body["signals"]) >= 1
    assert len(ev_body["related_transactions"]) >= 1

    # Verify dashboard metrics reflect the full run
    metrics_res = client.get("/api/v1/metrics")
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["total_accounts"] == 15
    assert metrics["total_transactions"] == 15
    assert metrics["total_alerts"] == detect_body["alerts_created"]
    assert metrics["flagged_accounts"] == detect_body["alerts_created"]

