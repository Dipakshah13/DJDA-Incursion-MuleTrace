"""Tests for model metrics, innocent checks, Ring DNA, and watchlist endpoints."""

from pathlib import Path


def test_intelligence_endpoints_return_real_data(test_client) -> None:
    client, _ = test_client
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"
    with sample_csv.open("rb") as fh:
        assert client.post("/api/v1/data/ingest", files={"file": ("s.csv", fh, "text/csv")}).status_code == 200
    det = client.post("/api/v1/detection/run", json={})
    assert det.status_code == 200

    m_res = client.get("/api/v1/metrics/model")
    assert m_res.status_code == 200
    m = m_res.json()
    assert "rules" in m and "model" in m
    assert m["model"]["f1"] >= m["rules"]["f1"]

    w_res = client.get("/api/v1/watchlist")
    assert w_res.status_code == 200
    assert "watchlist" in w_res.json()

    r_res = client.get("/api/v1/rings")
    assert r_res.status_code == 200
    assert "rings" in r_res.json()

    alerts = client.get("/api/v1/alerts").json()["items"]
    assert len(alerts) > 0
    d_res = client.get(f"/api/v1/alerts/{alerts[0]['alert_id']}/details")
    assert d_res.status_code == 200
    body = d_res.json()
    assert {"reasons", "innocent", "gaps", "ring"}.issubset(body.keys())
