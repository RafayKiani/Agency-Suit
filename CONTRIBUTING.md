# Contributing

Thanks for helping improve Agent Agency.

## Quick start for contributors

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --only-binary=:all: -r requirements-dev.txt
python -m pytest -q
python main.py doctor
```

## Ground rules

- **No secrets, ever.** Never commit `.env`, credentials, run databases
  or personal profiles. Tests and examples use sample data only.
- **Approval-first stays.** New features must not send, submit, post or
  pay without explicit user approval.
- **Honest by design.** Agents verify before claiming and label
  anything unverified. Do not weaken the hard rules in
  `app/agents.py`.
- **One source of truth.** Agent definitions live in
  `app/data/agents.json`; skill files under `skills/` mirror them.
  Update both together.
- **English, plain and clear.** UI text, docs and code comments use
  simple English with no clutter.

## Adding or upgrading an agent skill

1. Edit the agent entry in `app/data/agents.json` (mission, skills,
   workflow, outputs, guardrail, quality checks, keywords).
2. Mirror the change in `skills/<agent-id>/SKILL.md`.
3. Add or update a routing test in `tests/`.
4. Run the full test suite and the doctor.

## Pull requests

Keep changes focused, describe the user-visible effect, and include
test results. CI runs lint, tests, the doctor and a basic secret scan
on Python 3.11–3.13.
