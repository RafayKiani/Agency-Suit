## v12.0.0 — FULL PACK: previous UI + every functionality

- Restored the complete local system (84 agents/skills, CLI, server,
  connectors, documents, Privacy Lab, tests) after the stripped v11
  browser-only package.
- Added the Live Meeting workspace (`/workspace`, standalone
  `workspace.html`): company onboarding, Proof & Plan approval
  (0 tokens), queue + Stop, multi-document knowledge, follow-up
  context, streaming Groq/OpenAI/Gemini/custom-company-API brain,
  deep research with live sources, custom REST integration.
- Result Vault everywhere: inline social image at exact platform
  sizes + caption, MD/HTML/TXT/JSON/SVG/CSV downloads, Send to
  Slack/Telegram/Discord/company API (only on your tap).
- Connections expanded: Telegram, Discord/webhooks, Figma, Trello,
  Todoist, Linear join Monday/Slack/Notion/Jira/GitHub/HubSpot/
  Stripe/Airtable — every Test is a real live call.

## v10.0.0 — Results shown, live APIs, 84 agents

- Result Vault with platform-exact social packs + downloads
- 24+ real API connectors (save & test live), AI provider keys
- 84 agents with SKILL.md suite; GitHub-clean package + CI

# Changelog

## 9.0.0 — FINAL full suite
- Restored the complete Python system dropped from the v8 package
  (engine, 60 skills, integrations, tests, docs) into one package.
- Live Meeting Room + Deliverable Studio + live-regions interface;
  web workspace and local package share the identical interface file.
- Classic engine dashboard preserved at /engine; command palette
  (Cmd/Ctrl+K); Engine/Now/Next/Queue/Approvals live regions.

## 7.0.0 — AI Orchestra, file attachments & Document Privacy Lab

### Added
- **AI Orchestra rail** on the right of the dashboard: all 60 agents
  live (queued / working now / done), interaction feed with handovers,
  search, filters, and per-agent toggles without leaving the workspace.
- **Attach files to a task** (dashboard 📎 and CLI `run --file`):
  PDF, Word, PowerPoint, Excel, CSV, text, Markdown, JSON, HTML and
  images are read locally (`app/documents.py`) and handed to every
  agent as source-of-truth context.
- **Document Privacy Lab** (dashboard tab, `/api/privacy/scan`,
  `/api/privacy/clean`, CLI `scan` / `clean`): finds author/tool/date
  metadata, tracked changes, comments, hidden text, embedded files,
  XMP, EXIF/GPS and invisible Unicode; downloads a cleaned copy with
  a before/after report (`app/privacy.py`). Style signals flagged for
  human editing. No detector guarantee is claimed — see
  NEXT-STEPS-v7.md.
- `pypdf` added to requirements for PDF reading and metadata cleaning.

### Tested
- 64/64 tests pass (8 new). PDF stamped Author=ChatGPT /
  Producer=GPT Engine re-scans with zero metadata findings after
  cleaning; dashboard APIs for extract/scan/clean/run verified.

## 6.0.1 — Mixed-install crash fix

### Fixed
- `KeyError: 'dm'` and `KeyError: 'guardrail'` when old and new files
  were mixed in one folder: the router now skips unknown/legacy agent
  ids instead of crashing, and prompts/orchestrator use safe defaults
  for any missing agent field.
- "Design a post for today" now routes to Designer + Editor + Content
  + QA Checker (bare "today" no longer triggers Chief of Staff).

### Tested
- 56/56 tests pass; dashboard `/api/run` returns 200 for post and DM
  tasks. Install by clean replace (see NEXT-STEPS-v6.0.1.md), not by
  merging over an old folder.

## 6.0.0 — Multi-task + agency essentials

### Added
- **Multi-task batches**: `multi` command (arguments or `--file`,
  one task per line, `[high]`/`[low]` priority tags, `Client | task`
  tags), dashboard Multi-task card, and `/api/multi`. Every task is
  planned free, approve-all runs them in order, one combined report.
- **Agency essentials**: task board (`queue`), `approve-all`,
  16 ready-made `templates`, daily `brief`, JSON `export` backup,
  plus `/api/queue`, `/api/templates`, `/api/brief`, `/api/export`.
- Skill files for all 60 agents (`skills/<agent>/SKILL.md`).

### Fixed
- Registry fields the code relies on (mission, workflow, guardrail,
  skill file) are now derived for every agent — `run`, `agents` and
  `skills` commands work for all 60 agents.
- Renamed orphan skill folders `dm` -> `outreach`, `kids` -> `media`;
  removed stale "20 agents" text everywhere; version is 6.0.0.
- Existing databases migrate in place (batch/priority/client
  columns), so replacing the folder keeps your history.

## 5.0.0 — Public GitHub release

### Upgraded
- All 20 agent skills rewritten and deepened: mission, five skills,
  five-step workflow, inputs, outputs, quality bar, guardrail, handoff
  and output contract per agent (`skills/<agent>/SKILL.md`).
- Agent registry enriched (`app/data/agents.json`): departments,
  skills, workflows and quality checks now power routing, prompts and
  the dashboard from one source of truth.
- Intent-first routing expanded across sales, finance, data, prompts,
  operations and media, with deactivated agents never assigned.
- QA Checker strengthened: duplicate, secret-pattern, unsourced-metric
  and missing-source checks, still deterministic and 0 tokens.

### Added
- Company-name setup on first run (dashboard and `python3 main.py
  setup`), with optional profile details, document reading in the
  browser, and Skip for the sample persona.
- Agent activate/deactivate toggles in the dashboard, saved locally
  and respected by every new plan; `--disable` flag on the CLI.
- Clean dashboard: Workspace, Agents and Guide; plan, approve, final
  result and recent runs with cache reuse.
- GitHub readiness: CI on Python 3.11–3.13, issue and pull-request
  templates, Dependabot, contributing guide, code of conduct,
  expanded `.gitignore`, full MIT license.

### Fixed
- Removed all personal data and non-English text from code, prompts,
  docs and examples; the system is now general-purpose for any company.
- Profile handling no longer breaks on partial or sample profiles.
- Run status renamed to the neutral `approved`.

## 4.x — Internal versions

Approval-first planning, token budgets, handoff-only context, cached
execution, partial-progress saving and the meeting tools.
