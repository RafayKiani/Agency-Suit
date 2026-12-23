"""Real platform connectors & local API token registry (v10.0.0).

Supports AI providers (Groq/OpenAI/Gemini), Monday.com, Slack, Notion,
Jira, Trello, Asana, ClickUp, Linear, Todoist, HubSpot, GitHub, Calendly,
Airtable, Telegram, Discord, Zapier/Webhooks, Stripe, WordPress, Figma,
Zoom, and Google Drive (OAuth file).

Security:
- Stored locally in SQLite (git-ignored).
- API keys/tokens are always masked when returned by list/get APIs.
- External connection tests only run when explicitly requested by the user.
"""

from __future__ import annotations

import base64
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import PROJECT_ROOT

CATALOG: list[dict] = [
    {
        "id": "monday",
        "name": "Monday.com",
        "category": "Project Management",
        "auth_type": "api_key",
        "fields": ["api_key", "board_id"],
        "help": "Monday.com Profile → Developers → My Access Tokens.",
    },
    {
        "id": "slack",
        "name": "Slack",
        "category": "Messaging",
        "auth_type": "bearer",
        "fields": ["api_key"],
        "help": "Bot User OAuth Token (xoxb-...) from api.slack.com/apps.",
    },
    {
        "id": "notion",
        "name": "Notion",
        "category": "Knowledge",
        "auth_type": "bearer",
        "fields": ["api_key"],
        "help": "Internal Integration Secret from notion.so/my-integrations.",
    },
    {
        "id": "jira",
        "name": "Jira",
        "category": "Project Management",
        "auth_type": "basic",
        "fields": ["base_url", "email", "api_key"],
        "help": "Atlassian base URL, account email, and API token.",
    },
    {
        "id": "hubspot",
        "name": "HubSpot CRM",
        "category": "CRM",
        "auth_type": "bearer",
        "fields": ["api_key"],
        "help": "Private App Access Token from HubSpot Settings → Integrations.",
    },
    {
        "id": "github",
        "name": "GitHub",
        "category": "Engineering",
        "auth_type": "bearer",
        "fields": ["api_key"],
        "help": "Personal Access Token from GitHub Settings → Developer settings.",
    },
    {
        "id": "calendly",
        "name": "Calendly",
        "category": "Scheduling",
        "auth_type": "bearer",
        "fields": ["api_key", "booking_url"],
        "help": "Personal Access Token and/or your public Calendly booking URL.",
    },
    {
        "id": "airtable",
        "name": "Airtable",
        "category": "Database",
        "auth_type": "bearer",
        "fields": ["api_key"],
        "help": "Personal Access Token from airtable.com/create/tokens.",
    },
    {
        "id": "zapier",
        "name": "Zapier / Webhook",
        "category": "Automation",
        "auth_type": "webhook",
        "fields": ["webhook_url"],
        "help": "Catch Hook URL from Zapier, Make, n8n, or your own API.",
    },
    {
        "id": "discord",
        "name": "Discord",
        "category": "Messaging",
        "auth_type": "webhook",
        "fields": ["webhook_url"],
        "help": "Channel Settings → Integrations → Webhooks URL.",
    },
    {
        "id": "google_drive",
        "name": "Google Drive / Workspace",
        "category": "Knowledge",
        "auth_type": "oauth_file",
        "fields": [],
        "help": "Place OAuth credentials at credentials/credentials.json.",
    },

    {"id": "ai_groq", "name": "Groq AI", "category": "AI", "auth_type": "bearer", "fields": ["api_key"], "help": "Groq Console -> API Keys (gsk_...)."},
    {"id": "ai_openai", "name": "OpenAI", "category": "AI", "auth_type": "bearer", "fields": ["api_key"], "help": "OpenAI Platform -> API keys (sk-...)."},
    {"id": "ai_gemini", "name": "Google Gemini", "category": "AI", "auth_type": "api_key", "fields": ["api_key"], "help": "Google AI Studio -> Get API key."},
    {"id": "trello", "name": "Trello", "category": "Project Management", "auth_type": "api_key", "fields": ["api_key", "token"], "help": "Trello Power-Ups admin -> API key + token."},
    {"id": "asana", "name": "Asana", "category": "Project Management", "auth_type": "bearer", "fields": ["api_key"], "help": "Asana Settings -> Apps -> Personal access token."},
    {"id": "clickup", "name": "ClickUp", "category": "Project Management", "auth_type": "api_key", "fields": ["api_key"], "help": "ClickUp Settings -> Apps -> API Token."},
    {"id": "linear", "name": "Linear", "category": "Project Management", "auth_type": "api_key", "fields": ["api_key"], "help": "Linear Settings -> API -> Personal API keys."},
    {"id": "todoist", "name": "Todoist", "category": "Project Management", "auth_type": "bearer", "fields": ["api_key"], "help": "Todoist Settings -> Integrations -> Developer token."},
    {"id": "telegram", "name": "Telegram Bot", "category": "Messaging", "auth_type": "api_key", "fields": ["api_key"], "help": "Create a bot with @BotFather and paste its token."},
    {"id": "stripe", "name": "Stripe", "category": "Commerce", "auth_type": "bearer", "fields": ["api_key"], "help": "Stripe Dashboard -> Developers -> restricted read-only key."},
    {"id": "wordpress", "name": "WordPress", "category": "Web", "auth_type": "basic", "fields": ["base_url", "username", "api_key"], "help": "Site URL + username + Application Password."},
    {"id": "figma", "name": "Figma", "category": "Design", "auth_type": "api_key", "fields": ["api_key"], "help": "Figma Settings -> Security -> Personal access tokens."},
    {"id": "zoom", "name": "Zoom", "category": "Meetings", "auth_type": "bearer", "fields": ["api_key"], "help": "Zoom Marketplace Server-to-Server OAuth access token."},
]

CATALOG_BY_ID = {c["id"]: c for c in CATALOG}


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS connectors (
            id TEXT PRIMARY KEY,
            api_key TEXT NOT NULL DEFAULT '',
            config_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL DEFAULT 'disconnected',
            account_label TEXT NOT NULL DEFAULT '',
            last_checked TEXT NOT NULL DEFAULT '',
            last_error TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        )
        """
    )
    return conn


def mask_secret(secret: str) -> str:
    s = (secret or "").strip()
    if not s:
        return ""
    if len(s) <= 6:
        return "••••"
    return s[:3] + "••••" + s[-4:]


def _row_to_public(meta: dict, row: sqlite3.Row | None) -> dict:
    if row is None:
        return {
            **meta,
            "connected": False,
            "status": "disconnected",
            "has_key": False,
            "key_preview": "",
            "config": {},
            "account_label": "",
            "last_checked": "",
            "last_error": "",
        }
    cfg = json.loads(row["config_json"] or "{}")
    return {
        **meta,
        "connected": row["status"] in ("connected", "configured"),
        "status": row["status"],
        "has_key": bool(row["api_key"]),
        "key_preview": mask_secret(row["api_key"]),
        "config": cfg,
        "account_label": row["account_label"],
        "last_checked": row["last_checked"],
        "last_error": row["last_error"],
    }


def list_connectors(db_path: Path) -> list[dict]:
    with _connect(db_path) as conn:
        rows = {r["id"]: r for r in conn.execute("SELECT * FROM connectors").fetchall()}
    return [_row_to_public(meta, rows.get(meta["id"])) for meta in CATALOG]


def get_connector_secret(db_path: Path, connector_id: str) -> tuple[str, dict]:
    """Internal helper: returns raw (api_key, config) for making live API calls."""
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM connectors WHERE id = ?", (connector_id,)).fetchone()
    if row is None:
        return "", {}
    return row["api_key"], json.loads(row["config_json"] or "{}")


def save_connector(
    db_path: Path,
    connector_id: str,
    api_key: str | None = None,
    config: dict | None = None,
) -> dict:
    cid = (connector_id or "").lower().strip()
    if cid not in CATALOG_BY_ID:
        raise ValueError(f"Unknown connector: {cid}")
    meta = CATALOG_BY_ID[cid]
    now = datetime.now(timezone.utc).isoformat()
    existing_key, existing_cfg = get_connector_secret(db_path, cid)
    new_key = existing_key if (api_key is None or api_key == "") else api_key.strip()
    new_cfg = dict(existing_cfg)
    if config:
        for k, v in config.items():
            if v is not None and str(v).strip() != "":
                new_cfg[k] = str(v).strip()
    status = "configured" if (new_key or new_cfg.get("webhook_url") or new_cfg.get("booking_url")) else "disconnected"
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO connectors (id, api_key, config_json, status, account_label, last_checked, last_error, updated_at)
            VALUES (?, ?, ?, ?, '', '', '', ?)
            ON CONFLICT(id) DO UPDATE SET
                api_key = excluded.api_key,
                config_json = excluded.config_json,
                status = excluded.status,
                updated_at = excluded.updated_at
            """,
            (cid, new_key, json.dumps(new_cfg), status, now),
        )
        row = conn.execute("SELECT * FROM connectors WHERE id = ?", (cid,)).fetchone()
    return _row_to_public(meta, row)


def delete_connector(db_path: Path, connector_id: str) -> bool:
    cid = (connector_id or "").lower().strip()
    with _connect(db_path) as conn:
        cur = conn.execute("DELETE FROM connectors WHERE id = ?", (cid,))
        return cur.rowcount > 0


def _update_status(db_path: Path, cid: str, status: str, account_label: str = "", error: str = "") -> None:
    now = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        conn.execute(
            """
            UPDATE connectors
            SET status = ?, account_label = ?, last_checked = ?, last_error = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, account_label[:160], now, error[:300], now, cid),
        )


def test_connector(db_path: Path, connector_id: str) -> dict:
    """Verify a stored connector against its real platform API."""
    cid = (connector_id or "").lower().strip()
    if cid not in CATALOG_BY_ID:
        raise ValueError(f"Unknown connector: {cid}")
    api_key, cfg = get_connector_secret(db_path, cid)

    if cid == "google_drive":
        cred = PROJECT_ROOT / "credentials" / "credentials.json"
        if cred.exists():
            _update_status(db_path, cid, "connected", "credentials.json found")
            return {"ok": True, "id": cid, "status": "connected", "account_label": "credentials.json found"}
        save_connector(db_path, cid)
        _update_status(db_path, cid, "error", "", "Missing credentials/credentials.json")
        return {"ok": False, "id": cid, "status": "error", "error": "Place credentials/credentials.json first."}

    if cid in ("zapier", "discord"):
        url = cfg.get("webhook_url", "")
        if not url.startswith("http"):
            return {"ok": False, "id": cid, "status": "error", "error": "Save a valid webhook URL first."}
        try:
            import httpx as _httpx
            payload = ({"content": "Agent Agency connection test ✓"} if cid == "discord"
                       else {"event": "connection_test", "source": "Agent Agency v10"})
            resp = _httpx.post(url, json=payload, timeout=8.0)
            if resp.status_code not in (200, 201, 202, 204):
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"Webhook HTTP {resp.status_code}"}
        except Exception as exc:
            _update_status(db_path, cid, "error", "", str(exc)[:200])
            return {"ok": False, "id": cid, "status": "error", "error": f"Webhook test failed: {exc}"}
        _update_status(db_path, cid, "connected", "Test message delivered")
        return {"ok": True, "id": cid, "status": "connected", "account_label": "Test message delivered"}

    if cid == "calendly" and not api_key and cfg.get("booking_url"):
        _update_status(db_path, cid, "connected", cfg["booking_url"])
        return {"ok": True, "id": cid, "status": "connected", "account_label": cfg["booking_url"]}

    if not api_key:
        return {"ok": False, "id": cid, "status": "error", "error": "Enter and save an API key/token first."}

    try:
        import httpx
    except ImportError:
        return {"ok": False, "id": cid, "status": "error", "error": "httpx is not installed."}

    try:
        if cid == "monday":
            resp = httpx.post(
                "https://api.monday.com/v2",
                headers={"Authorization": api_key, "Content-Type": "application/json"},
                json={"query": "query { me { name email } }"},
                timeout=8.0,
            )
            data = resp.json()
            if resp.status_code != 200 or data.get("errors"):
                err = str(data.get("errors") or resp.text)[:200]
                _update_status(db_path, cid, "error", "", err)
                return {"ok": False, "id": cid, "status": "error", "error": f"Monday.com rejected token: {err}"}
            me = (data.get("data") or {}).get("me") or {}
            label = f"{me.get('name', 'Monday User')} ({me.get('email', '')})".strip()
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}

        if cid == "slack":
            resp = httpx.post(
                "https://slack.com/api/auth.test",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=8.0,
            )
            data = resp.json()
            if not data.get("ok"):
                err = data.get("error", "auth_failed")
                _update_status(db_path, cid, "error", "", err)
                return {"ok": False, "id": cid, "status": "error", "error": f"Slack error: {err}"}
            label = f"{data.get('user', '')} @ {data.get('team', 'Slack')}".strip()
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}

        if cid == "notion":
            resp = httpx.get(
                "https://api.notion.com/v1/users/me",
                headers={"Authorization": f"Bearer {api_key}", "Notion-Version": "2022-06-28"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"Notion HTTP {resp.status_code}"}
            data = resp.json()
            label = data.get("name") or data.get("type") or "Notion Connected"
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}

        if cid == "jira":
            base = cfg.get("base_url", "").rstrip("/")
            email = cfg.get("email", "")
            if not base or not email:
                return {"ok": False, "id": cid, "status": "error", "error": "Jira requires base_url and email."}
            token = base64.b64encode(f"{email}:{api_key}".encode("utf-8")).decode("ascii")
            resp = httpx.get(
                f"{base}/rest/api/3/myself",
                headers={"Authorization": f"Basic {token}", "Accept": "application/json"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"Jira HTTP {resp.status_code}"}
            label = resp.json().get("displayName") or email
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}

        if cid == "github":
            resp = httpx.get(
                "https://api.github.com/user",
                headers={"Authorization": f"Bearer {api_key}", "Accept": "application/vnd.github+json"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"GitHub HTTP {resp.status_code}"}
            label = resp.json().get("login") or "GitHub User"
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}

        if cid == "hubspot":
            resp = httpx.get(
                "https://api.hubapi.com/crm/v3/objects/contacts?limit=1",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"HubSpot HTTP {resp.status_code}"}
            _update_status(db_path, cid, "connected", "HubSpot CRM Connected")
            return {"ok": True, "id": cid, "status": "connected", "account_label": "HubSpot CRM Connected"}

        if cid == "calendly":
            resp = httpx.get(
                "https://api.calendly.com/users/me",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"Calendly HTTP {resp.status_code}"}
            res = resp.json().get("resource") or {}
            label = res.get("scheduling_url") or res.get("name") or "Calendly Connected"
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}

        if cid == "airtable":
            resp = httpx.get(
                "https://api.airtable.com/v0/meta/whoami",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=8.0,
            )
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"Airtable HTTP {resp.status_code}"}
            label = resp.json().get("id") or "Airtable Connected"
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}


        simple_specs = {
            "ai_groq": ("GET", "https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {api_key}"}, None, "Groq models reachable"),
            "ai_openai": ("GET", "https://api.openai.com/v1/models", {"Authorization": f"Bearer {api_key}"}, None, "OpenAI models reachable"),
            "ai_gemini": ("GET", "https://generativelanguage.googleapis.com/v1beta/models", {"x-goog-api-key": api_key}, None, "Gemini models reachable"),
            "trello": ("GET", "https://api.trello.com/1/members/me", {"Authorization": 'OAuth oauth_consumer_key="' + api_key + '", oauth_token="' + cfg.get("token", "") + '"'}, None, "Trello connected"),
            "asana": ("GET", "https://app.asana.com/api/1.0/users/me", {"Authorization": f"Bearer {api_key}"}, None, "Asana connected"),
            "clickup": ("GET", "https://api.clickup.com/api/v2/user", {"Authorization": api_key}, None, "ClickUp connected"),
            "linear": ("POST", "https://api.linear.app/graphql", {"Authorization": api_key, "Content-Type": "application/json"}, {"query": "query { viewer { name email } }"}, "Linear connected"),
            "todoist": ("GET", "https://api.todoist.com/rest/v2/projects", {"Authorization": f"Bearer {api_key}"}, None, "Todoist connected"),
            "telegram": ("GET", f"https://api.telegram.org/bot{api_key}/getMe", {}, None, "Telegram bot connected"),
            "stripe": ("GET", "https://api.stripe.com/v1/balance", {"Authorization": f"Bearer {api_key}"}, None, "Stripe account reachable"),
            "figma": ("GET", "https://api.figma.com/v1/me", {"X-Figma-Token": api_key}, None, "Figma connected"),
            "zoom": ("GET", "https://api.zoom.us/v2/users/me", {"Authorization": f"Bearer {api_key}"}, None, "Zoom connected"),
        }
        if cid == "wordpress":
            base = cfg.get("base_url", "").rstrip("/")
            user = cfg.get("username", "")
            if not base or not user:
                return {"ok": False, "id": cid, "status": "error", "error": "WordPress requires base_url and username."}
            token = base64.b64encode(f"{user}:{api_key}".encode()).decode()
            simple_specs["wordpress"] = ("GET", f"{base}/wp-json/wp/v2/users/me", {"Authorization": f"Basic {token}"}, None, "WordPress connected")
        if cid in simple_specs:
            method, url, headers, payload, label = simple_specs[cid]
            resp = httpx.request(method, url, headers=headers, json=payload, timeout=8.0)
            if resp.status_code != 200:
                _update_status(db_path, cid, "error", "", f"HTTP {resp.status_code}")
                return {"ok": False, "id": cid, "status": "error", "error": f"{cid} HTTP {resp.status_code}"}
            _update_status(db_path, cid, "connected", label)
            return {"ok": True, "id": cid, "status": "connected", "account_label": label}
    except Exception as exc:
        err = str(exc)[:200]
        _update_status(db_path, cid, "error", "", err)
        return {"ok": False, "id": cid, "status": "error", "error": f"Connection test failed: {err}"}

    return {"ok": False, "id": cid, "status": "error", "error": "Unsupported connector."}


def monday_create_item(
    db_path: Path,
    item_name: str,
    board_id: str = "",
) -> dict:
    """Push a real task/deliverable item into a Monday.com board via GraphQL."""
    api_key, cfg = get_connector_secret(db_path, "monday")
    if not api_key:
        return {"ok": False, "error": "Connect Monday.com with your API token first."}
    bid = (board_id or cfg.get("board_id", "")).strip()
    if not bid or not bid.isdigit():
        return {"ok": False, "error": "Provide a numeric Monday.com board_id."}
    try:
        import httpx

        query = "mutation ($board_id: ID!, $name: String!) { create_item (board_id: $board_id, item_name: $name) { id name } }"
        resp = httpx.post(
            "https://api.monday.com/v2",
            headers={"Authorization": api_key, "Content-Type": "application/json"},
            json={"query": query, "variables": {"board_id": bid, "name": item_name[:200]}},
            timeout=10.0,
        )
        data = resp.json()
        if resp.status_code != 200 or data.get("errors"):
            return {"ok": False, "error": str(data.get("errors") or resp.text)[:240]}
        item = (data.get("data") or {}).get("create_item") or {}
        return {"ok": True, "item": item}
    except Exception as exc:
        return {"ok": False, "error": f"Monday.com create_item failed: {exc}"}
