# Commands, step by step

Run every command inside the `agent-agency` folder.

## First time

```bash
python3 main.py setup     # company name, optional details, or skip
python3 main.py doctor    # health check
```

## Dashboard

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --only-binary=:all: -r requirements.txt
python3 main.py serve     # http://127.0.0.1:8000
```

In the dashboard: write a task, create the plan (0 tokens), approve
and run, then read the final result in the green box. Use the Agents
tab to activate or deactivate agents.

## Tasks from the terminal

```bash
python3 main.py run "Plan a launch campaign for our new service"
python3 main.py approve 1
python3 main.py history
```

- `run` creates a plan only. Add `--yes` to approve immediately.
- Add `--disable dm,content` to deactivate agents for one run.
- Add `--json` to print the raw plan as JSON.
- Approving a completed run again reuses the cache (0 new tokens).

## Explore the team

```bash
python3 main.py agents    # all 60 agents, with on/off state
python3 main.py skills    # skill file for every agent
python3 main.py chat      # interactive mode, one task at a time
```

Inside chat, `doctor`, `agents`, `skills`, `history`, `help` and
`exit` also work. Terminal commands typed in chat are recognised and
never sent to the agents as tasks.

## Meetings

```bash
python3 main.py meet brief "Client kickoff"
python3 main.py meet transcript examples/meeting_transcript.txt
python3 main.py meet create --title "Client kickoff" --minutes 30
```

Briefs and transcripts work without Google. Creating real Meet links
needs the optional setup in `GOOGLE_MEET.md`.

## Tests and lint

```bash
pip install --only-binary=:all: -r requirements-dev.txt
python -m pytest -q
python -m ruff check main.py app tests
```

## Publish to GitHub

```bash
git init
git add .
git status        # confirm .env and outputs/ are NOT listed
git commit -m "Agent Agency v6.0.0"
git branch -M main
git remote add origin <your-repository-url>
git push -u origin main
```

## Multi-task (many jobs at once)

```bash
python3 main.py multi "Task one" "Task two" "Task three"
python3 main.py multi --file examples/tasks.txt        # plan all, 0 tokens
python3 main.py approve-all                            # run every waiting plan
python3 main.py multi --file examples/tasks.txt --yes  # plan + run all
python3 main.py queue                                  # task board
python3 main.py templates                              # ready-made agency tasks
python3 main.py brief                                  # daily brief
python3 main.py export --out backup.json               # backup, no secrets
```

One task per line in the file. Tags: `[high]` / `[low]` priority,
`Client Name | task` for the client. Keep your `.env`, `venv` and
`outputs/` when replacing an old folder with a new version.
