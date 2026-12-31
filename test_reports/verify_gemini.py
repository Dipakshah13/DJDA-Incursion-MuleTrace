"""Verify real Gemini Case Autopilot call, PII substitution, unknown-ID rejection, and fallbacks."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_load_env(ROOT / "backend" / ".env")

# Use test DB so we don't mutate prod state
test_url = os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL")
os.environ["DATABASE_URL"] = test_url

import httpx
import pytest

from app.database.models import Account, Alert, Evidence, Transaction
from app.database.connection import SessionLocal, init_db
from app.services.summary import generate_case_summary


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        # Ensure a deterministic test alert exists
        acc_id = "GEM_ACC_001"
        from datetime import datetime, timezone
        if db.get(Account, acc_id) is None:
            db.add(
                Account(
                    account_id=acc_id,
                    account_holder="Priya Sharma",
                    account_type="individual",
                    account_number="910000009999",
                    opening_balance=100000,
                    risk_score=82.0,
                    confidence=0.91,
                    risk_level="HIGH",
                    is_flagged=True,
                )
            )
            db.add(
                Account(
                    account_id="GEM_VIC_001",
                    account_holder="Rohan Verma",
                    account_type="individual",
                    account_number="910000008888",
                    opening_balance=200000,
                )
            )
            db.flush()
        if db.get(Transaction, "GEM_TXN_001") is None:
            db.add(
                Transaction(
                    transaction_id="GEM_TXN_001",
                    sender_account="GEM_VIC_001",
                    receiver_account=acc_id,
                    amount=50000.0,
                    timestamp=datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc),
                    channel="UPI",
                    device_id="GEM_DEV_1",
                )
            )
        alert_id = "GEM_ALT_001"
        if db.get(Alert, alert_id) is None:
            db.add(
                Alert(
                    alert_id=alert_id,
                    account_id=acc_id,
                    network_id="GEM_RING_1",
                    risk_score=82.0,
                    risk_level="HIGH",
                    signals=["PASS_THROUGH", "FAN_OUT"],
                    status="OPEN",
                )
            )
        if db.get(Evidence, "GEM_EV_001") is None:
            db.add(
                Evidence(
                    evidence_id="GEM_EV_001",
                    alert_id=alert_id,
                    evidence_type="PASS_THROUGH",
                    description="92% passed through in 4 minutes",
                    related_transaction_ids=["GEM_TXN_001"],
                )
            )
        db.commit()

        # 1. Real Gemini call
        real_res = generate_case_summary(db, alert_id)
        print("1. Real Gemini call source:", real_res["source"])
        print("   Sentences:", real_res["sentences"])
        assert real_res["source"] == "gemini", f"Expected gemini, got {real_res['source']}"

        # 2. Verify no real account ID, account number, or holder name appears in payload sent to LLM
        captured_payload = {}

        def _spy_llm(payload):
            captured_payload.update(payload)
            return [{"text": f"Account {payload['account_sub']} triggered {payload['evidence_ids'][0]}.", "ids": [payload["account_sub"], payload["evidence_ids"][0]]}]

        spy_res = generate_case_summary(db, alert_id, llm_override=_spy_llm)
        payload_str = str(captured_payload)
        assert acc_id not in payload_str, "Real account_id leaked to LLM payload!"
        assert "Priya Sharma" not in payload_str, "Holder name leaked to LLM payload!"
        assert "910000009999" not in payload_str, "Account number leaked to LLM payload!"
        assert captured_payload["account_sub"] == "SUB_ACC_1"
        print("2. PII substitution check PASSED (account_sub=SUB_ACC_1, no real IDs/names/numbers).")

        # 3. Unknown ID rejection
        try:
            generate_case_summary(
                db,
                alert_id,
                llm_override=lambda p: [{"text": "Hallucinated TXN999999.", "ids": ["TXN999999"]}],
            )
            raise AssertionError("Expected ValueError for unknown ID!")
        except ValueError as exc:
            print("3. Unknown ID rejection PASSED:", exc)

        # 4. Simulated timeout fallback -> template
        orig_post = httpx.post
        try:
            def _timeout_post(*args, **kwargs):
                raise httpx.TimeoutException("Simulated timeout")

            httpx.post = _timeout_post
            to_res = generate_case_summary(db, alert_id)
            print("4. Timeout fallback source:", to_res["source"])
            assert to_res["source"] == "template"
        finally:
            httpx.post = orig_post

        # 5. Wrong key fallback -> template (restore key after)
        orig_key = os.environ.get("GEMINI_API_KEY", "")
        try:
            os.environ["GEMINI_API_KEY"] = "INVALID_KEY_FOR_TEST"
            wk_res = generate_case_summary(db, alert_id)
            print("5. Wrong key fallback source:", wk_res["source"])
            assert wk_res["source"] == "template"
        finally:
            os.environ["GEMINI_API_KEY"] = orig_key

        print("ALL GEMINI CHECKS PASSED.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
