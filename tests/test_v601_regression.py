"""v6.0.1: legacy mixed-install crashes (KeyError 'dm' / 'guardrail')."""
from app.agents import AGENTS
from app.config import Settings
from app.orchestrator import agent_turn
from app.prompts import agent_prompt
from app.router import route


def test_design_a_post_for_today_routes_to_content_team():
    ids = [a["id"] for a in route("Design a post for today related to AI and Designers")]
    assert "content" in ids and "chief" not in ids and ids[-1] == "qa"


def test_dm_task_never_crashes_and_returns_known_agents():
    ids = [a["id"] for a in route("Send a DM to the client about the proposal")]
    assert ids and "dm" not in ids


def test_every_agent_has_guardrail():
    assert len(AGENTS) >= 66
    assert all(a.get("guardrail") for a in AGENTS)


def test_legacy_agent_without_guardrail_does_not_crash():
    legacy = {"id": "content", "name": "Content", "role": "Posts",
              "skills": [], "workflow": [], "outputs": []}
    assert "Guardrail:" in agent_turn(legacy, "Write a post", {})["lines"][-1]
    assert "GUARDRAIL:" in agent_prompt(legacy, "Write a post")
