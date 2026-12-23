"""v12 FULL PACK: nothing removed, workspace added."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_full_system_present():
    for rel in ("main.py", "app/server.py", "app/connectors.py",
                "app/orchestrator.py", "app/documents.py", "app/privacy.py",
                "app/deliverables.py", "app/static/index.html",
                "app/static/engine.html", "app/static/workspace.html",
                "workspace.html", "requirements.txt", "Dockerfile",
                ".github/workflows/ci.yml", "NEXT-STEPS-v12.md"):
        assert (ROOT / rel).exists(), rel
    agents = json.loads((ROOT / "app/data/agents.json").read_text())
    assert len(agents) == 84
    for a in agents:
        assert (ROOT / "skills" / a["id"] / "SKILL.md").exists(), a["id"]


def test_workspace_has_full_functionality():
    html = (ROOT / "workspace.html").read_text()
    for marker in ("Proof your command", "Approve plan", "stopBtn",
                   "agent-agency-v12-FULL-PACK.zip", "cuBase", "reUrl",
                   "Send to Slack", "Send to Telegram", "SVG card",
                   "CSV data", "1200x627", "1280x720", "api.groq.com",
                   "generativelanguage.googleapis.com", "api.monday.com",
                   "api.notion.com", "api.telegram.org"):
        assert marker in html, marker
    # no AI bar over the meeting: provider controls live in Connections
    assert html.index('id="providerSel"') > html.index('id="view-connect"')


def test_workspace_route_served():
    from fastapi.testclient import TestClient
    from app.server import app
    client = TestClient(app)
    assert client.get("/api/health").json()["version"] == "12.0.0"
    assert client.get("/workspace").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/engine").status_code == 200


def test_no_secrets_or_junk_in_pack():
    for p in ROOT.rglob("*"):
        assert p.name != ".env", p
        if p.is_file() and p.suffix in (".py", ".md", ".txt", ".html", ".json", ".yml"):
            text = p.read_text(errors="ignore")
            assert not re.search(r"gsk_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{40,}", text), p
