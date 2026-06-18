"""U.L.T.R.O.N. LLM Client — Groq free tier"""
from __future__ import annotations
import os
from typing import Optional

_client = None

def _get():
    global _client
    if _client is None:
        from groq import Groq
        key = os.getenv("GROQ_API_KEY", "")
        if not key:
            raise RuntimeError("GROQ_API_KEY not set in .env")
        _client = Groq(api_key=key)
    return _client

def call_llm(system: str, user: str, model: str | None = None,
             temperature: float = 0.4, max_tokens: int = 1024) -> str | None:
    model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    try:
        r = _get().chat.completions.create(
            model=model,
            messages=[{"role":"system","content":system},{"role":"user","content":user}],
            temperature=temperature, max_tokens=max_tokens, timeout=30,
        )
        t = r.choices[0].message.content
        return t.strip() if t else None
    except Exception as e:
        if "rate_limit" in str(e).lower() or "429" in str(e):
            fast = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
            if model != fast:
                return call_llm(system, user, model=fast,
                                temperature=temperature, max_tokens=max_tokens)
        return None

def call_fast(system: str, user: str, max_tokens: int = 256) -> str | None:
    return call_llm(system, user,
                    model=os.getenv("GROQ_FAST_MODEL","llama-3.1-8b-instant"),
                    temperature=0.2, max_tokens=max_tokens)
