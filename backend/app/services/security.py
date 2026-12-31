"""Security services: Argon2 auth, TOTP, 15-min sessions, PII masking, and HMAC audit chain."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Account, AuditLog, User, UserSession

ph = PasswordHasher()
SESSION_COOKIE = "mt_session"
SESSION_IDLE_MINUTES = 15
MAX_FAILED_LOGINS = 5
REVEAL_LIMIT_PER_HOUR = 10
AUDIT_HEAD_FILE = Path(__file__).resolve().parents[2] / "audit_head.hash"


def _audit_key() -> bytes:
    return os.getenv("AUDIT_KEY", "dev-local-audit-hmac-key-change-me").encode("utf-8")


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def mask_name(name: str | None) -> str | None:
    if not name:
        return name
    parts = str(name).split()
    return " ".join(p[0] + "*" * max(2, len(p) - 1) for p in parts)


def mask_account_number(num: str | None) -> str | None:
    if not num:
        return num
    s = str(num)
    if len(s) <= 4:
        return "*" * len(s)
    return "*" * (len(s) - 4) + s[-4:]


def _compute_hmac(prev_hash: str, at_iso: str, user_id: str, action: str, target: str, reason: str | None) -> str:
    payload = f"{prev_hash}|{at_iso}|{user_id}|{action}|{target}|{reason or ''}".encode("utf-8")
    return hmac.new(_audit_key(), payload, hashlib.sha256).hexdigest()


def append_audit_log(
    db: Session, user_id: str, action: str, target: str, reason: str | None = None
) -> AuditLog:
    last = db.query(AuditLog).order_by(AuditLog.seq.desc()).first()
    prev_hash = last.hash if last else "GENESIS"
    now = datetime.now(timezone.utc)
    at_iso = now.isoformat()
    digest = _compute_hmac(prev_hash, at_iso, user_id, action, target, reason)
    entry = AuditLog(
        at=now,
        user_id=user_id,
        action=action,
        target=target,
        reason=reason,
        prev_hash=prev_hash,
        hash=digest,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    try:
        AUDIT_HEAD_FILE.write_text(digest, encoding="utf-8")
    except OSError:
        pass
    return entry


def verify_audit_chain(db: Session) -> dict[str, Any]:
    rows = db.query(AuditLog).order_by(AuditLog.seq.asc()).all()
    prev = "GENESIS"
    for row in rows:
        expected = _compute_hmac(
            prev,
            _as_utc(row.at).isoformat(),
            row.user_id,
            row.action,
            row.target,
            row.reason,
        )
        if row.prev_hash != prev or not hmac.compare_digest(row.hash, expected):
            return {"valid": False, "broken_at": row.seq, "entries": len(rows)}
        prev = row.hash
    return {"valid": True, "broken_at": None, "entries": len(rows)}


def seed_demo_users(db: Session) -> None:
    """Seed demo analyst, supervisor (with TOTP), and auditor accounts if absent."""
    demo_no_totp = os.getenv("DEMO_NO_TOTP", "").strip().lower() in {"1", "true", "yes"}
    specs = [
        ("USR_ANALYST", "analyst", os.getenv("DEMO_ANALYST_PASS", "Analyst@2027"), "analyst", None),
        (
            "USR_SUPERVISOR",
            "supervisor",
            os.getenv("DEMO_SUPERVISOR_PASS", "Supervisor@2027"),
            "supervisor",
            None if demo_no_totp else os.getenv("DEMO_SUPERVISOR_TOTP_SECRET", "JBSWY3DPEHPK3PXP"),
        ),
        ("USR_AUDITOR", "auditor", os.getenv("DEMO_AUDITOR_PASS", "Auditor@2027"), "auditor", None),
    ]
    changed = False
    for uid, uname, pwd, role, totp in specs:
        if db.query(User).filter(User.username == uname).first() is None:
            db.add(
                User(
                    user_id=uid,
                    username=uname,
                    password_hash=ph.hash(pwd),
                    role=role,
                    totp_secret=totp,
                )
            )
            changed = True
    if changed:
        db.commit()


def authenticate_user(
    db: Session, username: str, password: str, totp_code: str | None = None
) -> tuple[User, str]:
    seed_demo_users(db)
    user = db.query(User).filter(User.username == username.strip()).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    now = datetime.now(timezone.utc)
    if user.locked_until and _as_utc(user.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account locked due to repeated failed attempts.",
        )

    try:
        ph.verify(user.password_hash, password)
    except VerifyMismatchError:
        user.failed_count += 1
        if user.failed_count >= MAX_FAILED_LOGINS:
            user.locked_until = now + timedelta(minutes=15)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    demo_no_totp = os.getenv("DEMO_NO_TOTP", "").strip().lower() in {"1", "true", "yes"}
    if not demo_no_totp and user.role == "supervisor" and user.totp_secret:
        if not totp_code or not pyotp.TOTP(user.totp_secret).verify(totp_code.strip(), valid_window=1):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Valid TOTP one-time code required for supervisor.",
            )

    user.failed_count = 0
    user.locked_until = None
    sid = secrets.token_urlsafe(32)
    db.add(UserSession(session_id=sid, user_id=user.user_id, expires_at=now + timedelta(minutes=SESSION_IDLE_MINUTES)))
    db.commit()
    append_audit_log(db, user.user_id, "LOGIN", user.username, "Session started")
    return user, sid


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    sid = request.cookies.get(SESSION_COOKIE)
    if not sid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    sess = db.get(UserSession, sid)
    now = datetime.now(timezone.utc)
    if sess is None or _as_utc(sess.expires_at) <= now:
        if sess is not None:
            db.delete(sess)
            db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.")
    user = db.get(User, sess.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    sess.expires_at = now + timedelta(minutes=SESSION_IDLE_MINUTES)
    db.commit()
    return user


def require_roles(*roles: str):
    def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not permitted for this action.",
            )
        return user
    return _dep


def reveal_account_pii(db: Session, user: User, account_id: str, reason: str) -> dict[str, Any]:
    if not reason or len(reason.strip()) < 3:
        raise HTTPException(status_code=400, detail="A valid reason is required to reveal PII.")
    acc = db.get(Account, account_id)
    if acc is None:
        raise HTTPException(status_code=404, detail="Account not found.")

    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    recent_reveals = (
        db.query(AuditLog)
        .filter(
            AuditLog.user_id == user.user_id,
            AuditLog.action == "REVEAL_PII",
            AuditLog.at >= one_hour_ago,
        )
        .count()
    )
    if recent_reveals >= REVEAL_LIMIT_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Hourly PII reveal limit (10/hour) exceeded.",
        )

    append_audit_log(db, user.user_id, "REVEAL_PII", account_id, reason.strip())
    return {
        "account_id": acc.account_id,
        "account_holder": acc.account_holder,
        "account_number": acc.account_number,
    }
