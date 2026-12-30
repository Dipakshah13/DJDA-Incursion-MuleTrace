"""Tests for Phase 6 & 7 Cytoscape graph API and investigation evidence API."""

from pathlib import Path

from app.database.models import Account


def _ingest_sample_data(client) -> None:
    """Load the synthetic CSV into the test database."""
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"
    with sample_csv.open("rb") as fh:
        res = client.post(
            "/api/v1/data/ingest",
            files={"file": ("synthetic_transactions.csv", fh, "text/csv")},
        )
    assert res.status_code == 200


def test_graph_for_connected_account(test_client) -> None:
    """Graph API should return Cytoscape nodes and deduplicated directed edges."""
    client, _ = test_client
    _ingest_sample_data(client)

    res = client.get("/api/v1/graph/SYNTH_ACC_002?depth=1")
    assert res.status_code == 200
    body = res.json()
    assert body["center_account_id"] == "SYNTH_ACC_002"

    node_ids = {n["data"]["id"] for n in body["nodes"]}
    assert "SYNTH_ACC_002" in node_ids
    assert len(body["edges"]) == 5

    edge_ids = [e["data"]["id"] for e in body["edges"]]
    assert len(edge_ids) == len(set(edge_ids))  # No duplicate edges

    center_nodes = [n for n in body["nodes"] if n["data"]["is_center"]]
    assert len(center_nodes) == 1
    assert center_nodes[0]["data"]["id"] == "SYNTH_ACC_002"


def test_graph_for_unknown_account_returns_404(test_client) -> None:
    """Graph API should return 404 for an unknown account ID."""
    client, _ = test_client
    res = client.get("/api/v1/graph/UNKNOWN_ACC")
    assert res.status_code == 404


def test_graph_for_isolated_account(test_client) -> None:
    """An account with no transactions should return a single node and empty edges."""
    client, TestingSession = test_client
    with TestingSession() as db:
        db.add(Account(account_id="ISOLATED_001"))
        db.commit()

    res = client.get("/api/v1/graph/ISOLATED_001")
    assert res.status_code == 200
    body = res.json()
    assert len(body["nodes"]) == 1
    assert body["nodes"][0]["data"]["id"] == "ISOLATED_001"
    assert body["edges"] == []


def test_evidence_endpoint_returns_alert_details(test_client) -> None:
    """Evidence API should return signals, related transactions, and connected accounts."""
    client, _ = test_client
    _ingest_sample_data(client)

    detect_res = client.post("/api/v1/detection/run", json={"account_id": "SYNTH_ACC_002"})
    assert detect_res.status_code == 200

    alerts_res = client.get("/api/v1/alerts?account_id=SYNTH_ACC_002")
    assert alerts_res.status_code == 200
    alert_id = alerts_res.json()["items"][0]["alert_id"]

    ev_res = client.get(f"/api/v1/evidence/{alert_id}")
    assert ev_res.status_code == 200
    ev_body = ev_res.json()
    assert ev_body["alert_id"] == alert_id
    assert ev_body["account_id"] == "SYNTH_ACC_002"
    assert len(ev_body["signals"]) >= 1
    assert len(ev_body["related_transactions"]) == 5
    assert "SYNTH_ACC_001" in ev_body["connected_accounts"]

    missing_res = client.get("/api/v1/evidence/NO_SUCH_ALERT")
    assert missing_res.status_code == 404

