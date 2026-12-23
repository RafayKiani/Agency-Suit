"""Intent-first routing: right team, right order, QA last, toggles."""

from app.router import intent_of, route, topic_of


def names(task, **kwargs):
    return [a["name"] for a in route(task, **kwargs)]


def test_job_task_gets_editor_and_qa():
    team = names("Find verified product designer jobs in Dubai and tailor my resume")
    assert team == ["Career Agent", "Researcher", "Analyst", "Editor", "QA Checker"]


def test_research_task_gets_full_team():
    assert names("find about Rattle") == [
        "Researcher",
        "Analyst",
        "Learning Coach",
        "QA Checker",
    ]
    assert topic_of("find about Rattle") == "Rattle"


def test_recruiter_email_is_outreach_not_design():
    team = names("Draft a recruiter email about the design role")
    assert team == ["Researcher", "Outreach Agent", "QA Checker"]


def test_design_and_content_task():
    team = names("Redesign our landing page and write a LinkedIn post about it")
    assert team == ["Landing Page Builder", "Design Agent", "Editor", "Content Agent", "QA Checker"]


def test_build_task_gets_pm_builder_qa():
    team = names("Research and build a Python booking app")
    assert team == ["Researcher", "Product Manager", "AI Builder", "QA Checker"]


def test_meeting_task_gets_pm():
    assert names("Google Meet meeting agenda and action items") == [
        "Meeting Agent",
        "Product Manager",
        "Outreach Agent",
        "QA Checker",
    ]


def test_unknown_task_falls_back_to_research_team():
    team = names("Think about something new")
    assert "Researcher" in team and "Analyst" in team
    assert team[-1] == "QA Checker"


def test_named_agent_is_forced_into_team():
    assert "Editor" in names("[Editor] tailor this resume")


def test_qa_always_speaks_last_and_team_size_is_sane():
    tasks = [
        "Plan a launch campaign",
        "Check our security and api key",
        "Build a dashboard with metrics",
        "Plan my priorities today",
        "Draft a proposal with pricing",
    ]
    for task in tasks:
        team = names(task)
        assert 2 <= len(team) <= 5
        assert team[-1] == "QA Checker"


def test_deactivated_agents_are_never_assigned():
    team = names("Draft an outreach email to a client", disabled=["outreach", "researcher"])
    assert "Outreach Agent" not in team
    assert "Researcher" not in team
    assert team[-1] == "QA Checker"


def test_people_search_intent_is_isolated():
    task = "Find Alex Morgan on LinkedIn who works at Example Labs"
    assert intent_of(task)["intent"] == "people_search"
    assert names(task) == ["Researcher", "QA Checker"]


def test_linkedin_post_is_content_but_linkedin_person_is_not():
    assert names("Write a LinkedIn post about our journey") == [
        "Content Agent",
        "Editor",
        "QA Checker",
    ]
