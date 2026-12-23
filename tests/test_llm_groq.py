import sys
import types

from app.config import Settings
from app.llm import ask


def test_groq_key_alone_goes_live(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "test")
    s = Settings.from_env()
    assert s.llm_provider == "groq" and s.llm_ready()
    assert s.llm_model() == "openai/gpt-oss-120b"


def test_groq_request_shape(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    seen = {}

    class Resp:
        status_code = 200
        headers = {}

        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": "ok"}}]}

    fake = types.SimpleNamespace(
        post=lambda url, **kw: (seen.update(url=url, **kw), Resp())[1]
    )
    monkeypatch.setitem(sys.modules, "httpx", fake)
    assert ask("hi", Settings(llm_provider="groq")) == "ok"
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["json"]["model"] == "openai/gpt-oss-120b"
