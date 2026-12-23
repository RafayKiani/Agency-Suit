"""OPTIONAL live meeting bot via Recall.ai (third-party, paid).

Why this exists: Google does not provide an official API for a custom bot
to join a Google Meet call, listen and speak like a human participant. Meeting-bot
providers (Recall.ai and similar) run a real browser participant for you.

Rules before you ever run this:
1. Every participant must know a bot is recording/transcribing and consent.
2. Check your company/client policy and local recording law.
3. The bot only takes notes here. It does not speak or send anything.
4. Verify current endpoints/pricing in the provider's own docs - APIs change.
"""

from __future__ import annotations

import os

from ..config import Settings, load_dotenv


class MeetingBotError(RuntimeError):
    pass


def join_meet(
    meet_url: str, consent_confirmed: bool, settings: Settings | None = None
) -> dict:
    if not consent_confirmed:
        raise MeetingBotError(
            "Refusing to join: pass --consent only after every "
            "participant agrees to the bot."
        )
    if "meet.google.com" not in meet_url:
        raise MeetingBotError("That does not look like a Google Meet URL.")
    load_dotenv()
    api_key = os.getenv("RECALL_API_KEY")
    if not api_key:
        raise MeetingBotError(
            "RECALL_API_KEY is empty in .env. Create an account "
            "with the provider first."
        )
    try:
        import httpx
    except ImportError as exc:
        raise MeetingBotError(
            "httpx missing. Run: pip install --only-binary=:all: -r requirements.txt"
        ) from exc
    settings = settings or Settings.from_env()
    region = os.getenv("RECALL_REGION", "us-east-1")
    response = httpx.post(
        f"https://{region}.recall.ai/api/v1/bot/",
        headers={
            "Authorization": f"Token {api_key}",
            "Content-Type": "application/json",
        },
        json={"meeting_url": meet_url, "bot_name": settings.bot_name},
        timeout=60,
    )
    if response.status_code >= 400:
        raise MeetingBotError(
            f"Provider returned {response.status_code}: {response.text[:400]}"
        )
    return response.json()
