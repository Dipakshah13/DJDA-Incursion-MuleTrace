"""Tests for Argon2 auth, TOTP, role checks, PII masking/reveal, HMAC audit, and headers."""

import pyotp

from app.database.models import Account, AuditLog


def test_security_auth_roles_masking_and_audit_tamper(test_client) -> None:
    client, TestingSession = test_client

    # 1. Unauthenticated /auth/me rejected + security headers present
    r_me = client.get("/api/v1/auth/me")
    assert r_me.status_code == 401
    assert r_me.headers.get("X-Content-Type-Options") == "nosniff"
    assert r_me.headers.get("X-Frame-Options") == "DENY"

    # 2. Seed an account with PII and verify masking in /accounts
    with TestingSession() as db:
        db.add(
            Account(
                account_id="ACC_SEC_1",
                account_holder="Aarav Sharma",
                account_type="individual",
                account_number="910000001234",
            )
        )
        db.commit()

    accs = client.get("/api/v1/accounts").json()["items"]
    assert accs[0]["account_holder"] != "Aarav Sharma"
    assert "*" in accs[0]["account_holder"]

    # 3. Analyst login succeeds, but cannot approve holds (403)
    r_an = client.post("/api/v1/auth/login", json={"username": "analyst", "password": "Analyst@2027"})
    assert r_an.status_code == 200
    r_hold = client.post("/api/v1/holds/H_NONE/decision", json={"status": "approved"})
    assert r_hold.status_code == 403

    # 4. PII reveal requires reason and logs to audit
    r_rev = client.post("/api/v1/accounts/ACC_SEC_1/reveal", json={"reason": "Verifying victim claim"})
    assert r_rev.status_code == 200
    assert r_rev.json()["account_holder"] == "Aarav Sharma"
    assert r_rev.json()["account_number"] == "910000001234"

    # 5. Supervisor login without TOTP fails, with TOTP succeeds
    r_bad_sup = client.post("/api/v1/auth/login", json={"username": "supervisor", "password": "Supervisor@2027"})
    assert r_bad_sup.status_code == 401
    otp = pyotp.TOTP("JBSWY3DPEHPK3PXP").now()
    r_sup = client.post(
        "/api/v1/auth/login",
        json={"username": "supervisor", "password": "Supervisor@2027", "totp_code": otp},
    )
    assert r_sup.status_code == 200

    # 6. Audit chain verifies, then tampering breaks verification
    v1 = client.get("/api/v1/audit/verify")
    assert v1.status_code == 200
    assert v1.json()["valid"] is True

    with TestingSession() as db:
        row = db.query(AuditLog).order_by(AuditLog.seq.asc()).first()
        row.target = "TAMPERED"
        db.commit()

    v2 = client.get("/api/v1/audit/verify")
    assert v2.status_code == 200
    assert v2.json()["valid"] is False
    assert v2.json()["broken_at"] == 1
