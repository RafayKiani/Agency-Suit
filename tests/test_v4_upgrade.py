"""Intent isolation, clarifying questions and final results."""

from app.agents import BY_ID
from app.config import Settings
from app.orchestrator import execute_run, run_task
from app.prompts import agent_prompt
from app.router import intent_of, route


def names(task):
    return [a["name"] for a in route(task)]


def test_people_search_does_not_mix_profile_or_content():
    task = "Find Alex Morgan on LinkedIn who works at Example Labs"
    assert intent_of(task)["intent"] == "people_search"
    assert names(task) == ["Researcher", "QA Checker"]
    prompt = agent_prompt(
        BY_ID["researcher"],
        task,
        intent=intent_of(task),
        workspace={"company": "Acme", "profile": "secret profile"},
    )
    assert "Do NOT use the user profile" in prompt
    assert "secret profile" not in prompt


def test_linkedin_post_is_content_but_linkedin_person_is_not():
    assert names("Write a LinkedIn post about our journey") == [
        "Content Agent",
        "Editor",
        "QA Checker",
    ]


def test_name_only_asks_clarifying_question(tmp_path):
    settings = Settings(database_path=tmp_path / "runs.db")
    result = run_task("Find Alex Morgan", settings=settings)
    assert result["status"] == "needs_input"
    assert "company" in result["clarifying_question"]
    assert (
        execute_run(result["run_id"], settings=settings, live=False)["status"]
        == "needs_input"
    )


def test_final_result_is_built_and_saved(tmp_path):
    settings = Settings(database_path=tmp_path / "runs.db")
    plan = run_task("Find Alex Morgan on LinkedIn at Example Labs", settings=settings)
    assert plan["intent_label"] == "Find a person"
    done = execute_run(plan["run_id"], settings=settings, live=False)
    assert done["execution"]["state"] == "completed"
    assert "# Final result" in done["final_result"]
    assert "Nothing has been sent" in done["final_result"]
