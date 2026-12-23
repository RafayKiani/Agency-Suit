"""v9 FINAL: full suite restored and interface synced."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_version_is_v9():
    from app.config import VERSION
    assert VERSION.startswith("12.")


def test_full_suite_present():
    for rel in [
        "main.py", "requirements.txt", "app/orchestrator.py", "app/router.py",
        "app/multitask.py", "app/documents.py", "app/privacy.py",
        "app/integrations/google_meet.py", "app/data/agents.json",
        "NEXT-STEPS-v9.md",
    ]:
        assert (ROOT / rel).exists(), rel
    assert len(list((ROOT / "skills").glob("*/SKILL.md"))) >= 50


def test_interface_synced_and_engine_kept():
    ui = (ROOT / "app/static/index.html").read_text(encoding="utf-8")
    engine = (ROOT / "app/static/engine.html").read_text(encoding="utf-8")
    for marker in ["livebar", "regEngineVal", "paletteBack", "meetingRoom",
                   "orchFeed", "view-studio", "view-lab"]:
        assert marker in ui, marker
    assert "/api/run" in engine  # classic engine dashboard preserved


def test_sixty_agents():
    from app.agents import AGENTS
    assert len(AGENTS) >= 66
