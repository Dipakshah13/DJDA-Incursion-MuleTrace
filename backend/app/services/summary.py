"""Case Autopilot summary service (Gemini -> Ollama -> template) with strict ID validation."""

from __future__ import annotations

import json
import os
from typing import Any

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.database.models import Alert, Evidence


def _validate_sentences(
    sentences: list[dict[str, Any]], allowed_ids: set[str]
) -> list[dict[str, Any]]:
    """Reject any sentence referencing an ID not in ``allowed_ids``."""
    cleaned: list[dict[str, Any]] = []
    for item in sentences:
        text = str(item.get("text", "")).strip()
        ids = [str(i) for i in item.get("ids", [])]
        if not text:
            continue
        unknown = [i for i in ids if i not in allowed_ids]
        if unknown:
            raise ValueError(f"Summary referenced unknown ID(s): {unknown}")
        cleaned.append({"text": text, "ids": ids})
    if not cleaned:
        raise ValueError("Summary produced no valid sentences.")
    return cleaned


def generate_case_summary(
    db: Session,
    alert_id: str,
    llm_override: Any | None = None,
) -> dict[str, Any]:
    """Generate an evidence-grounded case summary using Gemini, Ollama, or template fallback."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found.")

    ev_items = db.query(Evidence).filter(Evidence.alert_id == alert_id).all()
    txn_ids: list[str] = []
    ev_ids: list[str] = []
    for ev in ev_items:
        ev_ids.append(ev.evidence_id)
        for tid in (ev.related_transaction_ids or []):
            if tid not in txn_ids:
                txn_ids.append(tid)

    allowed_ids = set(ev_ids) | set(txn_ids) | {alert.alert_id, alert.account_id}

    # Build substitute ID map so real account IDs/names never leave to external LLM
    sub_map = {alert.account_id: "SUB_ACC_1"}
    reverse_sub = {"SUB_ACC_1": alert.account_id}
    llm_allowed_ids = set(ev_ids) | set(txn_ids) | {alert.alert_id} | set(sub_map.values())
    prompt_payload = {
        "alert_id": alert.alert_id,
        "account_sub": sub_map[alert.account_id],
        "risk_score": alert.risk_score,
        "risk_level": alert.risk_level,
        "signals": alert.signals or [],
        "evidence_ids": ev_ids,
        "transaction_ids": txn_ids[:15],
    }

    def _finish_llm(raw_sentences: list[dict[str, Any]], source: str) -> dict[str, Any]:
        validated = _validate_sentences(raw_sentences, llm_allowed_ids)
        for s in validated:
            s["ids"] = [reverse_sub.get(i, i) for i in s["ids"]]
        return {"sentences": validated, "source": source}

    # Optional injected override for testing
    if llm_override is not None:
        raw = llm_override(prompt_payload)
        return _finish_llm(raw, "gemini")

    # 1. Try Gemini if GEMINI_API_KEY is configured
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    if gemini_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent?key={gemini_key}"
            body = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    "Return JSON {\"sentences\":[{\"text\":str,\"ids\":[str]}]}. "
                                    "Use ONLY these IDs: "
                                    + json.dumps(sorted(llm_allowed_ids))
                                    + ". Evidence: "
                                    + json.dumps(prompt_payload)
                                )
                            }
                        ]
                    }
                ]
            }
            r = httpx.post(url, json=body, timeout=8.0)
            if r.status_code == 200:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if txt.startswith("```"):
                    lines = txt.splitlines()
                    if lines and lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip().startswith("```"):
                        lines = lines[:-1]
                    txt = "\n".join(lines).strip()
                parsed = json.loads(txt)
                return _finish_llm(parsed.get("sentences", []), "gemini")
        except Exception:
            pass

    # 2. Try local Ollama (localhost only)
    ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").strip()
    ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2").strip()
    try:
        r = httpx.post(
            f"{ollama_url}/api/generate",
            json={
                "model": ollama_model,
                "prompt": (
                    "Return JSON {\"sentences\":[{\"text\":str,\"ids\":[str]}]}. "
                    "Use ONLY IDs from " + json.dumps(sorted(allowed_ids))
                    + ". Data: " + json.dumps(prompt_payload)
                ),
                "stream": False,
                "format": "json",
            },
            timeout=2.0,
        )
        if r.status_code == 200:
            parsed = json.loads(r.json().get("response", "{}"))
            validated = _validate_sentences(parsed.get("sentences", []), allowed_ids)
            return {"sentences": validated, "source": "ollama"}
    except Exception:
        pass

    # 3. Deterministic template fallback
    top_signal = (alert.signals or ["Elevated behavioral risk score"])[0]
    sentences = [
        {
            "text": (
                f"Account {alert.account_id} was flagged with potential risk {int(round(alert.risk_score))}/100 "
                f"({alert.risk_level}). Primary indicator: {top_signal}"
            ),
            "ids": [alert.alert_id, *ev_ids[:2]],
        }
    ]
    if txn_ids:
        sentences.append(
            {
                "text": f"Supporting activity spans {len(txn_ids)} recorded transaction(s) requiring analyst review.",
                "ids": txn_ids[:5],
            }
        )
    return {"sentences": sentences, "source": "template"}
