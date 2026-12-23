# Setup guide

Agent Agency runs locally. Planning and routing need **no installation
and no API key**. The web dashboard needs a small Python environment.

## 1. Get the code

```bash
git clone <your-repository-url> agent-agency
cd agent-agency
```

Or unzip the release package and open the `agent-agency` folder.

## 2. Set up your company

```bash
python3 main.py setup
```

Write your agency or company name, then add a short profile — or press
Enter to skip and use the sample persona. You can change this any time
from the dashboard (Edit setup) or by running setup again.

## 3. Check the system

```bash
python3 main.py doctor
```

The doctor reports Python, optional packages, your company setup,
provider status (key ready: true/false — never the key itself) and the
agent count.

## 4. Try a task (no installation needed)

```bash
python3 main.py run "Plan our top 3 priorities this week"
python3 main.py approve 1
```

The first command creates a plan at 0 tokens. Approving runs the team
and prints the final result.

## 5. Start the web dashboard

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install --only-binary=:all: -r requirements.txt
python3 main.py serve
```

Open http://127.0.0.1:8000. First run asks for your company name, then
your details or Skip. Use the Agents tab to activate or deactivate
agents.

## 6. Optional: live agent writing

```bash
cp .env.example .env
```

Edit `.env`: choose one provider and add your own key, for example
`LLM_PROVIDER=groq` with `GROQ_API_KEY=<your key>`. Never commit
`.env` and never paste a real key into chat or screenshots.

## 7. Optional: Google Meet tools

See `GOOGLE_MEET.md`. A separate Python 3.12/3.13 environment is
recommended for the Google libraries:

```bash
python3.12 -m venv .venv-google
source .venv-google/bin/activate
pip install --only-binary=:all: -r requirements.txt -r requirements-google.txt
```

## 8. Optional: Docker

```bash
cp .env.example .env
docker compose up --build
```

Open http://127.0.0.1:8000.

## Troubleshooting

- **Dashboard packages missing:** activate `.venv` and reinstall
  `requirements.txt` (step 5).
- **Offline brief mode:** no provider key is set. Planning still
  works; add a key in `.env` for live writing (step 6).
- **Port already in use:** `python3 main.py serve --port 8001`.
- **Start fresh:** delete `outputs/workspace.json` and
  `outputs/runs.db`, then run setup again. Your `.env` is untouched.
