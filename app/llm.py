"""Optional LLM providers (Groq / OpenAI / Anthropic / Gemini), token-lean.

Every call carries an explicit output cap, a low temperature for factual
agents, and (on Groq gpt-oss models) a reasoning effort, so the API
never spends tokens on long thinking or rambling for a simple step.
Usage returned by the provider is captured and reported per run.

No key = offline mode: planning still works, execution gives briefs.
"""

from __future__ import annotations

import os
import time

from .config import Settings


class LLMError(RuntimeError):
    pass


def estimate_tokens(text: str) -> int:
    """Cheap local estimate (~4 chars/token). No API call needed."""
    return max(1, (len(text) + 3) // 4)


def _usage(data: dict, prompt: str, text: str) -> dict:
    raw = data.get("usage") or {}
    prompt_tokens = raw.get("prompt_tokens") or raw.get("input_tokens")
    completion_tokens = raw.get("completion_tokens") or raw.get("output_tokens")
    if prompt_tokens is None:
        meta = data.get("usageMetadata") or {}
        prompt_tokens = meta.get("promptTokenCount")
        completion_tokens = meta.get("candidatesTokenCount")
    estimated = prompt_tokens is None
    prompt_tokens = int(prompt_tokens or estimate_tokens(prompt))
    completion_tokens = int(completion_tokens or estimate_tokens(text))
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "estimated": estimated,
    }


def ask_with_usage(
    prompt: str,
    settings: Settings,
    max_tokens: int = 600,
    temperature: float = 0.2,
    reasoning: str = "low",
    model: str | None = None,
) -> dict | None:
    """One capped LLM call. Returns {text, usage, model} or None offline."""
    if not settings.llm_ready():
        return None
    try:
        import httpx
    except ImportError as exc:
        raise LLMError(
            "httpx is not installed. Run: "
            "pip install --only-binary=:all: -r requirements.txt"
        ) from exc
    provider = settings.llm_provider
    chosen = model or settings.llm_model()
    try:
        if provider == "groq":
            payload = {
                "model": chosen,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            # gpt-oss reasoning tokens are billed too: keep simple
            # steps on low effort, research/analysis on medium.
            if "gpt-oss" in chosen and reasoning in ("low", "medium", "high"):
                payload["reasoning_effort"] = reasoning
            # Free plan limits are tight: retry a 429 once, never loop.
            for attempt in range(2):
                response = httpx.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
                    json=payload,
                    timeout=90,
                )
                if response.status_code == 429 and attempt == 0:
                    wait = min(float(response.headers.get("retry-after", "20")), 65)
                    time.sleep(wait)
                    continue
                response.raise_for_status()
                data = response.json()
                text = data["choices"][0]["message"]["content"]
                return {
                    "text": text,
                    "model": chosen,
                    "usage": _usage(data, prompt, text),
                }
        if provider == "openai":
            response = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                json={
                    "model": chosen,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                },
                timeout=90,
            )
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"]
            return {"text": text, "model": chosen, "usage": _usage(data, prompt, text)}
        if provider == "anthropic":
            response = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": os.environ["ANTHROPIC_API_KEY"],
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": chosen,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=90,
            )
            response.raise_for_status()
            data = response.json()
            text = "".join(block.get("text", "") for block in data["content"])
            return {"text": text, "model": chosen, "usage": _usage(data, prompt, text)}
        if provider == "gemini":
            response = httpx.post(
                "https://generativelanguage.googleapis.com/v1beta/"
                f"models/{chosen}:generateContent",
                params={"key": os.environ["GEMINI_API_KEY"]},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "maxOutputTokens": max_tokens,
                        "temperature": temperature,
                    },
                },
                timeout=90,
            )
            response.raise_for_status()
            data = response.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return {"text": text, "model": chosen, "usage": _usage(data, prompt, text)}
    except Exception as exc:  # network, auth, quota, shape changes
        raise LLMError(f"{provider} request failed: {exc}") from exc
    return None


def ask(prompt: str, settings: Settings, **kwargs) -> str | None:
    """Backward-compatible text-only wrapper."""
    result = ask_with_usage(prompt, settings, **kwargs)
    return result["text"] if result else None
