"""Google OAuth (desktop flow). See GOOGLE_MEET.md for one-time setup."""

from __future__ import annotations

from ..config import Settings

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/meetings.space.created",
    "https://www.googleapis.com/auth/meetings.space.readonly",
]


class GoogleSetupError(RuntimeError):
    pass


def get_credentials(settings: Settings):
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise GoogleSetupError(
            "Google libraries are missing. Use a Python 3.12/3.13 "
            "virtual environment and run: pip install "
            "--only-binary=:all: -r requirements-google.txt "
            "(see SETUP.md)."
        ) from exc
    creds = None
    if settings.google_token_file.exists():
        creds = Credentials.from_authorized_user_file(
            str(settings.google_token_file), SCOPES
        )
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not settings.google_credentials_file.exists():
            raise GoogleSetupError(
                f"No credentials at {settings.google_credentials_file}. "
                "Follow GOOGLE_MEET.md: create an OAuth desktop client "
                "in Google Cloud Console, download the JSON and save "
                "it there."
            )
        flow = InstalledAppFlow.from_client_secrets_file(
            str(settings.google_credentials_file), SCOPES
        )
        creds = flow.run_local_server(port=0)
    settings.google_token_file.parent.mkdir(parents=True, exist_ok=True)
    settings.google_token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def service(name: str, version: str, settings: Settings):
    from googleapiclient.discovery import build

    return build(name, version, credentials=get_credentials(settings))
