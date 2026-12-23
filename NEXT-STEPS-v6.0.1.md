# Next steps — v6.0.1 fix (do this now, in order)

Your doctor was perfect (v6.0.0, 60 agents, key ready True). The run
crash (`KeyError: 'dm'`, `KeyError: 'guardrail'`) happened because old
and new files got mixed in one folder. v6.0.1 fixes the crash in code,
but install it by CLEAN REPLACE so no old file survives.

## 1. Stop the server
In Terminal press Ctrl+C (if it is still running).

## 2. Clean replace (keep your key, venv and history)
In Finder, in `Downloads/AI Eng Course/Testing`:
1. Rename the old `agent-agency` folder to `agent-agency-old`.
2. Unzip `agent-agency-FINAL-v6.0.1-fixed.zip` there. You get a fresh
   `agent-agency` folder.
3. From `agent-agency-old` copy ONLY these three into the new folder:
   `.env`, `venv`, `outputs`. Copy nothing else.
4. Delete `agent-agency-old` later, after step 4 works.

## 3. Check
```
cd ~/Downloads/"AI Eng Course"/Testing/agent-agency
source venv/bin/activate
python3 main.py doctor
```
You must see: `Agent Agency v6.0.1`, `key ready: True`,
`Agents loaded: 60`. Send me this output (never the .env contents).

## 4. Run and test one task
```
python3 main.py serve
```
Open http://127.0.0.1:8000 and run:
`Design a post for today related to AI and Designers`
Expected team: Designer + Editor + Content + QA Checker, no 500 error.

## 5. Then multi-task
```
python3 main.py multi --file examples/tasks.txt --yes
```

## Important
- Do NOT run `pip freeze > requirements.txt` again — it overwrites the
  clean requirements file (that already happened once; v6.0.1 restores
  the clean one). Google packages are optional, only for Meet links.
- The zip contains no API key by design. Your key stays in your .env.
- Nothing is sent/posted without your final approval.
