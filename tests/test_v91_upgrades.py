"""Tests for v9.1.0 capability, skill, router, QA, privacy & API upgrades."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from app.agents import AGENTS, BY_ID
from app.documents import extract_text
from app.orchestrator import qa_check
from app.privacy import clean_document, scan_document
from app.prompts import agent_prompt
from app.router import intent_of, route
from app.server import app
from app.skills import list_skills, load_skill, skill_prompt_capsule


def test_all_60_skills_load_and_enrich_prompts():
    skills = list_skills()
    assert len(skills) >= 66
    assert all(s["exists"] for s in skills)
    researcher = load_skill("researcher")
    assert researcher["mission"]
    assert len(researcher["quality_bar"]) >= 2
    assert researcher["handoff"]
    capsule = skill_prompt_capsule("researcher")
    assert "QUALITY BAR:" in capsule
    prompt = agent_prompt(BY_ID["researcher"], "Research Acme Corp")
    assert "QUALITY BAR:" in prompt
    assert "HANDOFF TARGET:" in prompt


def test_router_studio_deliverable_and_confidence():
    intent = intent_of("Create a letterhead for our company with our logo")
    assert intent["intent"] == "deliverable"
    assert intent["confidence"] in ("medium", "high")
    assert "studio" in intent["matched_signals"]
    team = [a["id"] for a in route("Create an invoice and proposal for our client")]
    assert "designer" in team
    assert team[-1] == "qa"


def test_qa_check_catches_placeholders_invisible_chars_and_scores():
    clean = qa_check("Write a summary", ["## Result\n- Prepared for Acme Corp (https://acme.example)."])
    assert clean["verdict"] == "PASS"
    assert clean["score"] == 100

    bad = qa_check(
        "Draft a proposal",
        ["Hello [client], here is our TBD proposal\u200b with 45% growth."],
    )
    assert bad["verdict"] == "FIX"
    assert bad["score"] < 100
    joined = " ".join(bad["fixes"]).lower()
    assert "placeholder" in joined
    assert "invisible unicode" in joined
    assert "percentage" in joined


def test_documents_extract_includes_stats():
    res = extract_text("notes.md", b"# Title\nLine one\nLine two here\n")
    assert res["readable"] is True
    assert res["lines"] == 3
    assert res["stats"] == {"words": 7, "lines": 3, "chars": len(res["text"])}


def test_privacy_html_scan_clean_and_risk_score():
    dirty_html = (
        '<html><head><meta name="author" content="AI Bot">'
        '<meta name="generator" content="ChatGPT"></head>'
        "<body><!-- internal note -->Hello\u200b world</body></html>"
    ).encode("utf-8")
    scan = scan_document("page.html", dirty_html)
    assert scan["cleanable"] is True
    assert scan["risk_score"] > 0
    assert scan["risk_level"] in ("medium", "high")
    labels = {f["label"] for f in scan["findings"]}
    assert "HTML comments" in labels
    assert "HTML meta tags" in labels
    assert "Invisible Unicode characters" in labels

    cleaned = clean_document("page.html", dirty_html)
    assert len(cleaned["after"]["findings"]) == 0
    assert cleaned["after"]["risk_score"] == 0
    assert cleaned["after"]["risk_level"] == "low"


def test_server_v91_endpoints():
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    h = health.json()
    assert h["version"] == "12.0.0"
    assert h["skills_loaded"] >= 66
    assert "skills_loader" in h["features"]

    skills_resp = client.get("/api/skills")
    assert skills_resp.status_code == 200
    assert len(skills_resp.json()) == len(AGENTS)

    one = client.get("/api/skills/designer")
    assert one.status_code == 200
    assert one.json()["id"] == "designer"

    missing = client.get("/api/skills/does_not_exist")
    assert missing.status_code == 404

    payload = base64.b64encode("<!-- secret -->Hello\u200b".encode("utf-8")).decode("ascii")
    scan_resp = client.post("/api/privacy/scan", json={"name": "test.html", "data_base64": payload})
    assert scan_resp.status_code == 200
    assert scan_resp.json()["risk_score"] > 0

    clean_resp = client.post("/api/privacy/clean", json={"name": "test.html", "data_base64": payload})
    assert clean_resp.status_code == 200
    assert clean_resp.json()["after"]["risk_score"] == 0

    run_resp = client.post("/api/run", json={"task": "Create a letterhead for Acme Corp"})
    assert run_resp.status_code == 200
    run_id = run_resp.json()["run_id"]
    retry_resp = client.post(f"/api/runs/{run_id}/retry")
    assert retry_resp.status_code == 202


def test_self_training_memory_and_orchestrator_recall(tmp_path):
    from app.config import Settings
    from app.memory import add_memory, auto_learn_from_run, delete_memory, list_memories, search_memories
    from app.orchestrator import run_task

    db = tmp_path / "mem.db"
    saved = add_memory(
        db,
        title="Pricing rule for Acme",
        content="Always quote retainer packages in USD with a 14-day payment term.",
        category="self_trained",
        tags="pricing,acme",
        agents=["sales"],
    )
    assert saved["id"] >= 1
    hits = search_memories(db, "Prepare a pricing proposal for Acme", limit=3)
    assert len(hits) == 1
    assert hits[0]["title"] == "Pricing rule for Acme"
    assert list_memories(db)[0]["hits"] == 1

    learned = auto_learn_from_run(
        db,
        "Acme onboarding plan",
        "Deliver welcome kit, kickoff call agenda, and 30-day milestone checklist.",
        agents=["pm", "qa"],
    )
    assert learned is not None and learned["category"] == "self_trained"

    plan = run_task("Prepare a pricing proposal for Acme", settings=Settings(database_path=db))
    assert any(m["title"] == "Pricing rule for Acme" for m in plan["memories_used"])
    assert delete_memory(db, saved["id"]) is True


def test_approval_gated_web_search_and_email_dispatch(tmp_path, monkeypatch):
    import sys
    import types
    from app.tools import send_email, web_search

    class FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "Heading": "Python",
                "AbstractText": "Python is a high-level programming language.",
                "AbstractURL": "https://www.python.org/",
                "RelatedTopics": [],
            }

    monkeypatch.setitem(sys.modules, "httpx", types.SimpleNamespace(get=lambda *a, **kw: FakeResp()))
    ws = web_search("Python")
    assert ws["ok"] is True
    assert ws["results"][0]["url"] == "https://www.python.org/"

    blocked = send_email("client@example.com", "Proposal", "Hello team", confirm=False, output_dir=tmp_path)
    assert blocked["ok"] is False and blocked["status"] == "approval_required"

    sent_draft = send_email("client@example.com", "Proposal", "Hello team", confirm=True, output_dir=tmp_path)
    assert sent_draft["ok"] is True
    assert sent_draft["status"] == "draft_saved"
    assert "mailto:" in sent_draft["mailto_url"]


def test_v92_memory_web_email_endpoints_and_ui_markers(tmp_path, monkeypatch):
    from app import server

    monkeypatch.setattr(server.settings, "database_path", tmp_path / "srv.db")
    client = TestClient(app)

    m_post = client.post("/api/memory", json={"title": "Tone rule", "content": "Keep proposals concise."})
    assert m_post.status_code == 200
    mid = m_post.json()["id"]

    t_post = client.post("/api/memory/train", json={"rating": "useful", "note": "Include clear timeline", "task": "Proposal"})
    assert t_post.status_code == 200

    assert len(client.get("/api/memory").json()) >= 2
    assert client.delete(f"/api/memory/{mid}").status_code == 200

    assert client.post("/api/web/search", json={"query": "test", "approved": False}).status_code == 403
    assert client.post("/api/actions/send-email", json={"to": "a@b.com", "body": "hi", "confirm": False}).status_code == 403

    from pathlib import Path
    ui = (Path(__file__).resolve().parent.parent / "app" / "static" / "index.html").read_text(encoding="utf-8")
    for marker in ("UnifiedVoice", "openAgentActivity", "activityModalBack", "renderResultCharts", "resTabs", "actionEmailSendBtn", "actionWebSearchBtn", "delivGenBtn", "trainFileInput"):
        assert marker in ui


def test_deliverables_social_prd_invoice_report_pitch_and_file_training(tmp_path, monkeypatch):
    from app import server
    from app.deliverables import (
        generate_client_pitch,
        generate_invoice,
        generate_prd_frd,
        generate_report,
        generate_social_pack,
    )

    social_li = generate_social_pack("Launch AI Workflow", platform="linkedin", brand_name="Acme")
    assert social_li["width"] == 1200 and social_li["height"] == 627
    assert 'width="1200" height="627"' in social_li["svg"]
    assert social_li["caption"] and social_li["hashtags"]

    social_ig = generate_social_pack("Launch AI Workflow", platform="instagram")
    assert social_ig["width"] == 1080 and social_ig["height"] == 1080

    prd = generate_prd_frd("Client Portal", summary="Portal for client deliverables")
    assert "FR-01" in prd["markdown"]

    inv = generate_invoice(
        "Acme Corp",
        "Website Redesign",
        items=[{"description": "Design Sprint", "qty": 2, "unit_price": 750}],
    )
    assert inv["total"] == 1500.0
    assert "1,500.00" in inv["markdown"]

    rep = generate_report("Q4 Summary", data_points=[{"label": "Leads", "value": 42}, {"label": "Calls", "value": 12}])
    assert "<svg" in rep["svg_chart"]

    pitch = generate_client_pitch("SaaS Founders", "AI Automation", calendly_url="https://calendly.com/acme/15min")
    assert "https://calendly.com/acme/15min" in pitch["markdown"]

    monkeypatch.setattr(server.settings, "database_path", tmp_path / "srv2.db")
    client = TestClient(app)

    gen_resp = client.post("/api/deliverables/generate", json={"kind": "social", "platform": "facebook", "topic": "AI Launch"})
    assert gen_resp.status_code == 200
    g = gen_resp.json()
    assert g["width"] == 1200 and g["height"] == 630
    dl = client.get(g["download_url"])
    assert dl.status_code == 200 and b"<svg" in dl.content

    file_b64 = base64.b64encode(b"# Brand Playbook\n\nAlways respond within 24 hours with a clear Calendly link.\n").decode("ascii")
    tf = client.post("/api/memory/train-file", json={"name": "playbook.md", "data_base64": file_b64})
    assert tf.status_code == 200
    assert tf.json()["chunks_trained"] >= 1
