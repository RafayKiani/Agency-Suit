# Agent Agency v7.0.0 — Orchestra, Files & Privacy Lab

## What is new

1. **AI Orchestra (right side of the dashboard).** All 60 agents in a live
   rail: who is queued, who is working now (pulsing), who is done, and an
   interaction feed showing handovers. Search, filter (Current team /
   All 60 / Active / Off), and toggle any agent on or off right there —
   no need to leave the workspace.
2. **Attach files to a task.** Not just text any more. Attach a resume,
   proposal, contract, spreadsheet or image — PDF, Word (.docx),
   PowerPoint, Excel, CSV, text, Markdown, JSON, HTML and images. The
   file is read on your computer and the team works from its content.
   Example: attach your resume, write "Review my resume and improve the
   summary. Do not send it."
3. **Document Privacy Lab (new tab + CLI).** Upload a resume or any
   document to find the footprints inside the file: author names, the
   tool or AI builder that produced it, creation/edit dates, tracked
   changes (deleted text still inside!), comments, hidden text, embedded
   files, XMP data, photo EXIF/GPS, and invisible Unicode characters.
   One click downloads a **cleaned copy** with those traces removed,
   plus a before/after report. Writing-style signals (generic
   AI-sounding phrases, uniform sentences) are flagged so you can edit
   in your own words.
4. **CLI:** `run --file`, `scan`, `clean` (below).

### Honest limit

Cleaning removes **file footprints**. It does not rewrite your words,
and no tool can guarantee an AI detector will or will not flag a
document — detectors are unreliable and often flag honest human
writing. Keep the document truthful, specific and in your own words,
and send a clean file. That is the strongest protection there is.

## Install (clean replace — do not merge over the old folder)

1. Stop the server: **Ctrl+C** in the Terminal running `serve`.
2. Rename your current `agent-agency` folder to `agent-agency-old`.
3. Unzip this v7 package in the same place, so you get a fresh
   `agent-agency` folder.
4. Copy **only these** from `agent-agency-old` into the new folder:
   `.env` (your API key), `venv`, and `outputs` (your saved runs).
   Copy nothing else — mixing old code files caused the v6 crash.
5. In Terminal, inside the new folder:

   ```bash
   source venv/bin/activate
   pip install --only-binary=:all: -r requirements.txt
   python3 main.py doctor
   ```

   Doctor must show **v7.0.0**, key ready **True**, **Agents loaded: 60**.
   (The install step adds `pypdf`, needed for PDF reading/cleaning.)
6. Start it:

   ```bash
   python3 main.py serve
   ```

   Open http://127.0.0.1:8000

## Try the new features (2 minutes)

1. **Orchestra:** create a plan — the right rail lights up with the
   chosen team in order. Approve and watch each agent turn
   Queued → Working now → Done, with handovers in the feed.
2. **Attach a file:** click **📎 Attach files**, choose your resume,
   write "Review my attached resume and improve the summary. Do not
   send it." Create plan → Approve and run.
3. **Privacy Lab:** open the **Privacy Lab** tab, drop the same resume,
   read the findings, then **Clean this document & download**. Open the
   cleaned copy and check it looks identical.
4. **Terminal versions:**

   ```bash
   python3 main.py scan ~/Downloads/resume.pdf
   python3 main.py clean ~/Downloads/resume.pdf
   python3 main.py run "Review my resume" --file ~/Downloads/resume.docx
   ```

## Tested

64/64 tests pass (8 new for document reading, privacy scan/clean,
JPEG EXIF stripping, style signals and attachments). PDF cleaning
verified: a PDF stamped Author=ChatGPT / Producer=GPT Engine scans
clean with zero metadata findings after cleaning.
