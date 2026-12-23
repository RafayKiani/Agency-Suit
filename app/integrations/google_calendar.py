"""Create a Google Calendar event with a real Google Meet link attached."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ..config import Settings
from .google_auth import service


def create_meet_event(
    title: str,
    minutes: int = 30,
    attendees: list[str] | None = None,
    description: str = "",
    start: datetime | None = None,
    settings: Settings | None = None,
) -> dict:
    settings = settings or Settings.from_env()
    tz = ZoneInfo(settings.timezone)
    start = start or (datetime.now(tz) + timedelta(hours=1)).replace(
        minute=0, second=0, microsecond=0
    )
    if start.tzinfo is None:
        start = start.replace(tzinfo=tz)
    end = start + timedelta(minutes=minutes)
    body = {
        "summary": title,
        "description": description,
        "start": {"dateTime": start.isoformat(), "timeZone": settings.timezone},
        "end": {"dateTime": end.isoformat(), "timeZone": settings.timezone},
        "attendees": [{"email": email} for email in (attendees or [])],
        "conferenceData": {
            "createRequest": {
                "requestId": str(uuid.uuid4()),
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }
    calendar = service("calendar", "v3", settings)
    event = (
        calendar.events()
        .insert(
            calendarId="primary",
            body=body,
            conferenceDataVersion=1,
            sendUpdates="none",
        )
        .execute()
    )
    return {
        "event_id": event.get("id"),
        "html_link": event.get("htmlLink"),
        "meet_link": event.get("hangoutLink"),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "note": "sendUpdates=none: invites are NOT emailed "
        "until you choose to send them.",
    }
