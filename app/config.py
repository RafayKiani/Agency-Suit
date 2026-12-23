"""Configuration. Works with zero dependencies: .env is parsed by hand.

Planning costs 0 tokens. Tokens are spent only after the user approves
the plan, inside a hard per-run budget.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
VERSION = "12.0.0"

# quality mode -> (default token budget per run, output-cap multiplier)
QUALITY_MODES = {
    "eco": (2200, 0.6),  # fewest tokens, short crisp output
    "balanced": (3500, 1.0),  # recommended: quality with low cost
    "deep": (6000, 1.6),  # long research or a large deliverable
}


def load_dotenv(path: Path | None = None) -> None:
    """Load KEY=value lines from .env without overwriting real env vars."""
    env_file = path or (PROJECT_ROOT / ".env")
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass
class Settings:
    llm_provider: str = "none"
    timezone: str = "UTC"
    database_path: Path = PROJECT_ROOT / "outputs" / "runs.db"
    google_credentials_file: Path = PROJECT_ROOT / "credentials" / "credentials.json"
    google_token_file: Path = PROJECT_ROOT / "credentials" / "token.json"
    bot_name: str = "Agent Agency Notes"
    quality_mode: str = "balanced"
    token_budget: int = 3500

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()

        def p(name: str, default: Path) -> Path:
            value = os.getenv(name)
            if not value:
                return default
            path = Path(value)
            return path if path.is_absolute() else PROJECT_ROOT / path

        provider = os.getenv("LLM_PROVIDER", "none").strip().lower()
        # Forgiving setup: a Groq key alone is enough to go live.
        if provider in ("", "none") and os.getenv("GROQ_API_KEY"):
            provider = "groq"
        mode = os.getenv("QUALITY_MODE", "balanced").strip().lower()
        if mode not in QUALITY_MODES:
            mode = "balanced"
        budget = QUALITY_MODES[mode][0]
        raw_budget = os.getenv("TOKEN_BUDGET_PER_RUN", "").strip()
        if raw_budget.isdigit() and int(raw_budget) > 0:
            budget = int(raw_budget)
        return cls(
            llm_provider=provider,
            timezone=os.getenv("TIMEZONE", "UTC"),
            database_path=p("DATABASE_PATH", PROJECT_ROOT / "outputs" / "runs.db"),
            google_credentials_file=p(
                "GOOGLE_CREDENTIALS_FILE",
                PROJECT_ROOT / "credentials" / "credentials.json",
            ),
            google_token_file=p(
                "GOOGLE_TOKEN_FILE", PROJECT_ROOT / "credentials" / "token.json"
            ),
            bot_name=os.getenv("BOT_NAME", "Agent Agency Notes"),
            quality_mode=mode,
            token_budget=budget,
        )

    @property
    def cap_multiplier(self) -> float:
        return QUALITY_MODES.get(self.quality_mode, QUALITY_MODES["balanced"])[1]

    def llm_model(self) -> str:
        return {
            "groq": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            "openai": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "anthropic": os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
            "gemini": os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
        }.get(self.llm_provider, "-")

    def llm_fast_model(self) -> str:
        """Optional cheaper model for simple agents. Empty = main model."""
        return {
            "groq": os.getenv("GROQ_FAST_MODEL", ""),
            "openai": os.getenv("OPENAI_FAST_MODEL", ""),
            "anthropic": os.getenv("ANTHROPIC_FAST_MODEL", ""),
            "gemini": os.getenv("GEMINI_FAST_MODEL", ""),
        }.get(self.llm_provider, "").strip()

    def llm_ready(self) -> bool:
        key = {
            "groq": "GROQ_API_KEY",
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "gemini": "GEMINI_API_KEY",
        }.get(self.llm_provider)
        return bool(key and os.getenv(key))
