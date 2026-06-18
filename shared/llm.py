"""
Stark Network — Shared Groq LLM Client
One implementation. All five agents import from here.
Rate-limit fallback to fast model is automatic.
"""
from __future__ import annotations
import os
from typing import Optional, List, Dict

_client = None


def _get():
    global _client
    if _client is None:
        try:
            from groq import Groq
            key = os.getenv("GROQ_API_KEY", "")
            if not key:
                raise RuntimeError(
                    "GROQ_API_KEY not set. "
                    "Get a free key at https://console.groq.com and add it to .env"
                )
            _client = Groq(api_key=key)
        except ImportError:
            raise RuntimeError("groq not installed: pip install groq")
    return _client


def call(
    system:      str,
    user:        str,
    model:       str | None = None,
    temperature: float = 0.7,
    max_tokens:  int   = 1024,
    timeout:     float = 30.0,
) -> str | None:
    """Single-turn LLM call. Returns text or None on failure."""
    model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    try:
        r = _get().chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        text = r.choices[0].message.content
        return text.strip() if text else None
    except Exception as e:
        err = str(e)
        if "rate_limit" in err.lower() or "429" in err:
            fast = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
            if model != fast:
                return call(system, user, model=fast,
                            temperature=temperature, max_tokens=max_tokens)
        return None


def call_fast(system: str, user: str, max_tokens: int = 256) -> str | None:
    """Fast model call — for classification, intent detection, quick queries."""
    return call(system, user,
                model=os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant"),
                temperature=0.2,
                max_tokens=max_tokens,
                timeout=10.0)


def call_with_history(
    system:      str,
    messages:    List[Dict[str, str]],
    model:       str | None = None,
    temperature: float = 0.7,
    max_tokens:  int   = 1024,
) -> str | None:
    """Multi-turn call with full message history."""
    model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    full = [{"role": "system", "content": system}] + messages
    try:
        r = _get().chat.completions.create(
            model=model,
            messages=full,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=30.0,
        )
        text = r.choices[0].message.content
        return text.strip() if text else None
    except Exception as e:
        if "rate_limit" in str(e).lower() or "429" in str(e):
            fast = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
            if model != fast:
                return call_with_history(system, messages, model=fast,
                                         temperature=temperature, max_tokens=max_tokens)
        return None


def ping() -> bool:
    """Test if Groq is reachable and key is valid."""
    try:
        result = call_fast("You are a test.", "Reply OK.", max_tokens=4)
        return result is not None
    except Exception:
        return False
