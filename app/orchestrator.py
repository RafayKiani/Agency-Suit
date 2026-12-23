"""Two-phase orchestrator: plan free, approve, then work.

Phase 1 PLAN (0 tokens, always): deterministic routing builds the team,
each step deliverable and a token-budget estimate. No LLM is called, so
a bad plan costs nothing and can be edited first.

Phase 2 EXECUTE (only after approval): agents work one by one with
compact prompts, per-agent output caps, handoff-only context, a hard
per-run token budget, partial-progress saving, cache reuse, and QA as
deterministic code (0 tokens).

Quality contract for every live agent: Result / Evidence-unknowns /
Handoff, official sources or UNVERIFIED, invent nothing.
"""

from __future__ import annotations

import re

from .agents import AGENTS, BY_ID
from .documents import attachments_context
from .config import Settings
from .llm import LLMError, ask_with_usage, estimate_tokens
from .memory import auto_learn_from_run, search_memories
from .prompts import agent_prompt, extract_handoff
from .router import flags_of, intent_of, route, topic_of
from .storage import RunStore
from .workspace import load_workspace

# Per-agent output caps (balanced mode). QA is code, not an LLM call.
AGENT_CAPS = {
    "researcher": 550,
    "analyst": 420,
    "editor": 650,
    "outreach": 450,
    "designer": 700,
    "pm": 650,
    "builder": 800,
    "content": 550,
    "coach": 500,
    "chief": 400,
    "career": 550,
    "sales": 550,
    "finance": 450,
    "security": 400,
    "devops": 650,
    "meeting": 500,
    "media": 700,
    "data": 550,
    "prompt": 600,
    "qa": 0,
}
# Every specialist gets a sensible default cap (QA stays 0: code check).
for _agent in AGENTS:
    AGENT_CAPS.setdefault(_agent["id"], 550)
AGENT_CAPS["qa"] = 0

AGENT_REASONING = {
    "researcher": "medium",
    "analyst": "medium",
    "pm": "medium",
    "builder": "medium",
}
CREATIVE = {"editor", "outreach", "content", "sales", "media"}
FAST_OK = {"editor", "outreach", "content", "coach", "chief", "meeting", "finance"}
OLD_CAP = 1400  # previous per-agent cap, kept for cost comparison

HEADS = {
    "researcher": "I verify the facts first — no guessing.",
    "analyst": "I turn facts into a decision.",
    "editor": "Clear, honest writing, tailored to the reader.",
    "outreach": "I draft the message; you decide whether to send it.",
    "designer": "I audit the experience and rank the fixes.",
    "pm": "I turn the idea into a shippable plan.",
    "builder": "A working prototype, not a paper plan.",
    "content": "Real work, told as a story worth reading.",
    "coach": "Direction first, then depth.",
    "chief": "Priorities, follow-ups and blockers, in order.",
    "career": "Verified roles and honest fit checks.",
    "sales": "A clear offer: scope, price, timeline, next step.",
    "finance": "Money kept clear, unknowns labelled.",
    "security": "Risks by severity, with exact fixes.",
    "devops": "Safe release, with a rollback path.",
    "meeting": "Decisions, owners and deadlines.",
    "media": "An episode people happily watch again.",
    "data": "Success defined in numbers.",
    "prompt": "Prompts with tests, not hope.",
    "qa": "The final check is mine — if something is wrong, I stop it.",
}


def cap_for(agent_id: str, settings: Settings) -> int:
    return int(AGENT_CAPS.get(agent_id, 500) * settings.cap_multiplier)


def agent_turn(
    agent: dict,
    task: str,
    flags: dict | None = None,
    intent: dict | None = None,
    workspace: dict | None = None,
) -> dict:
    """What this agent will do: one headline plus clear action lines."""
    topic = topic_of(task)
    company = str((workspace or {}).get("company") or "your company")
    if agent["id"] == "researcher" and (intent or {}).get("intent") == "people_search":
        return {
            "head": "I verify the exact person — no wrong matches.",
            "lines": [
                f'Search lock: "{topic}". Company spelling is checked as well.',
                "Only an exact public profile URL, current title, "
                "company and location, with evidence.",
                "Your profile and company stay out of this task.",
                "If an exact match cannot be confirmed, the result "
                "is UNVERIFIED — never a guess.",
            ],
        }
    lines = [f'Focus: "{topic}" for {company}.']
    lines += list(agent.get("workflow", []))[:3]
    lines.append("Deliverable: " + "; ".join(agent.get("outputs", [])) + ".")
    lines.append("Guardrail: " + agent.get(
            "guardrail",
            "Invent nothing, label unverified claims, and never send, "
            "post or pay without explicit final approval.",
        ))
    return {"head": HEADS.get(agent["id"], agent.get("mission", agent.get("role", ""))), "lines": lines}


def _step(
    agent: dict,
    task: str,
    flags: dict,
    settings: Settings,
    output: str | None = None,
    mode: str = "plan",
    usage: dict | None = None,
    model: str = "",
    intent: dict | None = None,
    workspace: dict | None = None,
) -> dict:
    turn = agent_turn(agent, task, flags, intent, workspace)
    return {
        "agent_id": agent["id"],
        "agent": agent["name"],
        "role": agent["role"],
        "dept": agent.get("dept", ""),
        "color": agent.get("color", "#0e7c66"),
        "initials": agent.get("initials", agent["name"][:2].upper()),
        "skills": agent.get("skills", []),
        "deliver": agent.get("outputs", []),
        "guardrail": agent.get(
            "guardrail",
            "Invent nothing, label unverified claims, and never send, "
            "post or pay without explicit final approval.",
        ),
        "head": turn["head"],
        "lines": turn["lines"],
        "prompt": agent_prompt(agent, task, intent=intent, workspace=workspace),
        "output": output,
        "mode": mode,
        "token_cap": cap_for(agent["id"], settings),
        "usage": usage,
        "model": model,
    }


def plan_estimate(
    team: list[dict],
    task: str,
    settings: Settings,
    intent: dict | None = None,
    workspace: dict | None = None,
) -> dict:
    """Worst-case token estimate shown before approval. 0 spent yet."""
    live = [a for a in team if cap_for(a["id"], settings) > 0]
    est_input = sum(
        estimate_tokens(agent_prompt(a, task, intent=intent, workspace=workspace)) + 80
        for a in live
    )  # + handoff allowance
    est_output = sum(cap_for(a["id"], settings) for a in live)
    old = len(team) * (OLD_CAP + 750)
    return {
        "live_calls": len(live),
        "qa_calls": 0,
        "est_input_tokens": est_input,
        "est_max_output_tokens": est_output,
        "est_max_total_tokens": min(est_input + est_output, settings.token_budget),
        "budget": settings.token_budget,
        "quality_mode": settings.quality_mode,
        "old_way_max_tokens": old,
    }


def _result_section(output: str) -> str:
    """Extract only ## Result so the final panel stays short and clear."""
    if not output:
        return ""
    text = output.strip()
    if "## Result" in text:
        text = text.split("## Result", 1)[1]
    for marker in ("## Evidence", "## Handoff"):
        if marker in text:
            text = text.split(marker, 1)[0]
    return text.strip()


def build_final_result(result: dict) -> str:
    """One clear final answer above the detailed agent transcript."""
    execution = result.get("execution") or {}
    steps = execution.get("steps") or []
    if not steps:
        return ""
    company = result.get("company") or ""
    title = result.get("topic") or result.get("task", "")
    lines = [f"# Final result — {title}", ""]
    if company:
        lines += [f"Prepared for **{company}**.", ""]
    for step in steps:
        if step.get("agent_id") == "qa":
            continue
        body = _result_section(step.get("output") or "")
        if body:
            lines += [f"## {step.get('agent', 'Agent')}", body, ""]
    qa = result.get("qa") or {}
    if qa:
        lines += [f"## QA Checker: {qa.get('verdict', '-')}"]
        lines += [f"- FIX: {x}" for x in qa.get("fixes", [])]
        lines += [f"- PASS: {x}" for x in qa.get("passes", [])]
        lines.append("")
    lines.append(
        "Nothing has been sent, submitted or posted. Final approval is still yours."
    )
    return "\n".join(lines).strip()


def run_task(
    task: str,
    settings: Settings | None = None,
    live: bool = False,
    save: bool = True,
    disabled: list[str] | None = None,
    workspace: dict | None = None,
    attachments: list[dict] | None = None,
) -> dict:
    """Phase 1: build the plan. Never calls the LLM (0 tokens)."""
    settings = settings or Settings.from_env()
    workspace = workspace or load_workspace(settings.database_path)
    if disabled is None:
        disabled = workspace.get("disabled", [])
    task = task.strip()
    team = route(task, disabled=disabled)
    flags = flags_of(task)
    intent = intent_of(task)
    store = RunStore(settings.database_path)
    memories = (
        []
        if intent.get("no_profile")
        else search_memories(settings.database_path, task, limit=3)
    )
    company = str(workspace.get("company") or "")
    result = {
        "task": task,
        "topic": topic_of(task),
        "company": company,
        "profile_label": workspace.get("profile_label", "Sample persona"),
        "memories_used": [
            {"id": m["id"], "title": m["title"], "category": m["category"]}
            for m in memories
        ],
        "team": [a["name"] for a in team],
        "team_ids": [a["id"] for a in team],
        "attachments": [
            {
                "name": str(a.get("name") or "file"),
                "kind": str(a.get("kind") or ""),
                "words": int(a.get("words") or 0),
                "text": str(a.get("text") or "")[:20000],
            }
            for a in (attachments or [])
        ],
        "disabled": list(disabled),
        "duplicate_warning": store.seen_before(task),
        "intent": intent,
        "intent_label": intent["label"],
        "routing_reason": intent["reason"],
        "clarifying_question": intent.get("clarifying_question", ""),
        "steps": [
            _step(a, task, flags, settings, intent=intent, workspace=workspace)
            for a in team
        ],
        "phase": "plan",
        "tokens_used": 0,
        "llm_calls": 0,
        "estimate": plan_estimate(team, task, settings, intent, workspace),
        "quality_gates": [
            "Every fact carries an official source, or is labelled UNVERIFIED",
            "QA code-check: duplicates, secrets, invented claims (0 tokens)",
            "The final draft is never sent without your approval",
        ],
        "approval_gate": (
            (
                "One question first: "
                + intent["clarifying_question"]
                + " No tokens have been spent."
            )
            if intent.get("clarifying_question")
            else "Plan ready — this is not the result yet. Approve and run, "
            "and the team will work on this plan inside the token "
            "budget. The final draft still needs your approval before "
            "anything is sent."
        ),
        "status": (
            "needs_input" if intent.get("clarifying_question") else "awaiting_approval"
        ),
    }
    if save:
        result["run_id"] = store.save(task, result["team"], result)
    return result


SECRET_RE = re.compile(
    r"(gsk_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{16,}|"
    r"api[_-]?key\s*[:=]\s*\S+|password\s*[:=]\s*\S+)",
    re.IGNORECASE,
)


def qa_check(task: str, outputs: list[str], duplicate: bool = False) -> dict:
    """Deterministic QA. Code, not an LLM call: 0 tokens, no guessing."""
    text = "\n".join(outputs)
    low = text.lower()
    fixes, passes = [], []
    if duplicate:
        fixes.append(
            "This task ran before — check for a duplicate "
            "send before approving anything"
        )
    else:
        passes.append("No duplicate task found")
    if SECRET_RE.search(text):
        fixes.append(
            "A possible secret appears in the output — remove "
            "it and revoke the key at the provider"
        )
    else:
        passes.append("No secret pattern found in the output")
    if (
        "candidate fee" in low
        or "first-salary commission" in low
        or "first salary commission" in low
    ):
        fixes.append("A candidate fee or commission is mentioned — remove it")
    if (
        re.search(r"\b\d+(\.\d+)?\s*%", text)
        and "unverified" not in low
        and "http" not in low
    ):
        fixes.append(
            "A percentage claim has no source — add the source or label it UNVERIFIED"
        )
    else:
        passes.append("No unsourced metric claim found")
    unverified = low.count("unverified")
    if unverified:
        passes.append(
            f"{unverified} item(s) marked UNVERIFIED — confirm before sending"
        )
    if (
        outputs
        and "http" not in low
        and any(
            w in task.lower() for w in ("job", "company", "research", "find", "about")
        )
    ):
        fixes.append(
            "This is a research task but no source link is "
            "included — add an official link or keep the "
            "claim UNVERIFIED"
        )
    placeholder_hits = re.findall(
        r"(\[(?:client|company|date|name|number|role|website|business|service)\]|"
        r"\b(?:lorem ipsum|tbd|todo:|fixme:)\b)",
        text,
        flags=re.IGNORECASE,
    )
    if placeholder_hits:
        sample = ", ".join(sorted({h.lower() for h in placeholder_hits})[:4])
        fixes.append(f"Unfilled template placeholder(s) found ({sample}) — replace before sending")
    else:
        passes.append("No unfilled template placeholders found")
    if any(ch in text for ch in ("\u200b", "\u200c", "\u200d", "\u2060", "\ufeff")):
        fixes.append("Invisible Unicode character(s) found in draft — clean before sharing")
    else:
        passes.append("No invisible Unicode characters found")
    score = max(0, 100 - len(fixes) * 20)
    return {
        "verdict": "FIX" if fixes else "PASS",
        "score": score,
        "fixes": fixes,
        "passes": passes,
    }


def _qa_output(check: dict) -> str:
    score = check.get("score", 100 if not check.get("fixes") else 60)
    lines = [
        "## Result",
        f"- QA verdict: {check['verdict']} (score {score}/100, offline code-check, 0 tokens)",
    ]
    lines += [f"- FIX: {f}" for f in check["fixes"]]
    lines += [f"- PASS: {p}" for p in check["passes"]]
    lines += [
        "## Evidence / unknowns",
        "- Duplicate, secret, invented-claim and source checks "
        "ran as code, not guesses.",
        "## Handoff",
        "QA "
        + check["verdict"]
        + ". "
        + (
            "Apply the fixes first, then give final approval."
            if check["fixes"]
            else "The draft is ready for your final approval."
        ),
    ]
    return "\n".join(lines)


def execute_run(
    run_id: int,
    settings: Settings | None = None,
    live: bool | None = None,
    force: bool = False,
) -> dict:
    """Phase 2: the plan was approved — the team starts working now."""
    settings = settings or Settings.from_env()
    workspace = load_workspace(settings.database_path)
    store = RunStore(settings.database_path)
    run = store.get_run(run_id)
    if run is None:
        raise ValueError(
            f"Run #{run_id} was not found. List runs with: python3 main.py history"
        )
    result = run["result"]
    if result.get("clarifying_question") and not force:
        result["status"] = "needs_input"
        result["phase"] = "plan"
        store.update_run(run_id, result["status"], result)
        return result
    if (
        result.get("execution", {}).get("steps")
        and result.get("status") == "completed_awaiting_final_approval"
        and not force
    ):
        # Approving again reuses the cache: 0 new tokens.
        cached = dict(result)
        cached["execution"] = dict(
            result["execution"], cache_hit=True, tokens_used_now=0
        )
        cached["final_result"] = build_final_result(cached)
        return cached
    if not force:
        done = store.find_completed(run["task"], exclude_id=run_id)
        if done is not None:
            result["execution"] = dict(
                done["result"]["execution"],
                cache_hit=True,
                tokens_used_now=0,
                reused_from_run=done["id"],
            )
            result["status"] = "completed_awaiting_final_approval"
            result["phase"] = "executed"
            result["final_result"] = build_final_result(result)
            store.update_run(run_id, result["status"], result)
            return result

    if live is None:
        live = settings.llm_ready()
    task, flags = run["task"], flags_of(run["task"])
    intent = result.get("intent") or intent_of(task)
    result["intent"] = intent
    team = [BY_ID[i] for i in result["team_ids"] if i in BY_ID]
    previous = (result.get("execution") or {}).get("steps") or []
    # Resume a partial run instead of paying for finished agents again.
    steps = list(previous) if not force else []
    done_ids = {st.get("agent_id") for st in steps}
    outputs = [
        st.get("output", "")
        for st in steps
        if st.get("agent_id") != "qa" and st.get("output")
    ]
    handoff = extract_handoff(outputs[-1]) if outputs else ""
    doc_context = attachments_context(result.get("attachments"))
    tokens_used = sum((st.get("usage") or {}).get("total_tokens", 0) for st in steps)
    calls = sum(1 for st in steps if st.get("mode") == "live")
    fast = settings.llm_fast_model()

    def save_partial(state: str = "running") -> None:
        result["execution"] = {
            "steps": steps,
            "llm_calls": calls,
            "tokens_used": tokens_used,
            "tokens_used_now": tokens_used,
            "budget": settings.token_budget,
            "quality_mode": settings.quality_mode,
            "cache_hit": False,
            "live": bool(live),
            "state": state,
        }
        result["phase"] = "executing" if state == "running" else "executed"
        result["status"] = (
            "running" if state == "running" else "completed_awaiting_final_approval"
        )
        result["final_result"] = build_final_result(result)
        store.update_run(run_id, result["status"], result)

    save_partial("running")
    for agent in team:
        if agent["id"] in done_ids:
            continue
        cap = cap_for(agent["id"], settings)
        if agent["id"] == "qa":
            check = qa_check(task, outputs, result["duplicate_warning"])
            steps.append(
                _step(
                    agent,
                    task,
                    flags,
                    settings,
                    output=_qa_output(check),
                    mode="offline-qa",
                    intent=intent,
                    workspace=workspace,
                )
            )
            result["qa"] = check
            save_partial("running")
            continue
        if not live:
            turn = agent_turn(agent, task, flags, intent, workspace)
            doc_line = ""
            if result.get("attachments"):
                names = ", ".join(a["name"] for a in result["attachments"])
                doc_line = f"\n- Attached document(s) read for this task: {names}."
            brief = (
                "## Result\n"
                + "\n".join(f"- {line}" for line in turn["lines"])
                + doc_line
                + "\n## Evidence / unknowns\n- Offline brief: add your "
                "own provider key to .env for live agent writing, "
                "then approve again."
                "\n## Handoff\n" + turn["head"]
            )
            steps.append(
                _step(
                    agent,
                    task,
                    flags,
                    settings,
                    output=brief,
                    mode="offline-brief",
                    intent=intent,
                    workspace=workspace,
                )
            )
            outputs.append(brief)
            handoff = extract_handoff(brief)
            save_partial("running")
            continue
        context = (doc_context + "\n\n" + handoff).strip() if doc_context else handoff
        prompt = agent_prompt(agent, task, context, intent=intent, workspace=workspace)
        est = estimate_tokens(prompt) + cap
        if tokens_used + est > settings.token_budget:
            steps.append(
                _step(
                    agent,
                    task,
                    flags,
                    settings,
                    mode="skipped-budget",
                    output="## Result\n- Token budget reached, so this "
                    "step was skipped instead of spending more. "
                    "Raise TOKEN_BUDGET_PER_RUN in .env to allow "
                    "it.\n## Handoff\nStep skipped for budget.",
                    intent=intent,
                    workspace=workspace,
                )
            )
            save_partial("running")
            continue
        model = fast if (fast and agent["id"] in FAST_OK) else None
        try:
            answer = ask_with_usage(
                prompt,
                settings,
                max_tokens=cap,
                temperature=0.45 if agent["id"] in CREATIVE else 0.2,
                reasoning=AGENT_REASONING.get(agent["id"], "low"),
                model=model,
            )
        except LLMError as exc:
            steps.append(
                _step(
                    agent,
                    task,
                    flags,
                    settings,
                    mode="error",
                    output=f"## Result\n- Provider call failed: {exc}"
                    "\n## Handoff\nThis step failed; approve "
                    "again to retry it.",
                    intent=intent,
                    workspace=workspace,
                )
            )
            save_partial("running")
            continue
        if answer is None:  # key disappeared mid-run
            live = False
            steps.append(
                _step(
                    agent,
                    task,
                    flags,
                    settings,
                    mode="offline-brief",
                    output="## Result\n- No provider key is ready, so "
                    "this is an offline brief.\n## Handoff\nAdd "
                    "a key to .env, then approve again.",
                    intent=intent,
                    workspace=workspace,
                )
            )
            save_partial("running")
            continue
        calls += 1
        tokens_used += answer["usage"]["total_tokens"]
        outputs.append(answer["text"])
        handoff = extract_handoff(answer["text"])
        steps.append(
            _step(
                agent,
                task,
                flags,
                settings,
                output=answer["text"],
                mode="live",
                usage=answer["usage"],
                model=answer["model"],
                intent=intent,
                workspace=workspace,
            )
        )
        save_partial("running")

    result["execution"] = {
        "steps": steps,
        "llm_calls": calls,
        "tokens_used": tokens_used,
        "tokens_used_now": tokens_used,
        "budget": settings.token_budget,
        "quality_mode": settings.quality_mode,
        "cache_hit": False,
        "live": bool(live),
        "state": "completed",
    }
    result["final_result"] = build_final_result(result)
    # Auto-generate real downloadable graphic/deliverable when task matches
    low_task = task.lower()
    try:
        from .deliverables import (
            generate_client_pitch,
            generate_invoice,
            generate_prd_frd,
            generate_report,
            generate_social_pack,
        )

        company_name = result.get("company") or "Agent Agency"
        if any(k in low_task for k in ("social", "linkedin post", "instagram", "facebook", "twitter", "graphic", "banner", "poster")):
            plat = "linkedin"
            if "instagram" in low_task:
                plat = "instagram"
            elif "facebook" in low_task:
                plat = "facebook"
            elif "twitter" in low_task or " x " in f" {low_task} ":
                plat = "twitter"
            result["deliverable"] = generate_social_pack(
                topic=result.get("topic") or task,
                platform=plat,
                brand_name=company_name,
            )
        elif any(k in low_task for k in ("prd", "frd", "frc", "functional requirement", "product requirement")):
            result["deliverable"] = generate_prd_frd(
                project_name=result.get("topic") or task,
                summary=result["final_result"][:600],
                company=company_name,
            )
        elif "invoice" in low_task:
            result["deliverable"] = generate_invoice(
                client_name="Client",
                project_name=result.get("topic") or task,
                company=company_name,
            )
        elif any(k in low_task for k in ("generate report", "executive report", "data report")):
            result["deliverable"] = generate_report(
                title=result.get("topic") or task,
                source_text=result["final_result"],
                company=company_name,
            )
        elif any(k in low_task for k in ("find client", "pitch client", "calendly", "book meeting")):
            result["deliverable"] = generate_client_pitch(
                client_or_niche=result.get("topic") or task,
                service="AI & Digital Delivery",
                company=company_name,
            )
    except Exception:
        pass
    if live and result["final_result"]:
        try:
            auto_learn_from_run(
                settings.database_path,
                task,
                result["final_result"],
                agents=result.get("team_ids"),
            )
        except Exception:
            pass
    result["phase"] = "executed"
    result["status"] = "completed_awaiting_final_approval"
    result["approval_gate"] = (
        "Work complete. This is the final draft — sending, submitting "
        "or posting happens only after your final approval."
    )
    store.update_run(run_id, result["status"], result)
    return result


def _compress_transcript(transcript: str, limit: int = 6000) -> str:
    """Keep decision and action lines plus the opening. One call total."""
    if len(transcript) <= limit:
        return transcript
    keys = (
        "decide",
        "decision",
        "action",
        "deadline",
        "agree",
        "plan",
        "send",
        "approve",
        "budget",
        "price",
        "date",
        "next",
    )
    picked = [
        ln for ln in transcript.splitlines() if any(k in ln.lower() for k in keys)
    ]
    head = transcript[:1500]
    body = "\n".join(picked)[: limit - 2000]
    return head + "\n[...compressed: decision and action lines...]\n" + body


def process_transcript(
    transcript: str, settings: Settings | None = None, live: bool = False
) -> dict:
    """Transcript to summary, decisions and actions. Maximum 1 LLM call."""
    settings = settings or Settings.from_env()
    workspace = load_workspace(settings.database_path)
    task = (
        "Analyse this meeting transcript: summary, decisions, "
        "action items with owners, open questions, and a follow-up "
        "email draft for approval."
    )
    team = route(
        task + " meeting agenda summary email check",
        disabled=workspace.get("disabled", []),
    )
    flags = flags_of(task)
    intent = intent_of(task)
    compressed = _compress_transcript(transcript)
    steps, outputs, calls, tokens_used = [], [], 0, 0
    for agent in team:
        if agent["id"] == "qa":
            check = qa_check(task, outputs)
            steps.append(
                _step(
                    agent,
                    task,
                    flags,
                    settings,
                    output=_qa_output(check),
                    mode="offline-qa",
                    intent=intent,
                    workspace=workspace,
                )
            )
            continue
        if live and agent["id"] == "editor" and settings.llm_ready():
            prompt = agent_prompt(agent, task, compressed, workspace=workspace)
            answer = ask_with_usage(
                prompt,
                settings,
                max_tokens=cap_for("editor", settings) + 250,
                temperature=0.2,
                reasoning="low",
            )
            if answer:
                calls += 1
                tokens_used += answer["usage"]["total_tokens"]
                outputs.append(answer["text"])
                steps.append(
                    _step(
                        agent,
                        task,
                        flags,
                        settings,
                        output=answer["text"],
                        mode="live",
                        usage=answer["usage"],
                        model=answer["model"],
                        workspace=workspace,
                    )
                )
                continue
        steps.append(
            _step(
                agent,
                task,
                flags,
                settings,
                mode="plan",
                intent=intent,
                workspace=workspace,
            )
        )
    return {
        "team": [a["name"] for a in team],
        "team_ids": [a["id"] for a in team],
        "steps": steps,
        "llm_calls": calls,
        "tokens_used": tokens_used,
        "approval_gate": (
            "Approval gate: the follow-up stays a draft until you approve it."
        ),
    }
