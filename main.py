#!/usr/bin/env python3
"""Agent Agency — a local, approval-first multi-agent system.

Quick start (inside this folder):
    python3 main.py setup     # company name, optional details, or skip
    python3 main.py doctor    # health check
    python3 main.py serve     # dashboard at http://127.0.0.1:8000
    python3 main.py run "Plan a launch campaign for our new service"
    python3 main.py run "Review my resume" --file resume.docx
    python3 main.py scan resume.pdf     # Privacy Lab: find footprints
    python3 main.py clean resume.pdf    # Privacy Lab: cleaned copy
    python3 main.py multi "Task one" "Task two" "Task three"
    python3 main.py multi --file examples/tasks.txt --yes
    python3 main.py chat      # interactive mode

Planning costs 0 tokens. Execution starts only after approval, inside
a hard token budget. Nothing is sent, submitted or posted without
final approval. Works offline with no API key; add your own provider
key to a private .env file for live agent writing.

Guides: README.md | SETUP.md | SECURITY.md | GOOGLE_MEET.md
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.agents import AGENTS
from app.config import VERSION, Settings
from app.documents import extract_text
from app.privacy import clean_document, scan_document
from app.multitask import (
    TEMPLATES,
    approve_batch,
    create_batch,
    daily_brief,
    export_backup,
    parse_tasks,
)
from app.orchestrator import execute_run, process_transcript, run_task
from app.prompts import meeting_brief
from app.router import route
from app.storage import RunStore
from app.workspace import load_workspace, save_workspace

COMMANDS = (
    "setup",
    "doctor",
    "agents",
    "skills",
    "chat",
    "history",
    "run",
    "multi",
    "queue",
    "approve",
    "approve-all",
    "templates",
    "scan",
    "clean",
    "brief",
    "export",
    "serve",
    "meet",
)
BARE_CHAT_COMMANDS = ("doctor", "agents", "skills", "history", "queue", "templates", "brief", "help", "exit", "quit")


def print_run(result: dict) -> None:
    """Plan phase: 0 tokens spent. Execution starts after approval."""
    print("\nGoal:", result["task"])
    if result.get("company"):
        print(
            "Company:",
            result["company"],
            f"({result.get('profile_label', 'Sample persona')})",
        )
    print("Team:", " -> ".join(result["team"]))
    print("Intent:", result.get("intent_label", "General task"))
    if result.get("duplicate_warning"):
        print(
            "WARNING: this task ran before. Check for a duplicate "
            "send before approving anything."
        )
    est = result.get("estimate") or {}
    print(
        f"\nPLAN (0 tokens spent) | live calls after approval: "
        f"{est.get('live_calls', '-')} | QA Checker: offline "
        f"code-check | maximum tokens about "
        f"{est.get('est_max_total_tokens', '-')} "
        f"(budget {est.get('budget', '-')}, mode "
        f"{est.get('quality_mode', '-')})"
    )
    for i, step in enumerate(result["steps"], 1):
        print(
            f"\n--- Step {i}: {step['agent']} ({step['role']}) "
            f"[cap {step.get('token_cap', 0)} tokens] ---"
        )
        print(step["head"])
        for line in step["lines"]:
            print("  -", line)
    print("\nAPPROVAL GATE:", result["approval_gate"])
    if result.get("run_id"):
        print(
            f"Saved as run #{result['run_id']}. This is the plan, "
            "not the result. Approve it to start work: "
            f"python3 main.py approve {result['run_id']}"
        )


def print_execution(result: dict) -> None:
    execution = result.get("execution") or {}
    print("\nGoal:", result["task"])
    print("Team:", " -> ".join(result["team"]))
    if execution.get("cache_hit"):
        print(
            "CACHE: this work was already completed, so the saved "
            "result was reused. New tokens: 0."
        )
    else:
        print(
            f"Execution complete | LLM calls: "
            f"{execution.get('llm_calls', 0)} | tokens used: "
            f"{execution.get('tokens_used', 0)} / budget "
            f"{execution.get('budget', '-')}"
        )
    for i, step in enumerate(execution.get("steps", []), 1):
        print(f"\n--- Step {i}: {step['agent']} ({step['role']}) [{step['mode']}] ---")
        print(step.get("output") or step["head"])
    qa = result.get("qa") or {}
    if qa:
        print(f"\nQA verdict: {qa.get('verdict')} (fixes: {len(qa.get('fixes', []))})")
    if result.get("final_result"):
        print("\n" + result["final_result"])
    print("\nFINAL GATE:", result.get("approval_gate", ""))


def print_welcome() -> None:
    print(f"Agent Agency v{VERSION} — {len(AGENTS)} agents ready.")
    print("\nCommands:")
    print("  python3 main.py setup       company name and profile setup")
    print("  python3 main.py             chat mode (type a task)")
    print("  python3 main.py doctor      system health check")
    print(f"  python3 main.py agents      list all {len(AGENTS)} agents")
    print("  python3 main.py skills      list agent skill files")
    print('  python3 main.py run "task"  create a plan (0 tokens)')
    print('  python3 main.py multi "task 1" "task 2"   many tasks at once')
    print("  python3 main.py multi --file examples/tasks.txt --yes")
    print("  python3 main.py queue       task board: waiting / done")
    print("  python3 main.py approve-all run every waiting plan")
    print("  python3 main.py templates   ready-made agency tasks")
    print("  python3 main.py brief       daily brief from your queue")
    print("  python3 main.py export      backup workspace + history")
    print("  python3 main.py history     previous runs")
    print("  python3 main.py approve 1   approve a plan and run it")
    print("  python3 main.py serve       dashboard (127.0.0.1:8000)")
    print('  python3 main.py meet brief "goal"')
    print("  python3 main.py meet transcript examples/meeting_transcript.txt")


def cmd_setup(settings: Settings) -> int:
    """First-run setup: company name, optional details, or skip."""
    workspace = load_workspace(settings.database_path)
    print("Welcome to Agent Agency.")
    print("What is your agency or company called?")
    try:
        company = input("Company name: ").strip()
        if not company:
            company = workspace.get("company") or "Your Company"
        print("\nShare a short profile so every agent can plan around it,")
        print("or press Enter to skip and use the sample persona.")
        profile = input("Your details (optional): ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nSetup cancelled. Nothing was changed.")
        return 1
    saved = save_workspace(settings.database_path, company=company, profile=profile)
    print(
        f"\n{saved['company']} is ready — {len(AGENTS)} agents active, "
        f"profile: {saved['profile_label']}."
    )
    print("Next: python3 main.py serve   (dashboard)")
    print('  or: python3 main.py run "Plan our top 3 priorities this week"')
    return 0


def cmd_doctor(settings: Settings) -> None:
    workspace = load_workspace(settings.database_path)
    print(f"Agent Agency v{VERSION} — doctor")
    print("Python:", sys.version.split()[0])
    for module, label in [
        ("fastapi", "dashboard (fastapi)"),
        ("uvicorn", "server (uvicorn)"),
        ("httpx", "LLM calls (httpx)"),
        ("googleapiclient", "Google APIs (optional)"),
    ]:
        ready = importlib.util.find_spec(module) is not None
        print(f"  {'OK  ' if ready else 'MISS'} {label}")
    print(
        "Company:",
        workspace["company"] or "(not set — run setup)",
        "| profile:",
        workspace["profile_label"],
        "| agents deactivated:",
        len(workspace["disabled"]),
    )
    print(
        "LLM provider:",
        settings.llm_provider,
        "| model:",
        settings.llm_model(),
        "| key ready:",
        settings.llm_ready(),
    )
    print(
        "Token optimizer: plan = 0 tokens | execution after approval "
        f"| mode {settings.quality_mode} | budget "
        f"{settings.token_budget} tokens per run"
    )
    if settings.llm_fast_model():
        print("Fast model (simple agents):", settings.llm_fast_model())
    print(
        "Google credentials file:",
        settings.google_credentials_file,
        "| exists:",
        settings.google_credentials_file.exists(),
    )
    print("Agents loaded:", len(AGENTS))
    print("\nCore routing works with no installation at all.")
    print("For the dashboard:")
    print("  python3 -m venv .venv && source .venv/bin/activate")
    print("  pip install --only-binary=:all: -r requirements.txt")
    print("For Google Meet links (optional, Python 3.12/3.13 recommended):")
    print("  pip install --only-binary=:all: -r requirements-google.txt")


def cmd_agents(settings: Settings) -> None:
    workspace = load_workspace(settings.database_path)
    disabled = set(workspace.get("disabled", []))
    company = workspace.get("company") or "Your Company"
    print(f"{company} — {len(AGENTS) - len(disabled)} of {len(AGENTS)} agents active\n")
    for agent in AGENTS:
        state = "off" if agent["id"] in disabled else "on "
        print(
            f"[{state}] {agent['name']} ({agent['dept']} · "
            f"{agent['role']}): {agent['mission']}"
        )


def cmd_skills() -> None:
    print("Agent skill files (skills/<agent>/SKILL.md):\n")
    for agent in AGENTS:
        print(
            f"- {agent['name']}: {agent['skill_file']} — "
            + ", ".join(agent["skills"][:3])
        )


def cmd_history(settings: Settings) -> None:
    rows = RunStore(settings.database_path).history()
    if not rows:
        print(
            'No runs yet. Create your first plan: python3 main.py run "Plan our week"'
        )
        return
    for row in rows:
        print(
            f"#{row['id']} [{row['status']}] "
            f"{row['created_at'][:19]}  "
            f"{' -> '.join(row['team'])}  |  {row['task']}"
        )


def cmd_approve(settings: Settings, run_id: int) -> int:
    """Approval starts execution on the saved plan immediately."""
    store = RunStore(settings.database_path)
    run = store.get_run(run_id)
    if run is None:
        print(f"Run #{run_id} was not found. List runs with: python3 main.py history")
        return 1
    question = (run.get("result") or {}).get("clarifying_question")
    if question:
        print("One question first:", question)
        print("Add the company, city or role to the task and run it again.")
        return 2
    store.approve(run_id)
    print(f"Run #{run_id} approved. The team is working now...")
    try:
        result = execute_run(run_id, settings=settings)
    except Exception as exc:
        print(f"Execution stopped: {exc}")
        print(f"The plan is saved. Run it again with: python3 main.py approve {run_id}")
        return 1
    print_execution(result)
    return 0


def cmd_multi(settings: Settings, args) -> int:
    """Many tasks at once: plan all (0 tokens), approve all or one by one."""
    if args.file:
        path = Path(args.file).expanduser()
        if not path.is_file():
            print(f"Task file not found: {args.file}")
            print("Try the ready-made list: python3 main.py multi --file examples/tasks.txt")
            return 1
        text = path.read_text(encoding="utf-8")
    else:
        text = "\n".join(args.tasks or [])
    tasks = parse_tasks(text, default_priority=args.priority, default_client=args.client)
    if not tasks:
        print("Add at least one task. Three ways:")
        print('  python3 main.py multi "Write a proposal" "Plan a post" "Draft an invoice reminder"')
        print("  python3 main.py multi --file examples/tasks.txt")
        print("  One task per line in the file. Tags: [high] priority, Client Name | task")
        return 1
    batch = create_batch(tasks, settings=settings)
    print(f"\nMulti-task batch {batch['batch_id']}: {batch['count']} task(s) planned (0 tokens spent).\n")
    for plan in batch["plans"]:
        tag = plan.get("priority", "normal")
        client = f" · {plan['client']}" if plan.get("client") else ""
        state = "NEEDS INPUT" if plan.get("clarifying_question") else "planned"
        print(f"Run #{plan.get('run_id')} [{tag}]{client} [{state}] {plan['task']}")
        print(f"    Team: {' -> '.join(plan['team'])}")
        if plan.get("clarifying_question"):
            print(f"    Question first: {plan['clarifying_question']}")
    ids = [p["run_id"] for p in batch["plans"] if p.get("run_id") and not p.get("clarifying_question")]
    if args.yes and ids:
        print(f"\nApproved. Running {len(ids)} task(s) one after another...\n")
        outcome = approve_batch(ids, settings=settings)
        print(outcome["report"])
        if args.out:
            Path(args.out).write_text(outcome["report"], encoding="utf-8")
            print(f"Combined report saved to {args.out}")
        return 0
    print("\nNothing has run yet. Approve and run the whole batch:")
    print("  python3 main.py approve-all")
    print("Or one task:  python3 main.py approve <run number>")
    print("See the board: python3 main.py queue")
    return 0


def cmd_queue(settings: Settings) -> None:
    rows = RunStore(settings.database_path).queue()
    if not rows:
        print('Queue is empty. Add tasks: python3 main.py multi "Task one" "Task two"')
        return
    print("Task board (waiting first, high priority first):\n")
    for row in rows:
        client = f" · {row['client']}" if row.get("client") else ""
        print(f"#{row['id']} [{row['status']}] [{row.get('priority', 'normal')}]{client} {row['task']}")
        print(f"    {' -> '.join(row['team'])}")


def cmd_approve_all(settings: Settings, batch_id: str = "") -> int:
    store = RunStore(settings.database_path)
    ids = store.pending_ids(batch_id)
    if not ids:
        print("Nothing is waiting for approval. See: python3 main.py queue")
        return 0
    print(f"Approved. Running {len(ids)} task(s) one after another...\n")
    outcome = approve_batch(ids, settings=settings)
    print(outcome["report"])
    return 0


def cmd_templates() -> None:
    print("Agency task templates — copy one, edit the [brackets], run it:\n")
    for name, task in TEMPLATES:
        print(f"{name}:\n  python3 main.py run \"{task}\"\n")
    print("Queue several at once: save lines in a .txt file, then")
    print("  python3 main.py multi --file my-tasks.txt --yes")


def cmd_brief(settings: Settings) -> None:
    print(daily_brief(settings))


def cmd_export(settings: Settings, out: str = "") -> None:
    text = export_backup(settings)
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"Backup saved to {out} (workspace + history, no secrets).")
    else:
        print(text)


def read_transcript_file(path_text: str) -> tuple[str | None, str | None]:
    """Return (text, None) or (None, friendly error). Never raises."""
    path = Path(path_text).expanduser()
    if not path.exists():
        return None, (
            f"Transcript file not found: {path_text}\n"
            f"The system looked in: {Path.cwd()}\n\n"
            "Two options:\n"
            "  1. Run the ready-made example:\n"
            "       python3 main.py meet transcript "
            "examples/meeting_transcript.txt\n"
            "  2. Create your own file, then run:\n"
            '       echo "Paste meeting notes here" > transcript.txt\n'
            "       python3 main.py meet transcript transcript.txt"
        )
    if not path.is_file():
        return None, (
            f"That path is a folder, not a file: {path_text}\n"
            "Give a .txt file path, for example: "
            "examples/meeting_transcript.txt"
        )
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None, (
            f"The file could not be read as text: "
            f"{path_text}\nSave it as plain UTF-8 text and "
            "try again."
        )
    except OSError as exc:
        return None, f"The file could not be opened: {path_text} ({exc})"
    if not text.strip():
        return None, (
            f"The transcript file is empty: {path_text}\n"
            "Add meeting notes first, then run the command again.\n"
            "Example: python3 main.py meet transcript "
            "examples/meeting_transcript.txt"
        )
    return text, None


def cmd_transcript(settings: Settings, path_text: str, live: bool = False) -> int:
    text, error = read_transcript_file(path_text)
    if error:
        print(error)
        return 1
    result = process_transcript(text, settings=settings, live=live)
    print("Team:", " -> ".join(result["team"]))
    for step in result["steps"]:
        print(f"\n--- {step['agent']} ({step['role']}) [{step['mode']}] ---")
        print(step["output"] or step["prompt"])
    print("\nAPPROVAL GATE:", result["approval_gate"])
    return 0


def parse_terminal_command(text: str) -> list[str] | None:
    """If chat input is really a terminal command, return its argv."""
    cleaned = text.strip()
    if not cleaned:
        return None
    try:
        tokens = shlex.split(cleaned)
    except ValueError:
        tokens = cleaned.split()
    if not tokens:
        return None
    first = tokens[0].lower()
    if (
        first in ("python3", "python", "py")
        and len(tokens) >= 2
        and tokens[1].replace("\\", "/").endswith("main.py")
    ):
        return tokens[2:]
    if first.replace("\\", "/").endswith("main.py"):
        return tokens[1:]
    if len(tokens) == 1 and first in BARE_CHAT_COMMANDS:
        return [first]
    if first == "approve" and len(tokens) == 2 and tokens[1].isdigit():
        return tokens
    return None


def handle_chat_command(argv: list[str], settings: Settings) -> str:
    """Run a terminal command typed inside chat."""
    if not argv:
        print_welcome()
        print(
            "\nYou are already in chat mode — just type a task, "
            'for example: "Plan a launch campaign"'
        )
        return "handled"
    command, rest = argv[0].lower(), argv[1:]
    if command in ("exit", "quit", "q"):
        return "exit"
    if command in ("help", "-h", "--help"):
        print_welcome()
        print(
            "\nInside chat: type a task, or doctor / agents / "
            "skills / history / queue / templates / brief / help / exit."
        )
        return "handled"
    if command == "doctor":
        cmd_doctor(settings)
        return "handled"
    if command == "agents":
        cmd_agents(settings)
        return "handled"
    if command == "skills":
        cmd_skills()
        return "handled"
    if command == "history":
        cmd_history(settings)
        return "handled"
    if command == "queue":
        cmd_queue(settings)
        return "handled"
    if command == "templates":
        cmd_templates()
        return "handled"
    if command == "brief":
        cmd_brief(settings)
        return "handled"
    if command == "approve":
        if rest and rest[0].isdigit():
            cmd_approve(settings, int(rest[0]))
        else:
            print("Approve like this: approve 1   (1 is the run number from history)")
        return "handled"
    if command == "chat":
        print(
            "You are already in chat mode. Type a task, or press "
            "Enter on an empty line to exit."
        )
        return "handled"
    if command == "run":
        task = " ".join(t for t in rest if t not in ("--live", "--json")).strip()
        if task:
            print_run(run_task(task, settings=settings))
        else:
            print('Add a task, for example: run "Plan a launch campaign"')
        return "handled"
    if command == "meet" and rest and rest[0] == "brief":
        goal = " ".join(rest[1:]).strip()
        if goal:
            workspace = load_workspace(settings.database_path)
            print(
                meeting_brief(
                    goal,
                    route(
                        goal + " meeting agenda", disabled=workspace.get("disabled", [])
                    ),
                    company=workspace.get("company", ""),
                )
            )
        else:
            print('Add a goal, for example: meet brief "Client kickoff"')
        return "handled"
    if command == "meet" and rest and rest[0] == "transcript":
        if len(rest) >= 2:
            cmd_transcript(settings, rest[1])
        else:
            print("Add a file name: meet transcript examples/meeting_transcript.txt")
        return "handled"
    if command in COMMANDS:
        print(
            "That is a terminal command, not a chat task, so it "
            "was not sent to the agents."
        )
        print("Leave chat with an empty Enter, then run it in the terminal:")
        print("  python3 main.py " + " ".join(argv))
        return "handled"
    print(f"Command not recognised: {' '.join(argv)}")
    print("Valid commands: " + ", ".join(COMMANDS) + ", help, exit")
    print('Or type a task directly, for example: "Plan a launch campaign"')
    return "handled"


def chat_loop(settings: Settings) -> int:
    workspace = load_workspace(settings.database_path)
    company = workspace.get("company") or "Agent Agency"
    print(f"{company} — type a task, or press Enter on an empty line to exit.")
    print("Inside chat, doctor / agents / skills / history / queue / templates / brief / help also work.")
    while True:
        try:
            task = input("\nTask> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nClosed. See you soon.")
            return 0
        if not task:
            print("Closed. See you soon.")
            return 0
        argv = parse_terminal_command(task)
        if argv is not None:
            if handle_chat_command(argv, settings) == "exit":
                print("Closed. See you soon.")
                return 0
            continue
        result = run_task(task, settings=settings)
        print_run(result)
        if result.get("clarifying_question"):
            continue
        try:
            answer = (
                input("\nApprove this plan? The team starts work immediately. (y/n) ")
                .strip()
                .lower()
            )
        except (EOFError, KeyboardInterrupt):
            answer = "n"
        if answer in ("y", "yes"):
            cmd_approve(settings, result["run_id"])
        else:
            print(
                "No problem — the plan is saved. When you are "
                "ready: "
                f"python3 main.py approve {result['run_id']}"
            )



def _read_local_file(path_text: str) -> tuple[str, bytes] | None:
    path = Path(path_text).expanduser()
    if not path.is_file():
        print(f"File not found: {path}")
        return None
    if path.stat().st_size > 25 * 1024 * 1024:
        print("That file is over 25 MB. Use a smaller copy.")
        return None
    return path.name, path.read_bytes()


def cmd_scan(path_text: str) -> int:
    loaded = _read_local_file(path_text)
    if loaded is None:
        return 1
    name, data = loaded
    scan = scan_document(name, data)
    print(f"Privacy scan — {scan['name']} ({scan['kind']}, {scan['size_kb']} KB, "
          f"{scan['words']} words)")
    if not scan["findings"]:
        print("  No footprints found: no author, tool, dates, tracked changes, "
              "comments, hidden data or style signals detected.")
    for finding in scan["findings"]:
        tag = {"high": "REMOVE", "warn": "CHECK"}.get(finding["severity"], "INFO")
        print(f"  [{tag}] {finding['label']}: {finding['value']}")
    if scan["cleanable"]:
        print(f"\nClean it with:  python3 main.py clean \"{path_text}\"")
    print("Note: cleaning removes file footprints. It cannot guarantee how "
          "any AI detector judges the writing — keep the document truthful "
          "and in your own words.")
    return 0


def cmd_clean(path_text: str, out: str = "") -> int:
    loaded = _read_local_file(path_text)
    if loaded is None:
        return 1
    name, data = loaded
    try:
        result = clean_document(name, data)
    except RuntimeError as exc:
        print(str(exc))
        return 1
    target = Path(out).expanduser() if out else Path(path_text).expanduser().with_name(result["filename"])
    target.write_bytes(result["data"])
    print(f"Cleaned copy saved: {target}")
    for line in result["report"]:
        print(f"  - {line}")
    remaining = result["after"]["findings"]
    if remaining:
        print(f"  {len(remaining)} finding(s) remain (writing-style signals "
              "only you can edit). Run scan on the cleaned file to see them.")
    else:
        print("  Re-scan of the cleaned file: no footprints remain.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=f"Agent Agency v{VERSION} — a local, "
        "approval-first multi-agent system",
        epilog="Run with no command to open chat mode: python3 main.py",
    )
    parser.add_argument(
        "--version", action="version", version=f"Agent Agency {VERSION}"
    )
    sub = parser.add_subparsers(dest="command", required=False)

    sub.add_parser("setup", help="Company name and profile setup")
    sub.add_parser("doctor", help="Check Python, packages, keys and setup")
    sub.add_parser("agents", help=f"List all {len(AGENTS)} agents")
    sub.add_parser("skills", help="List agent skill files")
    sub.add_parser("chat", help="Interactive mode: type tasks")
    sub.add_parser("history", help="Show previous runs")

    p_run = sub.add_parser("run", help="Create a plan for one task (0 tokens)")
    p_run.add_argument("task", nargs="+")
    p_run.add_argument(
        "--live",
        action="store_true",
        help="Legacy flag: planning is always 0 tokens; execution starts on approval",
    )
    p_run.add_argument(
        "--yes", action="store_true", help="Approve the plan and run it immediately"
    )
    p_run.add_argument(
        "--disable",
        default="",
        help="Comma-separated agent ids to deactivate for this run, e.g. outreach,content",
    )
    p_run.add_argument("--json", action="store_true", help="Print raw JSON")
    p_run.add_argument(
        "--file",
        action="append",
        default=[],
        metavar="PATH",
        help="Attach a document (PDF, Word, Excel, PowerPoint, CSV, text, "
        "image). Repeat for several files; the team works from their content.",
    )

    p_multi = sub.add_parser(
        "multi", help="Many tasks at once: plan all, approve all or one by one"
    )
    p_multi.add_argument("tasks", nargs="*", help='Each quoted text is one task')
    p_multi.add_argument("--file", default="", help="Text file, one task per line")
    p_multi.add_argument("--priority", choices=("high", "normal", "low"), default="normal")
    p_multi.add_argument("--client", default="", help="Client/project tag for the batch")
    p_multi.add_argument("--yes", action="store_true", help="Approve and run the whole batch now")
    p_multi.add_argument("--out", default="", help="Save the combined report to this file")

    sub.add_parser("queue", help="Task board: waiting, needs input, done")
    p_all = sub.add_parser("approve-all", help="Approve and run every waiting plan")
    p_all.add_argument("--batch", default="", help="Only this batch id")
    sub.add_parser("templates", help="Ready-made agency task templates")
    sub.add_parser("brief", help="Daily brief from your queue")
    p_export = sub.add_parser("export", help="Backup workspace + history as JSON")
    p_export.add_argument("--out", default="", help="Save to this file instead of printing")

    p_scan = sub.add_parser(
        "scan",
        help="Privacy Lab: find metadata and hidden footprints in a document",
    )
    p_scan.add_argument("path", help="PDF, Word, PowerPoint, Excel, JPG, PNG or text file")
    p_clean = sub.add_parser(
        "clean",
        help="Privacy Lab: save a cleaned copy with footprints removed",
    )
    p_clean.add_argument("path")
    p_clean.add_argument("--out", default="", help="Output path (default: '<name> - cleaned.<ext>')")

    p_approve = sub.add_parser("approve", help="Approve a plan and start execution now")
    p_approve.add_argument("run_id", type=int)

    p_serve = sub.add_parser("serve", help="Start the local dashboard")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)

    p_meet = sub.add_parser("meet", help="Google Meet tools")
    meet_sub = p_meet.add_subparsers(dest="meet_command", required=False)
    p_brief = meet_sub.add_parser(
        "brief", help="Agenda and agent team for a meeting goal"
    )
    p_brief.add_argument("goal", nargs="+")
    p_create = meet_sub.add_parser(
        "create", help="Calendar event with a real Meet link"
    )
    p_create.add_argument("--title", required=True)
    p_create.add_argument("--minutes", type=int, default=30)
    p_create.add_argument(
        "--attendees",
        default="",
        help="Comma-separated emails (invites are not auto-sent)",
    )
    meet_sub.add_parser("space", help="Create a Meet space via the Meet API")
    p_transcript = meet_sub.add_parser(
        "transcript", help="Process a transcript .txt file"
    )
    p_transcript.add_argument("path")
    p_transcript.add_argument("--live", action="store_true")
    p_bot = meet_sub.add_parser(
        "bot-join", help="Optional third-party notes bot (consent required)"
    )
    p_bot.add_argument("meet_url")
    p_bot.add_argument(
        "--consent", action="store_true", help="Confirm every participant consents"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = Settings.from_env()

    if not args.command:
        if sys.stdin.isatty():
            return chat_loop(settings)
        print_welcome()
        return 0
    if args.command == "setup":
        return cmd_setup(settings)
    if args.command == "doctor":
        cmd_doctor(settings)
    elif args.command == "agents":
        cmd_agents(settings)
    elif args.command == "skills":
        cmd_skills()
    elif args.command == "run":
        disabled = [d.strip() for d in args.disable.split(",") if d.strip()] or None
        attachments = []
        for path_text in args.file:
            loaded = _read_local_file(path_text)
            if loaded is None:
                return 1
            doc = extract_text(loaded[0], loaded[1])
            attachments.append(doc)
            print(f"Attached {doc['name']} ({doc['kind']}"
                  + (f", {doc['words']} words read" if doc["words"] else "")
                  + (f"; {doc['note']}" if doc["note"] else "") + ")")
        result = run_task(
            " ".join(args.task),
            settings=settings,
            disabled=disabled,
            attachments=attachments,
        )
        if args.yes and not args.json:
            print_run(result)
            if result.get("clarifying_question"):
                return 2
            return cmd_approve(settings, result["run_id"])
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print_run(result)
    elif args.command == "chat":
        return chat_loop(settings)
    elif args.command == "history":
        cmd_history(settings)
    elif args.command == "multi":
        return cmd_multi(settings, args)
    elif args.command == "queue":
        cmd_queue(settings)
    elif args.command == "approve-all":
        return cmd_approve_all(settings, args.batch)
    elif args.command == "templates":
        cmd_templates()
    elif args.command == "brief":
        cmd_brief(settings)
    elif args.command == "export":
        cmd_export(settings, args.out)
    elif args.command == "scan":
        return cmd_scan(args.path)
    elif args.command == "clean":
        return cmd_clean(args.path, args.out)
    elif args.command == "approve":
        return cmd_approve(settings, args.run_id)
    elif args.command == "serve":
        try:
            import uvicorn
        except ImportError:
            print("Dashboard packages are missing. Run:")
            print("  python3 -m venv .venv && source .venv/bin/activate")
            print("  pip install --only-binary=:all: -r requirements.txt")
            return 1
        print(f"Dashboard: http://{args.host}:{args.port}  (Ctrl+C to stop)")
        uvicorn.run("app.server:app", host=args.host, port=args.port, reload=False)
    elif args.command == "meet":
        return meet_command(args, settings)
    return 0


def meet_command(args, settings: Settings) -> int:
    workspace = load_workspace(settings.database_path)
    disabled = workspace.get("disabled", [])
    company = workspace.get("company", "")
    if not args.meet_command:
        print("Google Meet commands:")
        print('  python3 main.py meet brief "Client kickoff"')
        print('  python3 main.py meet create --title "Client kickoff" --minutes 30')
        print("  python3 main.py meet transcript examples/meeting_transcript.txt")
        print("  python3 main.py meet space")
        return 0
    if args.meet_command == "brief":
        goal = " ".join(args.goal)
        print(
            meeting_brief(
                goal,
                route(goal + " meeting agenda", disabled=disabled),
                company=company,
            )
        )
        print(
            'Next: python3 main.py meet create --title "..." to get a real Meet link.'
        )
    elif args.meet_command == "transcript":
        return cmd_transcript(settings, args.path, live=args.live)
    elif args.meet_command in ("create", "space", "bot-join"):
        try:
            if args.meet_command == "create":
                from app.integrations.google_calendar import create_meet_event

                goal_team = route(args.title + " meeting agenda", disabled=disabled)
                result = create_meet_event(
                    title=args.title,
                    minutes=args.minutes,
                    attendees=[
                        e.strip() for e in args.attendees.split(",") if e.strip()
                    ],
                    description=meeting_brief(args.title, goal_team, company=company),
                    settings=settings,
                )
            elif args.meet_command == "space":
                from app.integrations.google_meet import create_space

                result = create_space(settings)
            else:
                from app.integrations.meeting_bot import join_meet

                result = join_meet(
                    args.meet_url, consent_confirmed=args.consent, settings=settings
                )
        except Exception as exc:
            print(f"That command did not run: {exc}")
            print(
                "See GOOGLE_MEET.md for Google setup. Meeting "
                "briefs and transcripts work without Google."
            )
            return 1
        print(json.dumps(result, indent=2)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
