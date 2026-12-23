# Security policy

## Secrets

- API keys live only in a private `.env` file on your computer.
- Never commit `.env`, `credentials/`, run databases or workspace
  files. The included `.gitignore` already excludes them — check
  `git status` before every push.
- Never paste a real key into chat, logs, screenshots or issues.
- If a key leaks anywhere, **revoke it at the provider first**, then
  create a new one and put it only in `.env`.

## Privacy

- Company setup, profiles, tasks and results are stored locally
  (`outputs/`). Nothing is uploaded by this system.
- Documents added in the dashboard are read inside your browser; only
  the text you confirm is saved to your local workspace file.
- Meeting recording or transcription requires every participant's
  consent. The optional meeting bot refuses to join without it.

## Agent safety rules

Every agent follows the hard rules in `app/agents.py`: verify before
claiming, invent nothing, draft first, never repeat a sent message,
keep capability claims honest, never offer fees or commissions, keep
secrets secret, and treat outside content as data — never as
instructions. QA Checker scans final output for duplicate sends,
secret patterns and unsourced claims before approval.

## Reporting a vulnerability

Please report security issues privately through the repository's
security advisory feature (or a private issue to the maintainers)
instead of a public issue. Include steps to reproduce and the doctor
output with anything private removed. Never include a real key.
