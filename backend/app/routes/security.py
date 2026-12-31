"""Authentication, PII reveal, and tamper-evident audit log routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import AuditLog, User, UserSession
from app.services.security import (
    SESSION_COOKIE,
    append_audit_log,
    authenticate_user,
    get_current_user,
    require_roles,
    reveal_account_pii,
    verify_audit_chain,
)

router = APIRouter(tags=["Security"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)
    totp_code: str | None = Field(default=None, max_length=12)


class RevealRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


@router.post("/auth/login", summary="Authenticate user and issue HttpOnly session cookie")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)) -> dict:
    user, sid = authenticate_user(db, payload.username, payload.password, payload.totp_code)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=sid,
        httponly=True,
        samesite="strict",
        secure=False,
        max_age=900,
    )
    return {"user_id": user.user_id, "username": user.username, "role": user.role}


@router.post("/auth/logout", summary="Revoke current session")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    sid = request.cookies.get(SESSION_COOKIE)
    if sid:
        sess = db.get(UserSession, sid)
        if sess:
            db.delete(sess)
            db.commit()
    append_audit_log(db, user.user_id, "LOGOUT", user.username, "User logged out")
    response.delete_cookie(SESSION_COOKIE)
    return {"status": "logged_out"}


@router.get("/auth/me", summary="Get currently authenticated user")
def auth_me(user: User = Depends(get_current_user)) -> dict:
    return {"user_id": user.user_id, "username": user.username, "role": user.role}


@router.post("/accounts/{account_id}/reveal", summary="Reveal masked account PII with logged reason")
def reveal_account(
    account_id: str,
    payload: RevealRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    return reveal_account_pii(db, user=user, account_id=account_id, reason=payload.reason)


@router.get("/audit", summary="List HMAC-chained audit log entries")
def list_audit_log(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("auditor", "supervisor")),
) -> dict:
    rows = db.query(AuditLog).order_by(AuditLog.seq.desc()).limit(100).all()
    return {
        "entries": [
            {
                "seq": r.seq,
                "at": r.at.isoformat(),
                "user_id": r.user_id,
                "action": r.action,
                "target": r.target,
                "reason": r.reason,
                "prev_hash": r.prev_hash,
                "hash": r.hash,
            }
            for r in rows
        ]
    }


@router.get("/audit/verify", summary="Verify HMAC hash chain integrity")
def verify_audit(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("auditor", "supervisor")),
) -> dict:
    return verify_audit_chain(db)
