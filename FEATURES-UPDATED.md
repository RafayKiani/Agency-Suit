# Agent Agency v10.0.0 — Results + Live APIs + 84 Agents

## Fixed in v10
- **Result Vault**: every finished task (meeting command, queue, single
  plan, Studio) immediately shows the result — platform-exact image
  (LinkedIn 1200x627, Facebook 1200x630, Instagram 1080x1080/1350,
  Story/Reel 1080x1920, X 1600x900, YouTube 1280x720, Pinterest
  1000x1500), editable headline/caption, hashtags, alt text, first
  comment, posting checklist, PNG/SVG/caption/full-pack downloads.
  Works in the browser with no server; multi-platform commands produce
  one pack per platform. Reports chart only supplied data (CSV export).
- **Live API connections in every mode**: 24+ connectors with real
  save-and-test (Monday GraphQL `me`, Slack `auth.test`, Notion
  `users/me`, Jira, Trello, Asana, ClickUp, Linear, Todoist, HubSpot,
  GitHub, Calendly, Airtable, Telegram `getMe`, Stripe, WordPress,
  Figma, Zoom, Groq/OpenAI/Gemini models, Discord/Zapier webhook test
  messages). Local engine stores keys in SQLite (masked, git-ignored);
  browser mode is session-memory only with direct tests + honest CORS
  messaging. OAuth-only platforms (Meta/LinkedIn/WhatsApp/Google) are
  labelled as such with the manual-upload MVP path.
- **84 agents** (+24) in UI, backend `agents.json`, and `skills/*/SKILL.md`.
- Engine bridge also connects on LAN IPs / port 8000, not only localhost.
- GitHub-clean package + CI + `tests/test_v10_final.py`.

---
# Agent Agency v9.1.0 — Upgraded Capabilities, Skills & Features Reference

This document details every feature, capability, skill integration, API endpoint, and test verification added or upgraded in **Agent Agency v9.1.0**. It is structured so any developer, reviewer, or external AI system can immediately understand what changed, where it lives, and how to use it.

---

## Summary of Upgrades

| Area | What Was Upgraded | Primary Files |
| :--- | :--- | :--- |
| **Skill Loader & Prompt Enrichment** | Live parser for all 60 `skills/<agent>/SKILL.md` files; injects `Quality bar` and `Handoff` targets directly into agent prompts. | `app/skills.py`, `app/prompts.py` |
| **Intent-First Router** | Added Deliverable Studio routing (`letterhead`, `invoice`, `proposal`, `brand kit`, etc.), `sales`/`data`/`devops`/`finance` intents, plus `confidence` and `matched_signals`. | `app/router.py` |
| **Deterministic QA Checker** | Added template placeholder leakage checks (`[client]`, `TBD`, `TODO:`, `lorem ipsum`), invisible Unicode detection, and a `0–100` QA score (still 0 LLM tokens). | `app/orchestrator.py` |
| **Document Extraction** | Added line counts and structured `stats` (`words`, `lines`, `chars`) to `extract_text()`. | `app/documents.py` |
| **Document Privacy Lab** | Added HTML comment & author/generator `<meta>` tag scanning and cleaning, plus `risk_score` (`0–100`) and `risk_level` (`low`/`medium`/`high`). | `app/privacy.py` |
| **FastAPI Backend & Run Retry** | Added `/api/skills`, `/api/skills/{agent_id}`, `/api/runs/{run_id}/retry`, and enriched `/api/health` with `skills_loaded` and `features`. | `app/server.py`, `app/config.py` |
| **Live Engine Bridge (`/` UI)** | Connected Privacy Lab scan/clean in `app/static/index.html` to `/api/privacy/scan` and `/api/privacy/clean` when the local Python server is running, with automatic browser fallback. | `app/static/index.html` |
| **Unified Voice Controller** | Replaced duplicate mic handlers with `window.UnifiedVoice` so voice command (`#micBtn`) and task dictation (`#voiceBtn`) share one smooth session without collisions. | `app/static/index.html` |
| **Clickable Agent Activity Inspector** | Every live stage seat shows its current activity and opens `#activityModalBack` on click with live status, skills, and session activity log. | `app/static/index.html` |
| **Uncluttered Graphical Result Center** | Added `#resTabs` (`Summary & Visuals`, `Full Deliverable`, `Agent Activity`, `Actions`) and SVG charts (`renderResultCharts`: Agent Output Bar Chart & QA Score Ring). | `app/static/index.html` |
| **Self-Training Persistent Memory** | SQLite-backed memory store (`memories` table) that auto-learns from completed live runs, saves feedback training rules, and injects relevant memories into future plans. | `app/memory.py`, `app/orchestrator.py`, `app/server.py` |
| **Approval-Gated Web Search & Email** | Live DuckDuckGo Instant Answer search (`POST /api/web/search`) and SMTP / `.eml` email dispatch (`POST /api/actions/send-email`), gated behind explicit user confirmation. | `app/tools.py`, `app/server.py`, `app/static/index.html` |
| **66-Agent Roster & `SKILL.md` Suite** | Expanded from 60 to 66 specialist agents (`PRD & FRD Architect`, `Social & Graphic Designer`, `Report & Data Visualizer`, `Client Finder & Prospector`, `Calendly & Meeting Booker`, `Knowledge & File Trainer`), each with a full `SKILL.md`. | `app/data/agents.json`, `skills/*/SKILL.md` |
| **Deliverable & Graphic Generator** | Generates downloadable platform-sized SVG graphics (`LinkedIn 1200×627`, `Instagram 1080×1080` / `1080×1350`, `Facebook 1200×630`, `X 1600×900`) + captions/hashtags, PRD/FRD (`.md`/`.html`), Invoices, Reports with SVG charts, and Client Pitch + Calendly kits. | `app/deliverables.py`, `app/server.py`, `app/static/index.html` |
| **File-Upload Self-Training** | `POST /api/memory/train-file` extracts text from uploaded `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, `.json`, `.html` files and trains persistent agency memory. | `app/memory.py`, `app/server.py`, `app/static/index.html` |
| **Test Suite** | Fixed stale v7 marker test in `test_orchestrator.py`, updated version & agent-count checks, and added `test_v91_upgrades.py` covering all new capabilities. | `tests/test_orchestrator.py`, `tests/test_v9_sync.py`, `tests/test_v91_upgrades.py` |

---

## Detailed Feature Breakdown

### 1. Live `SKILL.md` Loader & Prompt Enrichment (`app/skills.py`, `app/prompts.py`)
Previously, the 60 `skills/<agent>/SKILL.md` files were only referenced by path. Now:
- `load_skill(agent_id)` parses YAML frontmatter and Markdown sections (`Mission`, `Skills`, `When to use this agent`, `Inputs`, `Workflow`, `Outputs`, `Tools`, `Quality bar`, `Guardrail`, `Handoff`) with `lru_cache`.
- `list_skills()` returns structured metadata for all 60 agents.
- `skill_prompt_capsule(agent_id)` builds a compact `QUALITY BAR` + `HANDOFF TARGET` block injected into `agent_prompt()` in `app/prompts.py`, keeping token usage low while grounding every live LLM step in its `SKILL.md` contract.

### 2. Smarter Router (`app/router.py`)
- **Deliverable Studio flag (`studio`)**: Detects `letterhead`, `invoice`, `brand kit`, `business card`, `flyer`, `brochure`, `client-finder`, and `outreach script`, routing to `designer`, `sales`/`outreach` (when relevant), `editor`, `content`, and `qa`.
- **Expanded `intent_of()`**: Recognizes `deliverable`, `sales`, `devops`, `data`, and `finance` intents explicitly.
- **Routing Transparency**: `intent_of()` now returns:
  - `confidence`: `"high"` (2+ matched signals), `"medium"` (1 signal), or `"low"` (fallback)
  - `matched_signals`: list of matched flag names.

### 3. Enhanced Deterministic QA Checker (`app/orchestrator.py`)
`qa_check(task, outputs, duplicate=False)` runs at **0 tokens** and now checks:
1. Duplicate task warning
2. Secret/API key pattern detection (`gsk_...`, `sk-...`, `api_key=...`, `password=...`)
3. Prohibited candidate fee / first-salary commission phrasing
4. Unsourced percentage claims
5. Missing source links on research tasks
6. **New — Template placeholder leakage**: catches `[client]`, `[company]`, `[date]`, `[name]`, `[number]`, `[role]`, `[website]`, `[business]`, `[service]`, `TBD`, `TODO:`, `FIXME:`, and `lorem ipsum`
7. **New — Invisible Unicode characters**: catches `\u200b`, `\u200c`, `\u200d`, `\u2060`, `\ufeff`
8. **New — Numeric `score` (`0–100`)**: `max(0, 100 - len(fixes) * 20)`, surfaced in `qa_check()` and `_qa_output()`.

### 4. Document Extraction & Privacy Lab (`app/documents.py`, `app/privacy.py`)
- **`extract_text()`**: Now returns `"lines"` and `"stats": {"words": int, "lines": int, "chars": int}`.
- **HTML Privacy Scanning & Cleaning**: `scan_document()` and `clean_document()` now support `.html` and `.htm` files, detecting and stripping `<!-- ... -->` HTML comments, `<meta name="author|generator|creator|publisher" ...>` tags, and invisible Unicode characters.
- **Privacy Risk Scoring**: `scan_document()` computes `risk_score` (`0–100`) and `risk_level` (`"low"`, `"medium"`, `"high"`).

### 5. New & Updated API Endpoints (`app/server.py`)
- `GET /api/health` — Now includes `"version": "9.1.0"`, `"skills_loaded": 60`, and `"features": ["skills_loader", "studio_routing", "qa_scoring", "html_privacy_clean", "engine_bridge"]`.
- `GET /api/skills` — Returns parsed `SKILL.md` metadata for all 60 agents.
- `GET /api/skills/{agent_id}` — Returns full parsed skill details for a single agent (or `404` if unknown).
- `POST /api/runs/{run_id}/retry` — Re-triggers execution for a failed or incomplete run, reusing already-completed steps.

### 6. Live Engine Bridge in Workspace UI (`app/static/index.html`)
- `window.LOCAL_ENGINE` tracks connection status and health payload from `/api/health`.
- When connected to the local Python server, **Privacy Lab** (`labScanFile` and `labCleanBtn`) routes files through `/api/privacy/scan` and `/api/privacy/clean` (displaying server-computed `risk_level` and `risk_score`), and automatically falls back to in-browser scanning if offline.
- The Engine live region displays the connected version, agent count, and loaded skill count.

### 7. Self-Training Persistent Memory (`app/memory.py`, `app/orchestrator.py`, `app/server.py`)
- SQLite `memories` table stores saved knowledge, user feedback training rules, and auto-learned takeaways from completed live runs (`auto_learn_from_run`).
- `run_task()` automatically searches relevant memories (`search_memories`) and includes `memories_used` in every plan so future tasks build on past learnings.
- Endpoints: `GET /api/memory`, `POST /api/memory`, `POST /api/memory/train`, `DELETE /api/memory/{id}`.

### 8. Unified Voice, Clickable Activity Inspector & Graphical Result Center (`app/static/index.html`)
- **Unified Voice Controller (`window.UnifiedVoice`)**: Single speech-recognition controller shared by `#micBtn` and `#voiceBtn` so switching between command dictation and task dictation never collides.
- **Clickable Agent Activity Inspector**: Every seat in the Live Meeting stage displays its current activity line (`.sact`) and opens `#activityModalBack` on click with live status, skills, and session activity log.
- **Graphical Result Center**: `#resultCard` is organized into 4 clean tabs (`Summary & Visuals`, `Full Deliverable`, `Agent Activity`, `Actions`) with SVG charts (`renderResultCharts`: Agent Output Breakdown bar chart and QA & Readiness ring gauge).

### 9. Approval-Gated Web Search & Email Dispatch (`app/tools.py`, `app/server.py`)
- `POST /api/web/search` (requires `"approved": true`): Searches public DuckDuckGo Instant Answer results via `httpx` and returns verified URLs and snippets.
- `POST /api/actions/send-email` (requires `"confirm": true`): Sends via SMTP when `SMTP_HOST`/`SMTP_USER`/`SMTP_PASS` are configured in `.env`, or saves a ready-to-send `.eml` draft in `outputs/emails/` and returns a `mailto:` link.

---

## Verification

Run inside the repository root:

```bash
venv/bin/python main.py doctor
venv/bin/python -m pytest -v
```

Latest verified run:
- `main.py doctor`: **Agent Agency v9.1.0**, 66 agents loaded, FastAPI/Uvicorn/httpx OK
- `pytest`: **78 passed** in 19.22s (0 failures)
