"""Token optimizer: plan free, approve executes, QA offline, cache."""

import app.orchestrator as orch
from app.agents import BY_ID
from app.config import Settings
from app.orchestrator import execute_run, qa_check, run_task
from app.prompts import agent_prompt, extract_handoff


def fake_llm_factory(calls, prompts):
    def fake(
        prompt, settings, max_tokens=600, temperature=0.2, reasoning="low", model=None
    ):
        calls.append(max_tokens)
        prompts.append(prompt)
        text = (
            "## Result\n- Done, source https://example.com\n"
            "## Evidence / unknowns\n- UNVERIFIED: one item left\n"
            "## Handoff\nOnly this handoff goes to the next agent."
        )
        return {
            "text": text,
            "model": "fake",
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
                "estimated": False,
            },
        }

    return fake


def test_plan_spends_zero_tokens(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("the plan phase must not call the LLM")

    monkeypatch.setattr(orch, "ask_with_usage", boom)
    settings = Settings(database_path=tmp_path / "runs.db", llm_provider="groq")
    result = run_task(
        "Tailor my resume for a designer role in Dubai", settings=settings, live=True
    )
    assert result["tokens_used"] == 0
    assert result["estimate"]["est_max_total_tokens"] <= settings.token_budget
    assert (
        result["estimate"]["est_max_total_tokens"]
        < result["estimate"]["old_way_max_tokens"]
    )


def test_approve_executes_and_qa_is_offline(tmp_path, monkeypatch):
    calls, prompts = [], []
    monkeypatch.setattr(orch, "ask_with_usage", fake_llm_factory(calls, prompts))
    settings = Settings(database_path=tmp_path / "runs.db", llm_provider="groq")
    plan = run_task("find about Rattle", settings=settings)
    executed = execute_run(plan["run_id"], settings=settings, live=True)
    steps = executed["execution"]["steps"]
    qa = [s for s in steps if s["agent_id"] == "qa"][0]
    assert qa["mode"] == "offline-qa"
    assert len(calls) == len(steps) - 1  # no call for QA
    assert executed["execution"]["tokens_used"] == 150 * len(calls)
    assert all(cap <= 800 for cap in calls)
    # The next agent receives only the handoff, not the full output.
    assert "Only this handoff" in prompts[1]
    assert "Done, source" not in prompts[1]


def test_second_approve_uses_cache_zero_tokens(tmp_path, monkeypatch):
    calls, prompts = [], []
    monkeypatch.setattr(orch, "ask_with_usage", fake_llm_factory(calls, prompts))
    settings = Settings(database_path=tmp_path / "runs.db", llm_provider="groq")
    plan = run_task("find about Rattle", settings=settings)
    execute_run(plan["run_id"], settings=settings, live=True)
    first_calls = len(calls)
    again = execute_run(plan["run_id"], settings=settings, live=True)
    assert again["execution"]["cache_hit"] is True
    assert again["execution"]["tokens_used_now"] == 0
    assert len(calls) == first_calls
    plan2 = run_task("find about Rattle", settings=settings)
    reused = execute_run(plan2["run_id"], settings=settings, live=True)
    assert reused["execution"]["cache_hit"] is True
    assert len(calls) == first_calls


def test_budget_cap_skips_steps(tmp_path, monkeypatch):
    calls, prompts = [], []
    monkeypatch.setattr(orch, "ask_with_usage", fake_llm_factory(calls, prompts))
    settings = Settings(
        database_path=tmp_path / "runs.db", llm_provider="groq", token_budget=400
    )
    plan = run_task("Tailor my resume and draft an outreach email", settings=settings)
    executed = execute_run(plan["run_id"], settings=settings, live=True)
    modes = [s["mode"] for s in executed["execution"]["steps"]]
    assert "skipped-budget" in modes


def test_compact_prompt_and_handoff():
    prompt = agent_prompt(BY_ID["researcher"], "find about Rattle")
    assert len(prompt) < 2400
    assert "UNVERIFIED" in prompt and "## Handoff" in prompt
    assert "WORKFLOW:" in prompt
    out = "## Result\n- x\n## Handoff\nshort handoff"
    assert extract_handoff(out) == "short handoff"


def test_qa_check_catches_invented_claims_and_secrets():
    check = qa_check(
        "Research this company", ["Conversion rose 87%. Key: gsk_1234567890abcdef"]
    )
    assert check["verdict"] == "FIX"
    assert len(check["fixes"]) >= 2
