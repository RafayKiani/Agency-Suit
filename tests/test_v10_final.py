"""v10 FINAL: results shown, live API connectors, 84 agents."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_84_agents_everywhere():
    agents = json.loads((ROOT / "app/data/agents.json").read_text())
    assert len(agents) == 84
    ids = {a["id"] for a in agents}
    for needed in ("graphic_designer", "integration_engineer", "report_generator",
                   "automation_architect", "motion_designer", "compliance"):
        assert needed in ids
    for a in agents:
        assert (ROOT / "skills" / a["id"] / "SKILL.md").exists(), a["id"]


def test_connector_catalog_covers_monday_ai_and_more():
    from app.connectors import CATALOG
    ids = {c["id"] for c in CATALOG}
    assert len(CATALOG) >= 24
    for needed in ("monday", "slack", "notion", "jira", "hubspot", "github",
                   "ai_groq", "ai_openai", "ai_gemini", "trello", "asana",
                   "clickup", "linear", "todoist", "telegram", "stripe",
                   "wordpress", "figma", "zoom", "discord", "zapier"):
        assert needed in ids, needed


def test_monday_test_uses_real_graphql_me(tmp_path, monkeypatch):
    import httpx
    from app.connectors import save_connector, test_connector

    db = tmp_path / "runs.db"
    save_connector(db, "monday", api_key="token-123", config={"board_id": "42"})

    class Resp:
        status_code = 200
        text = "{}"
        def json(self):
            return {"data": {"me": {"name": "Rafay", "email": "r@example.com"}}}

    seen = {}
    def fake_post(url, headers=None, json=None, timeout=None):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization")
        seen["query"] = json.get("query")
        return Resp()

    monkeypatch.setattr(httpx, "post", fake_post)
    res = test_connector(db, "monday")
    assert res["ok"] and "Rafay" in res["account_label"]
    assert seen["url"] == "https://api.monday.com/v2"
    assert seen["auth"] == "token-123"
    assert "me" in seen["query"]


def test_social_pack_exact_sizes_and_caption_files():
    from app.deliverables import PLATFORM_SPECS, generate_social_pack
    assert PLATFORM_SPECS["linkedin"]["width"] == 1200
    assert PLATFORM_SPECS["story"]["height"] == 1920
    assert PLATFORM_SPECS["youtube"]["width"] == 1280
    pack = generate_social_pack("AI agents for agencies", platform="linkedin",
                                brand_name="Insignia")
    assert (pack["width"], pack["height"]) == (1200, 627)
    assert pack["caption"] and pack["hashtags"] and pack["alt_text"]
    assert (ROOT / "outputs/deliverables" / pack["caption_filename"]).exists()
    assert (ROOT / "outputs/deliverables" / pack["pack_filename"]).exists()


def test_static_ui_shows_results_and_live_apis():
    html = (ROOT / "app/static/index.html").read_text()
    for marker in ("resultVault", "Result Vault", "Save &amp; test live",
                   "84 agents", "1200×627", "1080×1920", "graphic_designer",
                   "integration_engineer", "loadLiveConnectors",
                   "showResultPack", "pushToMonday"):
        assert marker in html, marker


def test_health_reports_v10_and_84_agents():
    from fastapi.testclient import TestClient
    from app.server import app
    client = TestClient(app)
    health = client.get("/api/health").json()
    assert health["version"] == "12.0.0"
    assert health["agents"] == 84
    assert "result_vault" in health["features"]
    conns = client.get("/api/connectors").json()
    assert len(conns) >= 24
    assert all("api_key" not in c or not c.get("api_key") for c in conns)
