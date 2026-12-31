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
