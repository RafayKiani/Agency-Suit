# Agent Agency v12 FULL PACK — next steps

This is the complete system in one zip. Nothing from earlier versions
was removed.

## 1. Install (one time)
```bash
unzip agent-agency-v12-FULL-PACK.zip
cd agent-agency
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install --only-binary=:all: -r requirements.txt
```
Coming from an older folder? Rename the old folder first, unzip, then
copy ONLY `.env`, `venv`/`.venv` and `outputs` from the old folder.

## 2. Check + set up
```bash
python3 main.py doctor
python3 main.py setup
```

## 3. Run it your way
- **Full local system:** `python3 main.py serve` then open
  - `/` classic dashboard · `/workspace` Live Meeting workspace ·
    `/engine` classic engine
- **Browser only, no install:** open `workspace.html` and connect a
  Groq/OpenAI/Gemini key (or your company API) in Connections.
- **Terminal:** `python3 main.py` (chat), `run`, `multi`, `queue`,
  `templates`, `brief`, `scan`/`clean` (Privacy Lab), `agents`.

## 4. First real test
1. Connections → paste a Groq key → **Save & test live**.
2. Live Meeting → "Create today's LinkedIn post for our agency".
3. Proof the command, **Approve plan & run**, watch the team work.
4. Download the PNG at 1200×627 and copy the caption from the result.

## 5. Push to GitHub
The pack is GitHub-clean: no `.env`, no databases, no outputs, no
caches. CI runs the full test suite (`python3 -m pytest tests -q`).
