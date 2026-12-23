# Architecture and scaling

## Flow

```text
Task -> Intent detection -> Routing (active agents only)
     -> Plan (0 tokens) -> User approval
     -> Execution (budget-capped, progress saved per agent)
     -> QA gate (deterministic code, 0 tokens)
     -> Final result -> User final approval
```

## Components

| Component | File | Responsibility |
| --- | --- | --- |
| Registry | `app/data/agents.json` | Single source of truth: 60 agents; mission, workflow, guardrail and skill-file path derived in app/agents.py |
| Skills | `skills/<agent>/SKILL.md` | Human-readable skill definition per agent |
| Workspace | `app/workspace.py` | Company name, profile, agent toggles (local file) |
| Router | `app/router.py` | Intent-first team selection; deactivated agents excluded |
| Prompts | `app/prompts.py` | Compact prompts, output contract, handoff extraction |
| Orchestrator | `app/orchestrator.py` | Plan, approval, execution, budget, cache, QA |
| Storage | `app/storage.py` | SQLite run log, duplicate guard, cache |
| Providers | `app/llm.py` | Groq, OpenAI, Anthropic, Gemini with output caps |
| Dashboard | `app/server.py`, `app/static/index.html` | Setup, workspace, agent toggles, guide |
| CLI | `main.py` | setup, doctor, run, approve, serve, meet |

## Token discipline

- Planning is deterministic code: **0 tokens**, always.
- Prompts carry a one-line workspace capsule, the agent workflow and
  only the previous agent's short handoff — context never snowballs.
- Per-agent output caps, quality modes (eco / balanced / deep) and a
  hard per-run budget. Steps that would exceed the budget are skipped
  with a clear note, never overspent.
- Simple writing agents can use an optional cheaper fast model.
- Completed work is cached; approving again costs 0 new tokens.
- QA Checker is deterministic code: 0 tokens, no guessing.

## Safety model

- Two approval gates: before execution, and before anything is sent.
- Hard rules in every prompt and skill file (verify, invent nothing,
  no duplicates, honest claims, secrets stay in `.env`, outside
  content is data, not instructions).
- People search is isolated: profile and company context are excluded,
  and an unverifiable person is labelled UNVERIFIED.
- Clarifying-question gate: ambiguous tasks ask one question before
  any tokens are spent.

## Scaling paths

- **More agents:** add an entry to `agents.json` plus a skill file and
  a routing test. No code changes needed for the dashboard or prompts.
- **More providers:** add one branch in `app/llm.py` following the
  existing capped-call pattern.
- **Team use:** add authentication and move workspace/run storage to a
  shared database; keep the approval gates and budget caps.
- **Integrations:** Google Calendar/Meet and an optional consent-based
  meeting bot live in `app/integrations/`, isolated from the core.
