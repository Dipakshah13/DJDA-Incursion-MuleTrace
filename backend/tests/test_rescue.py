"""Tests for Golden Hour FIFO tracing, complaints, and hold decisions."""

from pathlib import Path
import pandas as pd

from app.database.models import Account, Complaint, Hold, Transaction


def _load_csv_into_db(db, csv_dir: Path) -> None:
    acc_df = pd.read_csv(csv_dir / "accounts.csv", dtype=str)
    for row in acc_df.itertuples(index=False):
        db.add(
            Account(
                account_id=str(row.account_id),
                account_holder=str(getattr(row, "holder_name", "")) or None,
                account_type=str(row.holder_type),
                account_number=str(getattr(row, "account_number", "")) or None,
                opening_balance=int(float(row.opening_balance)),
            )
        )
    db.flush()

    tx_df = pd.read_csv(csv_dir / "transactions.csv", dtype=str)
    for row in tx_df.itertuples(index=False):
        db.add(
            Transaction(
                transaction_id=str(row.txn_id),
                sender_account=str(row.sender_id),
                receiver_account=str(row.receiver_id),
                amount=float(row.amount),
                timestamp=pd.Timestamp(row.timestamp).to_pydatetime(),
                channel=str(row.channel) if pd.notna(row.channel) else None,
                device_id=str(row.device_id) if pd.notna(row.device_id) else None,
            )
        )
    db.flush()

    cmp_df = pd.read_csv(csv_dir / "complaints.csv", dtype=str)
    for row in cmp_df.itertuples(index=False):
        db.add(
            Complaint(
                complaint_id=str(row.complaint_id),
                victim_account=str(row.victim_account),
                txn_id=str(row.txn_id),
                reported_at=pd.Timestamp(row.reported_at).to_pydatetime(),
            )
        )
    db.commit()


def test_demo_rescue_82000_recoverable_and_idempotent_holds(test_client) -> None:
    client, TestingSession = test_client
    demo_dir = Path(__file__).resolve().parents[2] / "detection" / "tests" / "fixtures"
    with TestingSession() as db:
        _load_csv_into_db(db, demo_dir)

    res = client.get("/api/v1/rescue/CMP001")
    assert res.status_code == 200
    data = res.json()
    assert data["disputed"] == 100000
    assert data["recoverable"] == 82000
    assert data["cashed_out"] == 18000
    assert data["recoverable"] + data["cashed_out"] == data["disputed"]

    by_acc = {h["account_id"]: h for h in data["holds"]}
    assert by_acc["ACC0003"]["amount"] == 42000
    assert by_acc["ACC0004"]["amount"] == 35000
    assert by_acc["ACC0005"]["amount"] == 5000
    assert by_acc["ACC0005"]["looks_genuine"] is True
    assert "ACC0006" not in by_acc

    # Repeat call must not duplicate Hold rows
    res2 = client.get("/api/v1/rescue/CMP001")
    assert res2.status_code == 200
    with TestingSession() as db:
        assert db.query(Hold).filter(Hold.complaint_id == "CMP001").count() == 3

    # Log in as supervisor (with TOTP) to approve hold
    import pyotp
    otp = pyotp.TOTP("JBSWY3DPEHPK3PXP").now()
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "supervisor", "password": "Supervisor@2027", "totp_code": otp},
    )
    assert login_res.status_code == 200

    # Approve hold on ACC0003
    hold_id = by_acc["ACC0003"]["hold_id"]
    dec = client.post(
        f"/api/v1/holds/{hold_id}/decision",
        json={"status": "approved", "note": "Verified rapid layering"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"
    assert dec.json()["decided_at"] is not None


def test_accuracy_complaints_cmp901_cmp902_cmp903_invariant(test_client) -> None:
    client, TestingSession = test_client
    acc_dir = Path(__file__).resolve().parents[2] / "detection" / "tests" / "fixtures" / "accuracy"
    with TestingSession() as db:
        _load_csv_into_db(db, acc_dir)

    for cid in ("CMP901", "CMP902", "CMP903"):
        res = client.get(f"/api/v1/rescue/{cid}")
        assert res.status_code == 200
        body = res.json()
        assert body["disputed"] > 0
        assert body["recoverable"] + body["cashed_out"] == body["disputed"]


def test_complaint_linked_accounts_and_merchant_review_separate_from_alerts(test_client) -> None:
    client, TestingSession = test_client
    acc_dir = Path(__file__).resolve().parents[2] / "detection" / "tests" / "fixtures" / "accuracy"
    with TestingSession() as db:
        _load_csv_into_db(db, acc_dir)
        # Mark one linked receiver as a non-flagged merchant to verify merchant review marking
        m_acc = db.get(Account, "ACC9012")
        if m_acc is not None:
            m_acc.account_type = "merchant"
            m_acc.is_flagged = False
            db.commit()

    alerts_before = client.get("/api/v1/alerts").json()["total"]
    res = client.get("/api/v1/rescue/CMP901")
    assert res.status_code == 200
    body = res.json()
    linked = body["complaint_linked_accounts"]
    assert len(linked) >= 2
    assert all(item["label"] == "Linked to complaint" for item in linked)
    assert any(item["already_sent_on"] for item in linked)
    assert all(item["max_hold_amount"] <= item["disputed_balance"] for item in linked)
    assert all(h["amount"] <= next(x["disputed_balance"] for x in linked if x["account_id"] == h["account_id"]) for h in body["holds"])
    # Genuine merchant marked for review
    m_item = next((x for x in linked if x["account_id"] == "ACC9012"), None)
    if m_item is not None:
        assert m_item["looks_genuine_merchant"] is True
        assert "review" in m_item["review_status"].lower()
    # Must remain separate from model alerts
    alerts_after = client.get("/api/v1/alerts").json()["total"]
    assert alerts_after == alerts_before
