# Deployment

## Local (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --only-binary=:all: -r requirements.txt
python3 main.py serve
```

Dashboard: http://127.0.0.1:8000. The server binds to localhost by
default, so it is not reachable from other devices.

## Docker

```bash
cp .env.example .env   # add your provider key if you want live writing
docker compose up --build
```

The image runs as a non-root user, includes a health check on
`/api/health`, and mounts `outputs/` and `credentials/` so your data
survives container rebuilds.

## Sharing or hosting for a team

This release is designed as a **local, single-user** system: there is
no login, and workspace data is stored in local files. Before exposing
it beyond your own computer:

1. Put it behind authentication and HTTPS (a reverse proxy you trust).
2. Keep `.env` and `credentials/` out of the image and the repository.
3. Set a token budget (`TOKEN_BUDGET_PER_RUN`) to cap provider spend.
4. Back up `outputs/` before upgrades.

## Upgrades

Your `.env`, `credentials/` and `outputs/` are never overwritten by an
upgrade. Replace the code, run `python3 main.py doctor`, then run the
tests: `python -m pytest -q`.
