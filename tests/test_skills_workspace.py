"""Upgraded skills, workspace setup, toggles and public cleanliness."""

import re
from pathlib import Path

from app.agents import AGENTS, BY_ID, profile_text
from app.config import Settings
from app.orchestrator import run_task
from app.workspace import load_workspace, save_workspace

ROOT = Path(__file__).resolve().parent.parent


def test_every_agent_has_upgraded_skill():
    assert len(AGENTS) >= 66
    for agent in AGENTS:
        assert len(agent["skills"]) >= 5
        assert len(agent["workflow"]) >= 5
        assert len(agent["quality_checks"]) >= 3
        assert agent["dept"] and agent["example"]
        skill = ROOT / agent["skill_file"]
        text = skill.read_text(encoding="utf-8")
        for marker in (
            "## Mission",
            "## Skills",
            "## Workflow",
            "## Quality bar",
            "## Guardrail",
            "## Output contract",
            "## Hard rules",
        ):
            assert marker in text, (agent["id"], marker)


def test_workspace_setup_skip_and_toggles(tmp_path):
    db = tmp_path / "runs.db"
    fresh = load_workspace(db)
    assert fresh["configured"] is False
    assert fresh["profile_label"] == "Sample persona"
    saved = save_workspace(
        db, company="Insignia", profile="", disabled=["outreach", "not-an-agent"]
    )
    assert saved["configured"] is True
    assert saved["company"] == "Insignia"
    assert saved["disabled"] == ["outreach"]
    settings = Settings(database_path=db)
    result = run_task("Draft an outreach email to a client", settings=settings)
    assert result["company"] == "Insignia"
    assert "outreach" not in result["team_ids"]


def test_profile_text_handles_partial_profile():
    assert "Acme" in profile_text({"company": "Acme"})
    assert profile_text({}) == "" or isinstance(profile_text({}), str)


def test_no_personal_data_or_secrets_in_package():
    banned = ["rafay", "khurshid", "zoneomics", "zeevou", "approved_by_"]
    secret = re.compile(r"gsk_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{32,}")
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in (
            ".py",
            ".md",
            ".json",
            ".txt",
            ".html",
            ".yml",
            ".toml",
            ".example",
        ):
            continue
        if "tests" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for word in banned:
            assert word not in text, (path, word)
        assert not secret.search(text), path


def test_agent_ids_are_unique_and_complete():
    assert len(BY_ID) >= 66
    assert BY_ID["qa"]["name"] == "QA Checker"
