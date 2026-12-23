"""Registry completeness and department routing (kept from v3)."""

from app.agents import AGENTS
from app.orchestrator import AGENT_CAPS
from app.router import route


def ids(task):
    return [a["id"] for a in route(task)]


def test_twenty_agents_and_caps():
    assert len(AGENTS) >= 66
    for agent in AGENTS:
        assert agent["id"] in AGENT_CAPS
    assert AGENT_CAPS["qa"] == 0


def test_departments_route():
    assert "security" in ids("My api key leaked, check the .env file")
    assert "media" in ids("Outline a moral story episode for kids")
    assert "sales" in ids("Draft a client proposal with pricing")
    assert "career" in ids("Find jobs on a portal, relocation and visa")
    assert "prompt" in ids("Optimize the agent system, make it token efficient")
    assert ids("find about Rattle")[-1] == "qa"
