"""Skill loader for Agent Agency: reads skills/<agent>/SKILL.md files.

Connects the 60 Markdown skill definitions on disk directly to prompt
generation, the dashboard API, and CLI inspection without adding bloat
to the token budget.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path

from .agents import AGENTS, BY_ID

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"

_SECTION_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    meta: dict[str, str] = {}
    match = _FRONTMATTER_RE.match(raw)
    if not match:
        return meta, raw
    for line in match.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip()
    return meta, raw[match.end() :]


def _parse_sections(body: str) -> dict[str, str]:
    matches = list(_SECTION_RE.finditer(body))
    sections: dict[str, str] = {}
    for idx, m in enumerate(matches):
        heading = m.group(1).strip().lower()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        sections[heading] = body[start:end].strip()
    return sections


def _bullets(text: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        cleaned = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", line).strip()
        if cleaned:
            out.append(cleaned)
    return out


@functools.lru_cache(maxsize=128)
def load_skill(agent_id: str) -> dict:
    """Load and parse skills/<agent_id>/SKILL.md. Safe if missing."""
    agent = BY_ID.get(agent_id, {})
    rel = agent.get("skill_file") or f"skills/{agent_id}/SKILL.md"
    path = ROOT / rel
    if not path.exists():
        return {
            "id": agent_id,
            "name": agent.get("name", agent_id),
            "exists": False,
            "path": rel,
            "mission": agent.get("mission", ""),
            "skills": list(agent.get("skills", [])),
            "inputs": [],
            "workflow": list(agent.get("workflow", [])),
            "outputs": list(agent.get("outputs", [])),
            "tools": "",
            "quality_bar": list(agent.get("quality_checks", [])),
            "guardrail": agent.get("guardrail", ""),
            "handoff": "",
            "when_to_use": agent.get("example", ""),
        }
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    sec = _parse_sections(body)
    return {
        "id": agent_id,
        "name": meta.get("title") or agent.get("name", agent_id),
        "department": meta.get("department") or agent.get("dept", ""),
        "version": meta.get("version", "6.0.0"),
        "exists": True,
        "path": rel,
        "mission": sec.get("mission", agent.get("mission", "")),
        "skills": _bullets(sec.get("skills", "")) or list(agent.get("skills", [])),
        "when_to_use": sec.get("when to use this agent", agent.get("example", "")),
        "inputs": _bullets(sec.get("inputs", "")),
        "workflow": _bullets(sec.get("workflow", "")) or list(agent.get("workflow", [])),
        "outputs": _bullets(sec.get("outputs", "")) or list(agent.get("outputs", [])),
        "tools": sec.get("tools", ""),
        "quality_bar": _bullets(sec.get("quality bar", "")) or list(agent.get("quality_checks", [])),
        "guardrail": sec.get("guardrail", agent.get("guardrail", "")),
        "handoff": sec.get("handoff", ""),
    }


def list_skills() -> list[dict]:
    """Return parsed skill metadata for all registered agents."""
    return [load_skill(a["id"]) for a in AGENTS]


def skill_prompt_capsule(agent_id: str) -> str:
    """Compact one-line quality bar + handoff from SKILL.md for LLM prompts."""
    skill = load_skill(agent_id)
    parts: list[str] = []
    if skill.get("quality_bar"):
        parts.append("QUALITY BAR: " + "; ".join(skill["quality_bar"][:3]))
    if skill.get("handoff"):
        parts.append("HANDOFF TARGET: " + skill["handoff"][:140])
    return "\n".join(parts)
