# Agent Agency v9 FINAL — full system restored, one synced package

## What was fixed
v8 shipped only 3 files, so the Python engine, skills, tests and
integrations looked missing. v9 restores **everything** in one package:
the complete v7 Python system + v8 Live Meeting/Deliverable Studio +
the new live-regions interface (ChatGPT/Claude/Gemini/Grok inspired).
The web workspace and this package run the **identical interface file**.

## Inside v9
- 60 agents + every SKILL.md, presets, toggles, AI Orchestra rail
- Python engine: orchestrator, router, multi-task queue, documents,
  storage, token budget, Groq LLM runs (your key stays in your .env)
- Live Meeting Room: voice/device commands, live timers, captions,
  queue with estimate/elapsed/next, remove/reorder/pause
- Deliverable Studio: letterhead, invoice, social design, proposal,
  client-finder kit, ask-the-client script — PDF/PNG, 4 variants
- Document Privacy Lab: browser + CLI scan/clean (metadata, tracked
  changes, comments, hidden text, EXIF/GPS, invisible characters)
- Knowledge-first answers, internet only with your approval, approvals,
  templates, daily brief, backup/restore, audit log
- Google Meet/Calendar integrations, meeting bot
- Live regions bar (Engine / Now / Next / Queue / Approvals, always
  synced), command palette (Cmd/Ctrl+K), press / to command
- Full pytest suite including new v9 sync tests

## Install (clean replace — your data stays safe)
1. Stop the old server: Ctrl+C. Rename `agent-agency` to
   `agent-agency-old`.
2. Unzip v9 in the same place (fresh `agent-agency` folder).
3. Copy **only** `.env`, `venv`, `outputs` from the old folder.
4. In Terminal inside the new folder:
   ```bash
   source venv/bin/activate
   pip install --only-binary=:all: -r requirements.txt
   python3 main.py doctor
   ```
   Only `requirements.txt` is required. `requirements-google.txt` is
   optional (Meet/Calendar), `requirements-dev.txt` is tests only.
   Doctor must show **v9.0.0**, 60 agents, key True.
5. Start:
   ```bash
   python3 main.py serve
   ```
   Open http://127.0.0.1:8000 — new workspace. The classic engine
   dashboard (real LLM runs, history) is at http://127.0.0.1:8000/engine
   The Engine live region confirms the local engine is connected.

## Try it (2 minutes)
1. Press Cmd/Ctrl+K, choose "Create a letterhead" — or say it by voice.
2. Queue 3 tasks; watch Now / Next / Queue regions stay synced.
3. Studio -> upload logo -> "Create a different design" -> PDF.
4. Privacy Lab -> drop your resume -> scan -> clean & download.
5. Terminal: `python3 main.py scan ~/Downloads/resume.pdf`

## Honest limits
- Voice hearing needs Chrome/Edge microphone permission; typing the
  same command works everywhere.
- Cleaning removes file footprints; no tool can guarantee an AI
  detector result. Keep documents truthful and in your own words.
- Nothing is sent, posted or paid without your approval.
