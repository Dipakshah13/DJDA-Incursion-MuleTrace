"""Tests for Phase 3 CSV data ingestion endpoint and validation rules."""

from pathlib import Path


def test_ingest_synthetic_sample_csv(test_client) -> None:
    """Uploading the synthetic demo CSV should insert all 15 valid transactions."""
    client, _ = test_client
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "synthetic_transactions.csv"

    with sample_csv.open("rb") as fh:
        response = client.post(
            "/api/v1/data/ingest",
            files={"file": ("synthetic_transactions.csv", fh, "text/csv")},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["total_records"] == 15
    assert data["valid_records"] == 15
    assert data["invalid_records"] == 0
    assert data["duplicate_records"] == 0
    assert data["accounts_created"] == 15


def test_ingest_duplicate_transactions_prevented(test_client) -> None:
    """Re-uploading the same transactions should reject duplicates without crashing."""
    client, _ = test_client
    csv_content = (
        "transaction_id,sender_account,receiver_account,amount,timestamp\n"
        "TX100,ACC_A,ACC_B,1000,2026-12-30T10:00:00Z\n"
        "TX100,ACC_A,ACC_B,1000,2026-12-30T10:00:00Z\n"
    ).encode("utf-8")

    first = client.post(
        "/api/v1/data/ingest",
        files={"file": ("batch1.csv", csv_content, "text/csv")},
    )
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["valid_records"] == 1
    assert first_data["duplicate_records"] == 1
    assert first_data["invalid_records"] == 1

    second = client.post(
        "/api/v1/data/ingest",
        files={"file": ("batch2.csv", csv_content, "text/csv")},
    )
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["valid_records"] == 0
    assert second_data["duplicate_records"] == 2
    assert len(second_data["errors"]) == 2


def test_ingest_invalid_rows_reported(test_client) -> None:
    """Invalid rows (bad amount, missing account, bad timestamp) should be reported in errors."""
    client, _ = test_client
    csv_content = (
        "transaction_id,sender_account,receiver_account,amount,timestamp\n"
        "TX200,ACC_1,ACC_2,500,2026-12-30T10:00:00Z\n"
        "TX201,ACC_1,ACC_2,-50,2026-12-30T10:05:00Z\n"
        "TX202,,ACC_2,300,2026-12-30T10:10:00Z\n"
        "TX203,ACC_1,ACC_2,300,not-a-timestamp\n"
    ).encode("utf-8")

    response = client.post(
        "/api/v1/data/ingest",
        files={"file": ("mixed.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_records"] == 4
    assert data["valid_records"] == 1
    assert data["invalid_records"] == 3
    assert len(data["errors"]) == 3


def test_ingest_missing_required_columns_returns_400(test_client) -> None:
    """Uploading a CSV without required columns should return HTTP 400."""
    client, _ = test_client
    csv_content = "tx_id,from_acc,amount\nTX1,A,100\n".encode("utf-8")

    response = client.post(
        "/api/v1/data/ingest",
        files={"file": ("bad_cols.csv", csv_content, "text/csv")},
    )
    assert response.status_code == 400
    assert "Missing required CSV columns" in response.json()["detail"]

