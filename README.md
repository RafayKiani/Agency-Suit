# Agent Agency

**A local, approval-first multi-agent system for any company or creator.**
Give it one clear task. It builds a plan for free, you approve it, and
the right specialists get to work — inside a hard token budget, with a
final result that always comes back to you before anything is sent.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Agents](https://img.shields.io/badge/agents-84-orange)
![Plan cost](https://img.shields.io/badge/planning-0%20tokens-brightgreen)

## What's new in v12 FULL PACK

**Everything, in one pack — nothing removed.** v11 shipped as a small
browser-only file; v12 restores the complete system and adds the new
workspace on top of it:

- **Previous UI, full functionality.** The Live Meeting workspace
  (company onboarding, sidebar, live team rail) with Proof & Plan
  approval (0 tokens), task queue, Stop, multi-document knowledge,
  follow-up context, streaming answers and a Result Vault.
- **Real AI brain, your choice:** Groq, OpenAI, Gemini, or your own
  company's OpenAI-compatible API — plus a custom REST integration to
  push results into any internal system. Connections live in the
  Connections tab, never as a bar over your meeting.
- **Results you can use:** social image at exact platform size
  (LinkedIn/Facebook/Instagram/Story/X/YouTube) with caption shown in
  the meeting, plus Markdown, HTML/print-to-PDF, text, JSON, SVG card
  and CSV downloads, and Send to Slack / Telegram / Discord / your API.
- **All of v10 stays:** 84 agents with SKILL.md files, classic
  dashboard at `/`, engine at `/engine`, new workspace at `/workspace`
  (or open `workspace.html` directly), 24+ live-tested connectors,
  documents (PDF/Word/Excel/CSV/images), Privacy Lab, multi-task,
  queue, templates, daily brief, Google Meet tools, CLI, Docker, CI
  and the full test suite.

## What's new in v10 FINAL

- **Results are shown, always.** Every finished task opens the Result
  Vault: platform-sized image (LinkedIn 1200×627, Facebook 1200×630,
  Instagram 1080×1080/1350, Story/Reel 1080×1920, X 1600×900,
  YouTube 1280×720), title, caption, hashtags, alt text, and
  PNG/SVG/caption/full-pack downloads — in the browser, no server needed.
- **Real API connections.** Paste a key, tap *Save & test live*, and it
  is verified against the real platform: Monday.com, Slack, Notion,
  Jira, Trello, Asana, ClickUp, Linear, Todoist, HubSpot, GitHub,
  Calendly, Airtable, Telegram, Discord/Zapier webhooks, Stripe,
  WordPress, Figma, Zoom, plus Groq/OpenAI/Gemini AI keys. Local engine
  stores keys in local SQLite (git-ignored, masked); browser-only mode
  keeps them in session memory. Nothing shows "Connected" unless a
  real test passed.
- **84 agents** (24 new: Social & Graphic Designer, Integration & API
  Engineer, Report & Data Visualizer, Automation Architect, Motion &
  Reel, Community, E-commerce, CRM Automation, UGC, Compliance, …),
  each with a `SKILL.md`.
- **GitHub-ready:** no `.env`, no databases, no outputs, no caches in
  the package; CI runs the full test suite.

## Why Agent Agency

- **Your company, from minute one.** First run asks for your agency or
  company name. Your workspace, plans and results carry your name.
- **Optional profile, or skip.** Add your details or a document so
  agents plan around you — or skip and explore with a sample persona.
- **84 specialists, on your terms.** Clients, growth, content, product,
  engineering, operations and support — proposals, contracts, ads,
  WhatsApp support, reviews, accessibility and more. Toggle any agent off and it is
  never assigned until you turn it back on.
- **Plan free, approve, then work.** Planning costs **0 tokens**.
  Execution runs only after approval, capped by a per-run budget, with
  progress saved after every agent.
- **Honest by design.** Agents verify before claiming, label anything
  unverified, invent nothing, and never send without final approval.
- **Private and local.** Runs, setup and keys stay on your computer.
  Works offline with no API key; add your own provider key for live
  agent writing.
- **AI Orchestra + files + Privacy Lab (v7).** Watch all 84 agents
  live in the right-hand rail, attach documents (PDF, Word, Excel,
  PowerPoint, CSV, images) for the team to work from, and scan/clean
  any document's metadata footprints before you share it.

## Quick start

```bash
git clone <your-repository-url> agent-agency
cd agent-agency
python3 main.py setup        # company name, optional details, or skip
python3 main.py doctor       # health check
python3 -m venv .venv && source .venv/bin/activate
pip install --only-binary=:all: -r requirements.txt
python3 main.py serve        # dashboard: http://127.0.0.1:8000
```

No installation is needed for planning and routing:

```bash
python3 main.py run "Plan a launch campaign for our new service"
python3 main.py multi "Task one" "Task two" "Task three"   # many at once
python3 main.py multi --file examples/tasks.txt --yes       # plan + run all
python3 main.py run "Review my resume" --file resume.docx   # attach a file
python3 main.py scan resume.pdf     # Privacy Lab: find footprints
python3 main.py clean resume.pdf    # Privacy Lab: cleaned copy
python3 main.py approve 1
python3 main.py agents
python3 main.py skills
```

## Live agent writing (optional)

Copy `.env.example` to `.env` and add **one** provider key (Groq,
OpenAI, Anthropic or Gemini). Planning stays free; approved runs then
produce live writing inside your token budget.

> Never commit `.env` and never paste a real key into chat, logs or
> screenshots. The included `.gitignore` already protects it. If a key
> ever leaks, revoke it at the provider and create a new one.

## The 60 agents (full list: `python3 main.py agents`)

| Agent | Department | Role | Top skills |
| --- | --- | --- | --- |
| **Researcher** | Core | Markets, companies and verified facts | Source verification, Market and competitor scans, Company and people research |
| **Analyst** | Core | Decisions, scoring and trade-offs | Fit and priority scoring, Option comparison matrices, Risk and trade-off analysis |
| **Editor** | People | Documents, resumes and clear copy | Resume and cover-letter tailoring, Plain-English editing, Proposal and report structure |
| **Outreach Agent** | Growth | First messages and follow-ups | Cold email and DM drafts, Follow-up sequences, Subject-line testing |
| **Design Agent** | Product | UX, UI and brand experience | UX audits and heuristic reviews, User-journey mapping, Design systems and tokens |
| **Product Manager** | Product | Roadmaps, PRDs and delivery | PRDs and one-page specs, Roadmapping (now / next / later), Sprint planning |
| **AI Builder** | Engineering | Prototypes, agents and automation | Python prototyping, Agent and LLM workflows, API integration |
| **Content Agent** | Content | Posts, stories and scripts | Hook and headline writing, Social post structure, Storytelling from real work |
| **Learning Coach** | Engineering | Concepts, direction and skills | Concept mapping, Learning roadmaps, Decision training |
| **Chief of Staff** | Operations | Priorities and follow-through | Daily and weekly planning, Follow-up tracking, Status reporting |
| **Career Agent** | People | Roles, applications and growth | Verified job research, Fit and gap analysis, Application preparation |
| **Sales Agent** | Growth | Proposals, pricing and scope | Proposal writing, Pricing and packaging, Scope definition |
| **Finance Agent** | Operations | Budgets, invoices and negotiation | Budget planning, Invoice and payment tracking, Cost and token-spend analysis |
| **Security Agent** | Operations | Keys, privacy and safe sharing | Secret scanning and leak response, Threat checklists (injection, auth, access), Privacy and data-minimisation checks |
| **DevOps Agent** | Engineering | Deployment and reliability | Docker and environment setup, CI/CD pipelines, Release checklists |
| **Meeting Agent** | Operations | Agendas, notes and actions | Agenda design, Transcript summarising, Decision and action extraction |
| **Media Producer** | Content | Video, episodes and channels | Episode and series outlining, Retention and rewatch design, Scene and script structure |
| **Data Agent** | Product | Metrics, funnels and experiments | Metric and KPI design, Funnel analysis, Experiment design |
| **Prompt Architect** | Engineering | Agent prompts and evaluations | System-prompt design, Output contracts, Evaluation sets |
| **QA Checker** | Core | Final check before anything leaves | Fact and link verification, Duplicate-send detection, Consistency and date checks |

Every agent has a full skill definition — mission, skills, workflow,
inputs, outputs, quality bar, guardrail and handoff — in
[`skills/`](skills/README.md). The same definitions power routing,
prompts and the dashboard from one source of truth
(`app/data/agents.json`).

## How it works

```text
1 Task  ->  2 Plan (0 tokens)  ->  3 Approve and run  ->  4 Final result
```

1. **Intent first.** One clear intent is detected before agents are
   chosen, so "find a person on LinkedIn" never becomes a content task.
2. **Right-sized team.** Only the needed active agents join, usually
   3–5. QA Checker always runs last.
3. **Token discipline.** Compact prompts, handoff-only context,
   per-agent output caps, a hard budget, cache reuse for repeated
   tasks, and QA as deterministic code (0 tokens).
4. **Approval gates.** A plan gate before work starts, and a final
   gate before anything is sent, submitted or posted.

## Examples

- "Plan a launch campaign for our new service, with a budget outline."
- "Draft an outreach email to a potential client. Do not send it."
- "Plan our top 3 priorities for this week."
- "Check our public release for security and privacy risks."
- "Audit our website experience and list priority fixes."
- "Turn these meeting notes into decisions and action items."
- "Find verified product designer roles and score my fit."

More in [`examples/tasks.txt`](examples/tasks.txt).

## Configuration

All settings live in `.env` (see `.env.example`): provider and model,
`QUALITY_MODE` (`eco` / `balanced` / `deep`), `TOKEN_BUDGET_PER_RUN`,
timezone and database path. Company setup and agent toggles are saved
locally in `outputs/workspace.json` (git-ignored).

## Deployment

- **Local:** `python3 main.py serve` (dashboard on 127.0.0.1:8000).
- **Docker:** `docker compose up --build` (see `DEPLOYMENT.md`).

## Project structure

```text
agent-agency/
  main.py                  CLI: setup, doctor, run, approve, serve, meet
  app/
    agents.py              registry and hard rules
    router.py              intent-first routing, respects toggles
    orchestrator.py        plan -> approve -> execute, QA gate
    prompts.py             compact prompts and output contract
    workspace.py           company setup and agent toggles
    server.py              dashboard API (FastAPI)
    static/index.html      clean dashboard (Workspace/Agents/Guide)
    data/agents.json       single source of truth for all 60 agents
  skills/<agent>/SKILL.md  upgraded skill definition per agent
  tests/                   routing, orchestrator, CLI, storage, skills
  examples/                sample tasks and a meeting transcript
```

## Documentation

- [`SETUP.md`](SETUP.md) — step-by-step installation
- [`COMMANDS-STEP-BY-STEP.md`](COMMANDS-STEP-BY-STEP.md) — every command
- [`ARCHITECTURE_AND_SCALING.md`](ARCHITECTURE_AND_SCALING.md) — design
- [`SECURITY.md`](SECURITY.md) — keys, privacy and safe sharing
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — local and Docker deployment
- [`GOOGLE_MEET.md`](GOOGLE_MEET.md) — optional Google Meet tools
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — how to contribute

## Tests

```bash
pip install --only-binary=:all: -r requirements-dev.txt
python -m pytest -q
```

## License

MIT — see [`LICENSE`](LICENSE).


## Multi-task: many jobs at once (v6)

Give the team a whole list. Every task gets its own plan immediately
(0 tokens), routed to the right specialists with QA Checker last.
Approve all and they run one after another; one combined report
comes back, and every result still waits for your final approval.

```bash
# Way 1: tasks as arguments
python3 main.py multi "Write a proposal for Acme" "Plan a week of posts" "Draft an invoice reminder"

# Way 2: a file, one task per line (see examples/tasks.txt)
python3 main.py multi --file examples/tasks.txt          # plan all only
python3 main.py multi --file examples/tasks.txt --yes    # plan + approve + run all
python3 main.py multi --file my-tasks.txt --yes --out report.md

# Way 3: the dashboard (serve) — Multi-task card, one task per line
python3 main.py serve
```

Per-line tags: `[high]` / `[low]` for priority (high runs first) and
`Client Name | task` for the client or project. A task that needs
your input, or fails, never blocks the rest of the batch.

## Agency essentials built in

- **Task board / queue** — `python3 main.py queue`: waiting, needs
  input and done, high priority first.
- **Approve all** — `python3 main.py approve-all` runs every waiting
  plan in order; `--batch <id>` limits it to one batch.
- **Templates** — `python3 main.py templates`: 16 ready-made agency
  tasks (proposal, client report, invoice, contract check, ads,
  WhatsApp support, onboarding, hiring, SOP, weekly review…).
- **Daily brief** — `python3 main.py brief`: approvals waiting,
  needs-input items and results ready for final approval.
- **History + duplicate guard** — `python3 main.py history`; the
  same task is never paid for or sent twice.
- **Backup / export** — `python3 main.py export --out backup.json`
  (workspace + history, never secrets).
- **60 agents with skill files** — `python3 main.py agents` and
  `python3 main.py skills`; toggle agents in the dashboard.
- **Approval-first, always** — plan free, approve, run inside a
  token budget, QA Checker last, nothing sent without final approval.

## Updating / replacing your old folder

Unzip the new version, then copy your own `.env` and `outputs/`
folder (your history) into it — or unzip over the old folder and
keep `.env`, `venv`/`.venv` and `outputs/` untouched. Then:

```bash
python3 main.py doctor   # Agents loaded: 60
python3 main.py multi --file examples/tasks.txt --yes
```
