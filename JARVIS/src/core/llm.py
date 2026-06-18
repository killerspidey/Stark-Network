"""
J.A.R.V.I.S. LLM Client
Primary brain powered by Groq API (free tier available).
Supports fast and powerful model routing.
"""

from __future__ import annotations
import os
import time
from typing import Optional, List, Dict, Any, Generator
from ..core.debug import debug_log, info_log


# Groq client - lazy init so app loads without key
_groq_client = None


def _get_client():
    global _groq_client
    if _groq_client is None:
        try:
            from groq import Groq
            api_key = os.getenv("GROQ_API_KEY", "")
            if not api_key:
                raise ValueError("GROQ_API_KEY not set. Add it to your .env file.")
            _groq_client = Groq(api_key=api_key)
        except ImportError:
            raise ImportError("groq package not installed. Run: pip install groq")
    return _groq_client


def call_groq(
    system_prompt: str,
    user_message: str,
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 1024,
    timeout: float = 30.0,
) -> Optional[str]:
    """
    Single call to Groq API. Returns text response or None on failure.
    
    Model routing:
    - Default: llama-3.3-70b-versatile (smart, ~1-2s)
    - Fast: llama-3.1-8b-instant (very fast, ~0.3s, for simple tasks)
    """
    if model is None:
        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        client = _get_client()
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )
        text = response.choices[0].message.content
        if text and text.strip():
            debug_log(f"groq response: {len(text)} chars", "llm")
            return text.strip()
        return None
    except Exception as e:
        err = str(e)
        # Rate limit handling
        if "rate_limit" in err.lower() or "429" in err:
            debug_log(f"Groq rate limit hit, trying fast model...", "llm")
            if model != os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant"):
                return call_groq(
                    system_prompt, user_message,
                    model=os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant"),
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=timeout,
                )
        debug_log(f"Groq call failed: {err}", "llm")
        return None


def call_groq_fast(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.3,
    max_tokens: int = 256,
) -> Optional[str]:
    """Quick call using the fast model. For intent detection, classification, etc."""
    fast_model = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
    return call_groq(system_prompt, user_message, model=fast_model,
                     temperature=temperature, max_tokens=max_tokens, timeout=10.0)


def call_groq_with_history(
    system_prompt: str,
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 1024,
) -> Optional[str]:
    """Multi-turn conversation with full message history."""
    if model is None:
        model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    full_messages = [{"role": "system", "content": system_prompt}] + messages

    try:
        client = _get_client()
        response = client.chat.completions.create(
            model=model,
            messages=full_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=30.0,
        )
        text = response.choices[0].message.content
        return text.strip() if text and text.strip() else None
    except Exception as e:
        debug_log(f"Groq multi-turn failed: {e}", "llm")
        # Fallback to fast model on rate limit
        if "rate_limit" in str(e).lower() or "429" in str(e):
            fast = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
            if model != fast:
                return call_groq_with_history(system_prompt, messages,
                                               model=fast, temperature=temperature,
                                               max_tokens=max_tokens)
        return None


def check_groq_connection() -> bool:
    """Test if Groq API is reachable and key is valid."""
    try:
        result = call_groq_fast("You are a test.", "Say 'OK' and nothing else.", max_tokens=5)
        return result is not None
    except Exception:
        return False
