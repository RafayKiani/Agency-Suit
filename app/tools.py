"""Approval-gated external tools: live web search and email dispatch.

Nothing is searched externally or sent without explicit user approval.
"""

from __future__ import annotations

import os
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import quote_plus

from .config import PROJECT_ROOT


def web_search(query: str, max_results: int = 5) -> dict:
    """Fetch public web results via DuckDuckGo Instant Answer API (no key needed)."""
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "Write a search query first.", "results": []}
    try:
        import httpx
    except ImportError:
        return {"ok": False, "error": "httpx is not installed.", "results": []}
    try:
        resp = httpx.get(
            "https://api.duckduckgo.com/",
            params={"q": q, "format": "json", "no_html": "1", "skip_disambig": "1"},
            timeout=6.0,
            follow_redirects=True,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        return {
            "ok": False,
            "query": q,
            "error": f"Web search could not reach the internet: {exc}",
            "results": [],
        }
    results: list[dict] = []
    if data.get("AbstractText"):
        results.append(
            {
                "title": data.get("Heading") or q,
                "url": data.get("AbstractURL") or "",
                "snippet": data["AbstractText"],
            }
        )
    for topic in data.get("RelatedTopics", []) or []:
        if isinstance(topic, dict) and topic.get("Text"):
            results.append(
                {
                    "title": (topic.get("Text") or "").split(" - ")[0][:80],
                    "url": topic.get("FirstURL") or "",
                    "snippet": topic.get("Text") or "",
                }
            )
        if len(results) >= max_results:
            break
    return {
        "ok": True,
        "query": q,
        "summary": data.get("AbstractText") or (results[0]["snippet"] if results else ""),
        "results": results[:max_results],
        "source": "DuckDuckGo Instant Answer",
    }


def send_email(
    to: str,
    subject: str,
    body: str,
    confirm: bool = False,
    output_dir: Path | None = None,
) -> dict:
    """Send an email via SMTP if configured, or save a ready .eml draft.

    Refuses to send unless `confirm=True` (approval gate).
    """
    to_clean = (to or "").strip()
    subj_clean = (subject or "").strip() or "Agent Agency Deliverable"
    body_clean = (body or "").strip()
    if not to_clean or "@" not in to_clean:
        return {"ok": False, "status": "invalid_recipient", "error": "Enter a valid recipient email address."}
    if not body_clean:
        return {"ok": False, "status": "empty_body", "error": "Email body cannot be empty."}
    if not confirm:
        return {
            "ok": False,
            "status": "approval_required",
            "preview": {"to": to_clean, "subject": subj_clean, "body": body_clean[:500]},
            "error": "Explicit confirmation (confirm=true) is required before sending any email.",
        }

    msg = EmailMessage()
    sender = os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER") or "noreply@agent-agency.local"
    msg["From"] = sender
    msg["To"] = to_clean
    msg["Subject"] = subj_clean
    msg.set_content(body_clean)

    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587") or 587)

    if smtp_host and smtp_user and smtp_pass:
        try:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            return {
                "ok": True,
                "status": "sent",
                "to": to_clean,
                "subject": subj_clean,
                "note": f"Email sent via {smtp_host}.",
            }
        except Exception as exc:
            return {"ok": False, "status": "smtp_error", "error": f"SMTP send failed: {exc}"}

    # Fallback when SMTP is not configured: save .eml draft + return mailto link
    out_dir = (output_dir or (PROJECT_ROOT / "outputs" / "emails"))
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    eml_path = out_dir / f"email-{stamp}.eml"
    eml_path.write_bytes(msg.as_bytes())
    mailto = f"mailto:{quote_plus(to_clean)}?subject={quote_plus(subj_clean)}&body={quote_plus(body_clean[:1500])}"
    return {
        "ok": True,
        "status": "draft_saved",
        "to": to_clean,
        "subject": subj_clean,
        "eml_path": str(eml_path),
        "mailto_url": mailto,
        "note": "SMTP is not configured in .env; saved a ready-to-send .eml file and prepared a mailto link.",
    }
