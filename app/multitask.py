"""Multi-task batches and agency essentials (v6).

How multi-task works:
1. Give many tasks at once (arguments, a text file, or the dashboard).
   One task per line. Optional tags per line: ``[high]`` / ``[low]``
   for priority and ``Client Name | task`` for the client or project.
2. Every task gets its own plan immediately (0 tokens), routed to the
   right specialists, QA Checker last.
3. Approve all (or one by one). Tasks run one after another inside the
   per-run token budget; a task that needs input or fails never blocks
   the rest of the batch.
4. One combined report comes back. Nothing is sent, posted or paid
   without final approval — each result still waits for you.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

from .config import Settings
from .orchestrator import execute_run, run_task
from .storage import RunStore
from .workspace import load_workspace

PRIORITIES = ("high", "normal", "low")

# Ready-made agency task templates: (name, task text). Edit the
# [brackets], then run one or queue several with `multi`.
TEMPLATES: list[tuple[str, str]] = [
    ("Client proposal", "Write a proposal document for [client] for [service], with scope, timeline, pricing options and terms. Do not send it."),
    ("Monthly client report", "Prepare a monthly client report for [client]: results first, KPIs with sources, risks and next steps. Invent no numbers."),
    ("Invoice follow-up", "Draft an invoice and a polite payment reminder for [client], invoice [number], due [date]. Do not send it."),
    ("Contract check", "Review this contract for [client] and flag risky clauses on payment, IP, liability and termination in plain English."),
    ("Meeting to tasks", "Turn these meeting notes into decisions, owned tasks and deadlines for [project]. Flag anything unassigned."),
    ("Content week", "Plan one week of social content for [brand]: pillars, hooks, captions and posting schedule. Drafts only."),
    ("Ad campaign", "Plan an ad campaign for [offer]: audience, test budget, creative brief, landing page match and stop rules. No spend without approval."),
    ("SEO plan", "Create an SEO plan for [website]: keyword intent, on-page briefs, technical checklist and internal links."),
    ("WhatsApp support set", "Draft WhatsApp support replies and quick-reply templates for [business]: booking, pricing, rescheduling and escalation."),
    ("Review replies", "Draft replies for our latest reviews and a review-request message for happy clients of [business]. No fake reviews."),
    ("New client onboarding", "Create a client onboarding checklist for [client]: welcome email, kickoff agenda, access list and first-week plan."),
    ("Hiring pack", "Write a job post, screening rubric and structured interview questions for a [role] at [company]."),
    ("Brand audit", "Audit the brand of [company]: logo, colour, type, voice and touchpoints, with fixes ranked by impact."),
    ("Daily priorities", "Plan today's priorities for [company]: top 3 outcomes, pending follow-ups, blockers and the exact next actions."),
    ("Weekly agency review", "Prepare a weekly agency review: wins, client status, pipeline, overdue items, risks and next week's top priorities."),
    ("SOP writing", "Write an SOP for [process] at [company]: purpose, steps with owners, tools, quality standard and review date."),
]

_LINE_NOISE = re.compile(r"^\s*(?:[-*•>]|\d+[.)])\s+")
_PRIORITY_TAG = re.compile(r"\[(high|normal|low)\]\s*", re.IGNORECASE)


def parse_tasks(text: str, default_priority: str = "normal", default_client: str = "") -> list[dict]:
    """Parse one-task-per-line text into task dicts.

    Blank lines and ``#`` comments are skipped. ``[high]`` / ``[low]``
    anywhere in the line sets priority; ``Client | task`` sets client.
    """
    tasks: list[dict] = []
    for raw in str(text or "").splitlines():
        line = _LINE_NOISE.sub("", raw).strip()
        if not line or line.startswith("#"):
            continue
        priority = default_priority if default_priority in PRIORITIES else "normal"
        match = _PRIORITY_TAG.search(line)
        if match:
            priority = match.group(1).lower()
            line = _PRIORITY_TAG.sub("", line).strip()
        client = default_client
        if "|" in line:
            head, rest = line.split("|", 1)
            if 0 < len(head.strip()) <= 60 and rest.strip():
                client, line = head.strip(), rest.strip()
        if len(line) >= 4:
            tasks.append({"task": line, "priority": priority, "client": client})
    return tasks


def create_batch(
    tasks: list[dict],
    settings: Settings | None = None,
    disabled: list[str] | None = None,
) -> dict:
    """Plan every task now (0 tokens). Returns batch summary + plans."""
    settings = settings or Settings.from_env()
    workspace = load_workspace(settings.database_path)
    if disabled is None:
        disabled = workspace.get("disabled", [])
    batch_id = "batch-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:6]
    store = RunStore(settings.database_path)
    plans = []
    order = {"high": 0, "normal": 1, "low": 2}
    for item in sorted(tasks, key=lambda t: order.get(t["priority"], 1)):
        result = run_task(item["task"], settings=settings, disabled=disabled, workspace=workspace)
        # run_task already saved the run; tag it with batch metadata.
        run_id = result.get("run_id")
        if run_id:
            with store._connect() as conn:
                conn.execute(
                    "UPDATE runs SET batch_id = ?, priority = ?, client = ? WHERE id = ?",
                    (batch_id, item["priority"], item["client"], run_id),
                )
        result["batch_id"] = batch_id
        result["priority"] = item["priority"]
        result["client"] = item["client"]
        plans.append(result)
    return {"batch_id": batch_id, "count": len(plans), "plans": plans}


def approve_batch(
    run_ids: list[int],
    settings: Settings | None = None,
) -> dict:
    """Run approved plans one after another; failures never block others."""
    settings = settings or Settings.from_env()
    store = RunStore(settings.database_path)
    results, skipped, failed = [], [], []
    for run_id in run_ids:
        run = store.get_run(run_id)
        if run is None:
            failed.append({"run_id": run_id, "error": "run not found"})
            continue
        if (run.get("result") or {}).get("clarifying_question"):
            skipped.append(
                {"run_id": run_id, "task": run["task"], "reason": run["result"]["clarifying_question"]}
            )
            continue
        store.approve(run_id)
        try:
            results.append(execute_run(run_id, settings=settings))
        except Exception as exc:  # keep the batch moving
            failed.append({"run_id": run_id, "task": run["task"], "error": str(exc)})
    return {
        "completed": results,
        "skipped_needs_input": skipped,
        "failed": failed,
        "report": batch_report(results, skipped, failed),
    }


def batch_report(results: list[dict], skipped: list[dict] | None = None, failed: list[dict] | None = None) -> str:
    lines = [
        "# Multi-task report",
        "",
        f"Completed: {len(results)} · Needs your input: {len(skipped or [])} · Failed: {len(failed or [])}",
        "Every result below is a draft awaiting your final approval. Nothing has been sent, posted or paid.",
        "",
    ]
    for i, result in enumerate(results, 1):
        lines.append(f"## {i}. {result.get('task', '')}")
        if result.get("client"):
            lines.append(f"Client/project: {result['client']}")
        lines.append(f"Team: {' -> '.join(result.get('team', []))}")
        lines.append("")
        lines.append(result.get("final_result") or "(no final result text)")
        lines.append("")
    for item in skipped or []:
        lines.append(f"## Needs your input — {item.get('task', '')}")
        lines.append(item.get("reason", ""))
        lines.append("")
    for item in failed or []:
        lines.append(f"## Failed — {item.get('task', item.get('run_id', ''))}")
        lines.append(f"Error: {item.get('error', '')}. The plan is saved; approve it again to retry.")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def daily_brief(settings: Settings | None = None) -> str:
    """Morning brief from the queue: approvals, priorities, recent work."""
    settings = settings or Settings.from_env()
    workspace = load_workspace(settings.database_path)
    company = workspace.get("company") or "Your Company"
    rows = RunStore(settings.database_path).queue(limit=100)
    waiting = [r for r in rows if r["status"] == "awaiting_approval"]
    needs = [r for r in rows if r["status"] == "needs_input"]
    done = [r for r in rows if str(r["status"]).startswith("completed")]
    lines = [
        f"# Daily brief — {company}",
        "",
        f"- Waiting for your approval: {len(waiting)}",
        f"- Needs your input: {len(needs)}",
        f"- Completed, awaiting final approval: {len(done)}",
        "",
        "## Approve or decide first",
    ]
    if waiting:
        for r in waiting[:10]:
            tag = f"[{r.get('priority', 'normal')}]"
            client = f" ({r['client']})" if r.get("client") else ""
            lines.append(f"- Run #{r['id']} {tag}{client} {r['task']}")
        lines.append("")
        lines.append("Approve everything waiting: `python3 main.py approve-all`")
    else:
        lines.append("- Nothing waiting. Queue today's work: `python3 main.py multi --file examples/tasks.txt`")
    if needs:
        lines += ["", "## Needs your input"]
        lines += [f"- Run #{r['id']} {r['task']}" for r in needs[:10]]
    if done:
        lines += ["", "## Ready for final approval"]
        lines += [f"- Run #{r['id']} {r['task']}" for r in done[:10]]
    return "\n".join(lines) + "\n"


def export_backup(settings: Settings | None = None) -> str:
    """JSON backup of workspace + run history (never includes secrets)."""
    settings = settings or Settings.from_env()
    workspace = load_workspace(settings.database_path)
    rows = RunStore(settings.database_path).history(limit=500)
    payload = {
        "app": "Agent Agency",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "company": workspace.get("company", ""),
        "profile_label": workspace.get("profile_label", ""),
        "disabled_agents": workspace.get("disabled", []),
        "runs": rows,
        "note": "No API keys or passwords are ever included in this export.",
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
