"""Visible-browser Playwright E2E suite for MuleTrace India (PostgreSQL 16 + FastAPI + Vite + Caddy)."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pyotp
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.core.config import _load_dotenv  # noqa: E402
from app.database.connection import SessionLocal  # noqa: E402
from app.database.models import Account, Alert, Complaint, Transaction, User, UserSession  # noqa: E402
from app.services.security import seed_demo_users  # noqa: E402

_load_dotenv()
BASE_URL = "http://127.0.0.1:5173"
CADDY_URL = "https://localhost:8443"


def _make_accuracy_json(tmp_path: Path) -> Path:
    df = pd.read_csv(
        REPO_ROOT / "detection" / "tests" / "fixtures" / "accuracy" / "transactions.csv",
        dtype=str,
    )
    records = [
        {
            "transaction_id": r["txn_id"],
            "sender_id": r["sender_id"],
            "receiver_id": r["receiver_id"],
            "amount": int(float(r["amount"])),
            "timestamp": r["timestamp"],
        }
        for _, r in df.iterrows()
    ]
    p = tmp_path / "accuracy_txns.json"
    p.write_text(json.dumps(records), encoding="utf-8")
    return p


def test_full_visible_browser_e2e(tmp_path: Path) -> None:
    with SessionLocal() as db:
        seed_demo_users(db)
        # Ensure demo users are not locked from prior runs
        for u in db.query(User).all():
            u.failed_count = 0
            u.locked_until = None
        db.commit()

    acc_json = _make_accuracy_json(tmp_path)
    sample_csv = REPO_ROOT / "backend" / "sample_data" / "synthetic_transactions.csv"

    console_errors: list[str] = []
    failed_requests: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            viewport={"width": 1366, "height": 768}, ignore_https_errors=True
        )
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on(
            "response",
            lambda res: failed_requests.append(f"{res.status} {res.url}")
            if res.status >= 500
            else None,
        )

        # 3h. Visit every page & check rendering
        for route in [
            "#overview",
            "#cases",
            "#rescue",
            "#sandbox",
            "#security",
            "#money-trail",
            "#evidence-vault",
            "#import-data",
            "#network-intelligence",
        ]:
            page.goto(f"{BASE_URL}/{route}", wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            assert page.locator("body").inner_text().strip() != ""

        # 3b. Import JSON built from accuracy CSVs, then CSV (no mixing)
        page.goto(f"{BASE_URL}/#import-data", wait_until="domcontentloaded")
        with page.expect_response("**/api/v1/detection/run", timeout=60000) as det1:
            page.locator("input[type='file']").set_input_files(str(acc_json))
        assert det1.value.status == 200
        page.wait_for_timeout(2000)  # Wait for fetchBackendCases() to clear busy state

        with SessionLocal() as db:
            cnt_after_json = db.query(Transaction).count()
            assert cnt_after_json == 298

        # Reset/import new CSV via Clear preview button
        page.get_by_role("button", name="Clear preview").click()
        with page.expect_response("**/api/v1/detection/run", timeout=60000) as det2:
            page.locator("input[type='file']").set_input_files(str(sample_csv))
        assert det2.value.status == 200

        with SessionLocal() as db:
            cnt_after_csv = db.query(Transaction).count()
            assert cnt_after_csv == 15  # Old 298 JSON rows did NOT mix in

        # 3h. Test Cases search & filter
        page.goto(f"{BASE_URL}/#cases", wait_until="domcontentloaded")
        page.get_by_label("Search cases").fill("SYNTH")
        page.wait_for_timeout(300)
        page.get_by_label("Filter cases").select_option("High risk")
        page.wait_for_timeout(300)

        # 3a. Security: wrong password, 5-failure lockout check, valid analyst login, expiry, supervisor TOTP
        page.goto(f"{BASE_URL}/#security", wait_until="domcontentloaded")
        page.get_by_label("Username").fill("analyst")
        for _ in range(6):
            page.get_by_label("Password").fill("WrongPass")
            page.get_by_role("button", name="Sign in").click()
            page.wait_for_timeout(300)
        assert "locked" in page.locator("[role='alert']").inner_text().lower()

        # Unlock analyst for valid login test
        with SessionLocal() as db:
            an = db.query(User).filter(User.username == "analyst").first()
            an.failed_count = 0
            an.locked_until = None
            db.commit()

        page.get_by_label("Password").fill(os.getenv("DEMO_ANALYST_PASS", "Analyst@2027"))
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_selector("text=Masked Accounts")

        # 3e. Accounts masked -> reveal with reason
        page.get_by_role("button", name="Reveal").first.click()
        page.wait_for_timeout(500)

        # 3d. Analyst cannot approve hold via direct API call (403)
        api_res = page.evaluate(
            """async () => {
                const r = await fetch('/api/v1/holds/H_TEST/decision', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({status: 'approved'})
                });
                return r.status;
            }"""
        )
        assert api_res == 403

        # 3a. Session expiry check
        with SessionLocal() as db:
            for s in db.query(UserSession).all():
                s.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
        exp_status = page.evaluate("async () => (await fetch('/api/v1/auth/me')).status")
        assert exp_status == 401

        # Reload security page (now logged out) and test Supervisor TOTP login
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("input[aria-label='Password']")
        page.wait_for_timeout(300)
        page.get_by_label("Username").fill("supervisor")
        page.get_by_label("Password").fill(os.getenv("DEMO_SUPERVISOR_PASS", "Supervisor@2027"))
        page.get_by_label("TOTP Code").fill("000000")
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_selector("[role='alert']")

        otp = pyotp.TOTP(os.getenv("DEMO_SUPERVISOR_TOTP_SECRET", "JBSWY3DPEHPK3PXP")).now()
        page.get_by_label("TOTP Code").fill(otp)
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_selector("text=HMAC Audit Log")

        # 3e. Audit log shows REVEAL_PII and Verify passes
        page.wait_for_selector("text=REVEAL_PII")
        page.get_by_role("button", name="Verify Chain").click()
        page.wait_for_selector("text=Chain intact")

        # 3g. Case summary API check (source + valid IDs)
        with SessionLocal() as db:
            first_alert = db.query(Alert).first()
            aid = first_alert.alert_id if first_alert else None
        if aid:
            sum_res = page.evaluate(
                f"""async () => {{
                    const r = await fetch('/api/v1/cases/{aid}/summary', {{method: 'POST'}});
                    return await r.json();
                }}"""
            )
            assert sum_res["source"] in {"gemini", "ollama", "template"}
            assert len(sum_res["sentences"]) >= 1

        # 3f. Beat the System (default + extremes)
        page.goto(f"{BASE_URL}/#sandbox", wait_until="domcontentloaded")
        page.get_by_role("button", name="Run simulation").click()
        page.wait_for_selector("text=Recoverable")

        # Extreme: 100% cashout -> recoverable = 0
        ext_res = page.evaluate(
            """async () => {
                const r = await fetch('/api/v1/sandbox/simulate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({amount: 10000, splits: 1, hops: 1, delay_minutes: 120, shared_device: false, cashout_percent: 100})
                });
                return await r.json();
            }"""
        )
        assert ext_res["recoverable"] == 0

        # 5. Caddy HTTPS login check
        page.goto(f"{CADDY_URL}/#security", wait_until="domcontentloaded")
        page.wait_for_timeout(800)
        assert "MuleTrace" in page.title()

        browser.close()

    assert not failed_requests, f"5xx responses observed: {failed_requests}"


def _make_full_accuracy_bundle(tmp_path: Path) -> Path:
    acc_dir = REPO_ROOT / "detection" / "tests" / "fixtures" / "accuracy"
    bundle: dict[str, list[dict[str, object]]] = {}
    for tbl in ["accounts", "devices", "account_devices", "beneficiaries", "transactions", "complaints"]:
        df = pd.read_csv(acc_dir / f"{tbl}.csv", dtype=str).fillna("")
        rows = df.to_dict(orient="records")
        if tbl == "accounts":
            for r in rows:
                r["opening_balance"] = int(float(r.get("opening_balance") or 0))
        elif tbl == "transactions":
            for r in rows:
                r["amount"] = int(float(r.get("amount") or 0))
                if not r.get("device_id"):
                    r["device_id"] = None
        bundle[tbl] = rows
    p = tmp_path / "accuracy_full_bundle.json"
    p.write_text(json.dumps(bundle), encoding="utf-8")
    return p


def test_v4_browser_proofs(tmp_path: Path) -> None:
    """Prove v4 requirements with real clicks over https://localhost:8443 + audit tamper on test DB."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.database.connection import Base
    from app.database.models import AuditLog
    from app.services.security import append_audit_log, verify_audit_chain

    with SessionLocal() as db:
        seed_demo_users(db)
        for u in db.query(User).all():
            u.failed_count = 0
            u.locked_until = None
        db.commit()

    full_json = _make_full_accuracy_bundle(tmp_path)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            viewport={"width": 1366, "height": 768}, ignore_https_errors=True
        )
        page = context.new_page()

        # 1. Import full accuracy JSON over https://localhost:8443
        page.goto(f"{CADDY_URL}/#import-data", wait_until="domcontentloaded")
        with page.expect_response("**/api/v1/detection/run", timeout=60000) as det_resp:
            page.locator("input[type='file']").set_input_files(str(full_json))
        assert det_resp.value.status == 200
        page.wait_for_timeout(1500)

        # 2. Verify rescue amounts for CMP901, CMP902, CMP903 in UI
        page.goto(f"{CADDY_URL}/#rescue", wait_until="domcontentloaded")
        page.wait_for_selector("select[aria-label='Select complaint']")
        expected = {
            "CMP901": ("30,000", "70,000"),
            "CMP902": ("40,000", "50,000"),
            "CMP903": ("25,000", "25,000"),
        }
        for cid, (rec_str, cash_str) in expected.items():
            page.get_by_label("Select complaint").select_option(cid)
            page.wait_for_timeout(500)
            summary_txt = page.locator("section[aria-label='Rescue summary']").inner_text()
            assert rec_str in summary_txt, f"{cid}: expected {rec_str} in {summary_txt}"
            assert cash_str in summary_txt, f"{cid}: expected {cash_str} in {summary_txt}"

        # 3. Analyst logs in on https://localhost:8443 and tries to approve a hold (must fail)
        page.goto(f"{CADDY_URL}/#security", wait_until="domcontentloaded")
        page.get_by_label("Username").fill("analyst")
        page.get_by_label("Password").fill(os.getenv("DEMO_ANALYST_PASS", "Analyst@2027"))
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_selector("text=Masked Accounts")

        page.goto(f"{CADDY_URL}/#rescue", wait_until="domcontentloaded")
        page.wait_for_selector("button:has-text('Approve')")
        page.get_by_role("button", name="Approve").first.click()
        page.get_by_role("button", name="Confirm approved").click()
        page.wait_for_selector("[role='alert']")
        err_txt = page.locator("[role='alert']").inner_text().lower()
        assert "not permitted" in err_txt or "supervisor" in err_txt or "forbidden" in err_txt or "403" in err_txt

        # 4. Log out analyst, log in Supervisor with TOTP on https://localhost:8443
        page.goto(f"{CADDY_URL}/#security", wait_until="domcontentloaded")
        page.get_by_role("button", name="Sign out").click()
        page.wait_for_selector("input[aria-label='Password']")
        page.get_by_label("Username").fill("supervisor")
        page.get_by_label("Password").fill(os.getenv("DEMO_SUPERVISOR_PASS", "Supervisor@2027"))
        otp = pyotp.TOTP(os.getenv("DEMO_SUPERVISOR_TOTP_SECRET", "JBSWY3DPEHPK3PXP")).now()
        page.get_by_label("TOTP Code").fill(otp)
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_selector("text=HMAC Audit Log")

        # 5. Full case over https://localhost:8443
        page.goto(f"{CADDY_URL}/#cases", wait_until="domcontentloaded")
        page.wait_for_timeout(800)
        assert "MuleTrace" in page.title()
        assert page.locator("body").inner_text().strip() != ""

        # 6. Supervisor approves a hold with real clicks on https://localhost:8443
        page.goto(f"{CADDY_URL}/#rescue", wait_until="domcontentloaded")
        page.wait_for_selector("button:has-text('Approve')")
        page.get_by_role("button", name="Approve").first.click()
        page.get_by_role("button", name="Confirm approved").click()
        page.wait_for_timeout(700)
        assert "approved" in page.locator("body").inner_text().lower()

        browser.close()

    # 7. Audit tampering detection on TEST_DATABASE_URL (muletrace_test)
    test_db_url = os.getenv("TEST_DATABASE_URL")
    assert test_db_url, "TEST_DATABASE_URL must be set"
    test_engine = create_engine(test_db_url)
    Base.metadata.create_all(bind=test_engine)
    TestSession = sessionmaker(bind=test_engine)
    with TestSession() as tdb:
        tdb.query(AuditLog).delete()
        tdb.commit()
        append_audit_log(tdb, user_id="supervisor", action="APPROVE_HOLD", target="H_TAMPER_1", reason="ok")
        tdb.commit()
        ok = verify_audit_chain(tdb)
        assert ok["valid"] is True
        row = tdb.query(AuditLog).first()
        assert row is not None
        tdb.execute(text(f"UPDATE {AuditLog.__tablename__} SET action = 'TAMPERED_ACTION'"))
        tdb.commit()
        broken = verify_audit_chain(tdb)
        assert broken["valid"] is False
        assert broken["broken_at"] is not None
        tdb.query(AuditLog).delete()
        tdb.commit()
    test_engine.dispose()


def test_v5_gemini_ui_and_tamper_verify(tmp_path: Path) -> None:
    """In a real browser: generate Gemini summary from UI, check Linked to complaint UI, and click Verify Chain on tampered test DB."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.database.connection import Base
    from app.database.models import AuditLog
    from app.services.security import append_audit_log, seed_demo_users

    test_db_url = os.getenv("TEST_DATABASE_URL")
    assert test_db_url, "TEST_DATABASE_URL must be set"
    test_engine = create_engine(test_db_url)
    Base.metadata.create_all(bind=test_engine)
    TestSession = sessionmaker(bind=test_engine)
    with TestSession() as tdb:
        seed_demo_users(tdb)
        for u in tdb.query(User).all():
            u.failed_count = 0
            u.locked_until = None
        tdb.query(AuditLog).delete()
        tdb.commit()

    full_json = _make_full_accuracy_bundle(tmp_path)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            viewport={"width": 1366, "height": 768}, ignore_https_errors=True
        )
        page = context.new_page()

        # 1. Import accuracy JSON bundle over https://localhost:8443
        page.goto(f"{CADDY_URL}/#import-data", wait_until="domcontentloaded")
        with page.expect_response("**/api/v1/detection/run", timeout=60000) as det_resp:
            page.locator("input[type='file']").set_input_files(str(full_json))
        assert det_resp.value.status == 200
        page.wait_for_timeout(1500)

        # 2. Check Linked to complaint section on #rescue
        page.goto(f"{CADDY_URL}/#rescue", wait_until="domcontentloaded")
        page.wait_for_selector("text=Linked to Complaint")
        assert "Linked to complaint" in page.locator("body").inner_text()

        # 3. Open #cases, click Open case, and generate Gemini summary from the UI
        page.goto(f"{CADDY_URL}/#cases", wait_until="domcontentloaded")
        page.wait_for_selector("button:has-text('Open case')")
        page.get_by_role("button", name="Open case").first.click()
        page.wait_for_selector("button:has-text('Case Autopilot')")
        with page.expect_response("**/api/v1/cases/*/summary", timeout=30000) as sum_resp:
            page.get_by_role("button", name="Case Autopilot").first.click()
        assert sum_resp.value.status == 200
        page.wait_for_selector("text=Source: gemini", timeout=15000)

        # 4. Login as supervisor on #security, tamper audit_log on muletrace_test, click Verify Chain
        page.goto(f"{CADDY_URL}/#security", wait_until="domcontentloaded")
        page.get_by_label("Username").fill("supervisor")
        page.get_by_label("Password").fill(os.getenv("DEMO_SUPERVISOR_PASS", "Supervisor@2027"))
        otp = pyotp.TOTP(os.getenv("DEMO_SUPERVISOR_TOTP_SECRET", "JBSWY3DPEHPK3PXP")).now()
        page.get_by_label("TOTP Code").fill(otp)
        page.get_by_role("button", name="Sign in").click()
        page.wait_for_selector("text=HMAC Audit Log")

        with TestSession() as tdb:
            if tdb.query(AuditLog).count() == 0:
                append_audit_log(tdb, user_id="supervisor", action="APPROVE_HOLD", target="H_TEST", reason="init")
                tdb.commit()
            tdb.execute(text(f"UPDATE {AuditLog.__tablename__} SET action = 'TAMPERED_IN_TEST_DB'"))
            tdb.commit()

        page.get_by_role("button", name="Verify Chain").click()
        page.wait_for_selector("text=Broken at entry", timeout=10000)
        assert "Broken at entry" in page.locator("body").inner_text()

        # Clean up tampered audit_log on test DB
        with TestSession() as tdb:
            tdb.query(AuditLog).delete()
            tdb.commit()

        browser.close()
    test_engine.dispose()
