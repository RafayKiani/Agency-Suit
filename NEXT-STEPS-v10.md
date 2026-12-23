# Agent Agency v10 FINAL — next steps

## What was fixed
1. **Results now show.** Ask "Create a social media post for LinkedIn,
   Facebook and Instagram about AI agents" and the Result Vault opens
   with the image at each exact platform size, title, caption, hashtags,
   alt text, and PNG / SVG / caption / full-pack downloads.
2. **APIs connect for real.** Connections → paste key → **Save & test
   live**. Monday.com, Slack, Notion, Jira, HubSpot, GitHub, Groq /
   OpenAI / Gemini and 20+ more are verified against the real platform.
3. **84 agents** with upgraded skills (24 new specialists).

## Run it (Mac)
```bash
# 1. Rename the old folder, unzip v10 in the same place
# 2. Copy ONLY these from the old folder: .env, venv, outputs
source venv/bin/activate
pip install --only-binary=:all: -r requirements.txt
python3 main.py doctor        # must show v10.0.0, 84 agents
python3 main.py serve         # http://127.0.0.1:8000
```

## Connect Monday.com
1. Monday profile picture → Developers → My Access Tokens → copy token.
2. In Agent Agency: Connections → Monday.com → paste token + Board ID
   (the number in your board URL) → **Save & test live**.
3. Green "Connected · your name" = verified. Push tasks from the card
   or from any Result Vault.

## AI keys (optional, for live writing + captions)
Connections → Groq AI / OpenAI / Google Gemini → paste key → Save &
test live. Or put `GROQ_API_KEY=...` in `.env` for the local engine.

## Push to GitHub
The package is clean: no `.env`, no databases, no outputs, no caches.
```bash
git init && git add . && git commit -m "Agent Agency v10 FINAL"
git branch -M main
git remote add origin <your-repo-url>
git push -u origin main
```
Never commit `.env` — it is already in `.gitignore`.
