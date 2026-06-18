"""
V.E.R.O.N.I.C.A. LLM Client
Groq API — same free tier used by J.A.R.V.I.S.
"""
from __future__ import annotations
import os
from typing import Optional

_client = None


def _get_client():
    global _client
    if _client is None:
        try:
            from groq import Groq
            key = os.getenv("GROQ_API_KEY", "")
            if not key:
                raise ValueError("GROQ_API_KEY not set in .env")
            _client = Groq(api_key=key)
        except ImportError:
            raise RuntimeError("groq not installed. Run: pip install groq")
    return _client


def call_llm(
    system:      str,
    user:        str,
    model:       Optional[str] = None,
    temperature: float = 0.7,
    max_tokens:  int   = 512,
) -> Optional[str]:
    model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    try:
        c    = _get_client()
        resp = c.chat.completions.create(
            model=model,
            messages=[
                {"role": "system",  "content": system},
                {"role": "user",    "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=30,
        )
        text = resp.choices[0].message.content
        return text.strip() if text else None
    except Exception as e:
        if "rate_limit" in str(e).lower() or "429" in str(e):
            # Fallback to fast model
            fast = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
            if model != fast:
                return call_llm(system, user, model=fast,
                                temperature=temperature, max_tokens=max_tokens)
        return None


def call_llm_fast(
    system:     str,
    user:       str,
    max_tokens: int = 256,
) -> Optional[str]:
    return call_llm(
        system, user,
        model=os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant"),
        temperature=0.3,
        max_tokens=max_tokens,
    )
