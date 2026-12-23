"""Workspace setup: company name, profile and agent on/off toggles.

Saved locally in outputs/workspace.json (git-ignored). First run asks
for a company or agency name, then optional profile details — or the
user skips and the sample persona is used. No account, no upload.
"""

from __future__ import annotations

import json
from pathlib import Path

from .agents import BY_ID, PROFILE

SAMPLE_PROFILE = PROFILE.get("profile", "")
DEFAULTS = {
    "company": "",
    "profile": "",
    "profile_label": "Sample persona",
    "disabled": [],
}


def workspace_path(database_path: Path) -> Path:
    return Path(database_path).parent / "workspace.json"


def load_workspace(database_path: Path) -> dict:
    path = workspace_path(database_path)
    data = dict(DEFAULTS)
    if path.exists():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                data.update({k: saved[k] for k in DEFAULTS if k in saved})
        except (OSError, ValueError):
            pass  # a broken local file must never block startup
    data["disabled"] = [d for d in data.get("disabled", []) if d in BY_ID]
    if not data["profile"]:
        data["profile"] = SAMPLE_PROFILE
        data["profile_label"] = "Sample persona"
    data["configured"] = bool(str(data["company"]).strip())
    return data


def save_workspace(
    database_path: Path,
    company: str = "",
    profile: str = "",
    profile_label: str = "",
    disabled: list[str] | None = None,
) -> dict:
    current = load_workspace(database_path)
    data = {
        "company": (company or current["company"]).strip()[:80],
        "profile": (profile or "").strip()[:20000],
        "profile_label": profile_label
        or ("Your details added" if profile else "Sample persona"),
        "disabled": [
            d
            for d in (disabled if disabled is not None else current["disabled"])
            if d in BY_ID
        ],
    }
    path = workspace_path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return load_workspace(database_path)
