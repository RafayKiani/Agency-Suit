"""Google Meet REST API: create a meeting space, read transcripts.

Notes (see GOOGLE_MEET.md):
- Creating a space works with a normal Google account via OAuth.
- Conference records / transcripts generally need Google Workspace with
  recording/transcription enabled by the admin, and the meeting must have
  had transcription turned on. If Google returns 403, that is why.
- There is no official Google API for your own bot to join a call and speak.
  For a live in-call bot, see meeting_bot.py (third-party, consent required).
"""

from __future__ import annotations

from ..config import Settings
from .google_auth import service


def create_space(settings: Settings | None = None) -> dict:
    settings = settings or Settings.from_env()
    meet = service("meet", "v2", settings)
    space = meet.spaces().create(body={}).execute()
    return {
        "space": space.get("name"),
        "meeting_uri": space.get("meetingUri"),
        "meeting_code": space.get("meetingCode"),
    }


def list_conference_records(
    space: str = "", settings: Settings | None = None
) -> list[dict]:
    settings = settings or Settings.from_env()
    meet = service("meet", "v2", settings)
    kwargs = {"filter": f'space.name="{space}"'} if space else {}
    response = meet.conferenceRecords().list(**kwargs).execute()
    return response.get("conferenceRecords", [])


def list_transcripts(
    conference_record: str, settings: Settings | None = None
) -> list[dict]:
    settings = settings or Settings.from_env()
    meet = service("meet", "v2", settings)
    response = (
        meet.conferenceRecords().transcripts().list(parent=conference_record).execute()
    )
    return response.get("transcripts", [])


def transcript_text(transcript_name: str, settings: Settings | None = None) -> str:
    """Flatten transcript entries into 'Speaker: text' lines for the agents."""
    settings = settings or Settings.from_env()
    meet = service("meet", "v2", settings)
    entries, page_token = [], None
    while True:
        response = (
            meet.conferenceRecords()
            .transcripts()
            .entries()
            .list(parent=transcript_name, pageToken=page_token)
            .execute()
        )
        entries.extend(response.get("transcriptEntries", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return "\n".join(
        f"{e.get('participant', 'Speaker')}: {e.get('text', '')}" for e in entries
    )
