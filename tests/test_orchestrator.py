"""Plan, approval gate, execution, cache and dashboard markers."""

from pathlib import Path

from app.config import Settings
from app.orchestrator import execute_run, process_transcript, run_task
from app.storage import RunStore


def settings(tmp_path):
    return Settings(database_path=tmp_path / "runs.db")


def test_offline_run_stops_at_approval_gate(tmp_path):
    result = run_task("Plan a launch campaign", settings=settings(tmp_path))
    assert result["status"] == "awaiting_approval"
    assert result["team"]
    assert result["tokens_used"] == 0 and result["llm_calls"] == 0
    assert all(step["mode"] == "plan" for step in result["steps"])
    assert result["run_id"] >= 1


def test_research_steps_carry_agent_turns(tmp_path):
    result = run_task("find about Rattle", settings=settings(tmp_path))
    assert result["team"] == ["Researcher", "Analyst", "Learning Coach", "QA Checker"]
    assert result["team_ids"] == ["researcher", "analyst", "coach", "qa"]
    assert result["topic"] == "Rattle"
    for step in result["steps"]:
        assert step["head"]
        assert len(step["lines"]) >= 3
        assert step["color"].startswith("#")
        assert step["initials"]
        assert step["skills"]
    assert "Rattle" in result["steps"][0]["lines"][0]


def test_approve_starts_execution(tmp_path):
    s = settings(tmp_path)
    result = run_task("Plan our week", settings=s)
    store = RunStore(s.database_path)
    assert store.history()[0]["status"] == "awaiting_approval"
    assert store.approve(result["run_id"]) is True
    executed = execute_run(result["run_id"], settings=s)
    assert executed["phase"] == "executed"
    assert executed["execution"]["steps"]
    assert store.history()[0]["status"] == "completed_awaiting_final_approval"
    assert "Nothing has been sent" in executed["final_result"]


def test_duplicate_warning(tmp_path):
    s = settings(tmp_path)
    run_task("Plan a launch campaign", settings=s)
    again = run_task("Plan a launch campaign", settings=s)
    assert again["duplicate_warning"] is True


def test_transcript_processing_offline():
    result = process_transcript("Decision: ship Friday. Action: Sam sends the draft.")
    assert result["team"] == [
        "Meeting Agent",
        "Product Manager",
        "Outreach Agent",
        "QA Checker",
    ]
    assert "approval" in result["approval_gate"].lower()


def test_dashboard_has_setup_toggles_and_result_flow():
    static = Path(__file__).resolve().parent.parent / "app" / "static"
    engine_html = (static / "engine.html").read_text(encoding="utf-8")
    for marker in (
        "What is your agency or company called?",
        "Skip — use sample persona",
        "Create plan — 0 tokens",
        "Approve and run",
        "Final result — ready for your approval",
        "Your agents",
        'role="switch"',
    ):
        assert marker in engine_html
    index_html = (static / "index.html").read_text(encoding="utf-8")
    for marker in (
        "What is your agency or company called?",
        "Create plan — 0 tokens",
        "Approve and run",
        "LOCAL_ENGINE",
        'role="switch"',
    ):
        assert marker in index_html
