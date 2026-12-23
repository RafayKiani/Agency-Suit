# Google Meet integration - what is real, what is not

## The honest picture

The reel shows agents sitting in a call like people. Google does **not** provide
an official API for your own bot to join a Google Meet call, listen and speak.
Anyone selling that is using a third-party meeting-bot service or fragile browser
automation. This package gives you everything official, plus an optional
third-party adapter with consent guardrails.

| Level | What you get | Official? | Included? |
|---|---|---|---|
| 1. Brief + Meet link | Calendar event, real Meet link, agent agenda inside | Yes (Calendar API) | Yes |
| 2. Space + transcripts | Create meeting spaces; read transcripts after the call | Yes (Meet API) | Yes |
| 3. Live in-call bot | A bot participant that records/transcribes live | No - third-party | Optional adapter |

## One-time Google Cloud setup (levels 1-2)

1. Go to https://console.cloud.google.com and create a project, e.g. `agent-agency`.
2. **APIs & Services > Library**: enable **Google Calendar API** and **Google Meet API**.
3. **APIs & Services > OAuth consent screen**: choose External, add your own
   Google account as a test user.
4. **APIs & Services > Credentials > Create credentials > OAuth client ID**,
   application type **Desktop app**.
5. Download the JSON and save it as `credentials/credentials.json` in this project.
6. Install the Google libraries and run your first command. Use
   **Python 3.12/3.13** for this: on Python 3.15, `cryptography` (pulled
   in by `google-auth`) has no ready wheel on Intel Macs and pip fails
   building it with an OpenSSL error. That is why Google is a separate
   optional file, `requirements-google.txt`, and not in the core
   `requirements.txt`. Do not install OpenSSL to fix it.

```bash
python3.12 -m venv .venv-google
source .venv-google/bin/activate
pip install --only-binary=:all: -r requirements.txt -r requirements-google.txt
python3 main.py meet create --title "Client sprint kickoff" --minutes 30
```

7. A browser window opens once for Google consent. After that,
   `credentials/token.json` is saved and you will not be asked again.
   Both files are git-ignored. Never share them.

## Commands

```bash
# Agenda + which agents own what (no Google account needed)
python3 main.py meet brief "Dubai recruiter call"

# Real calendar event + Meet link. Invites are NOT emailed automatically.
python3 main.py meet create --title "Dubai recruiter call" --minutes 30 \
  --attendees recruiter@example.com

# Instant meeting space via the Meet API
python3 main.py meet space

# After any meeting: turn a transcript into summary/decisions/actions/follow-up
python3 main.py meet transcript examples/meeting_transcript.txt
python3 main.py meet transcript my_transcript.txt --live
```

## Transcripts - the fine print

- In Google Meet, transcription/recording must be turned on during the call.
- Reading conference records and transcripts through the Meet API generally
  requires **Google Workspace** with the feature enabled by your admin.
  A personal Gmail account may get a 403 - that is Google's policy, not a bug.
- No Workspace? Download/paste the transcript text into a `.txt` file and use
  `meet transcript` - the agents do the same work from the text.

## Level 3: live bot (optional, paid, consent required)

`app/integrations/meeting_bot.py` talks to Recall.ai, a meeting-bot provider.
To use it: create an account there, put `RECALL_API_KEY` in `.env`, confirm
current pricing/endpoints in their docs, get **every participant's consent**,
then:

```bash
python3 main.py meet bot-join https://meet.google.com/abc-defg-hij --consent
```

The command refuses to run without `--consent`. The bot only takes notes; it
never speaks, sends messages or makes decisions. Check client/company policy
and local recording law before any recorded call.
