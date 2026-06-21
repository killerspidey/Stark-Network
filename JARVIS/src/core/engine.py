"""
J.A.R.V.I.S. Reply Engine  — v3.0
Orchestrates: RAG memory → intent routing → local tools OR agent bus → response.

Flow per query:
  1. Retrieve relevant memory (RAG)
  2. Build context (system prompt + memory + working history)
  3. Classify intent: local or delegate to sub-agent?
  4. If delegate → agent bus dispatches to FRIDAY/VERONICA/EDITH/ULTRON
  5. If local → LLM + tool loop (up to MAX_TOOL_LOOPS)
  6. Store turn in memory, return response
"""
from __future__ import annotations
import os
import sys
import time
import asyncio
import threading
from typing import Optional, Callable, List, Dict

from ..core.llm        import call_groq_with_history, call_groq_fast
from ..core.system_prompt import build_system_prompt
from ..core.debug      import debug_log, info_log
from ..core.config     import JarvisConfig
from ..utils.memory    import Memory
from ..tools.dispatcher import ToolDispatcher, extract_tool_call, strip_tool_calls

MAX_TOOL_LOOPS = 5

# ── Agent bus import (optional — graceful if shared/ not on path) ────────────
_bus = None
_bus_lock = threading.Lock()


def _get_bus():
    global _bus
    with _bus_lock:
        if _bus is None:
            try:
                # Add STARK_NETWORK/ root so 'shared' package is importable
                import sys
                from pathlib import Path
                net_root = Path(__file__).parent.parent.parent.parent
                if str(net_root) not in sys.path:
                    sys.path.insert(0, str(net_root))
                from shared.agent_bus import AgentBus
                _bus = AgentBus()
                info_log("Agent bus initialised")
            except ImportError:
                debug_log("Agent bus not available (shared/ not on path)", "engine")
    return _bus


class ReplyEngine:
    """
    JARVIS master reply engine.
    Routes between local execution and sub-agent delegation.
    """

    def __init__(
        self,
        config:          JarvisConfig,
        memory:          Memory,
        on_status:       Optional[Callable[[str], None]] = None,
        on_text_chunk:   Optional[Callable[[str], None]] = None,
    ):
        self.cfg           = config
        self.memory        = memory
        self.on_status     = on_status or (lambda _: None)
        self.on_text_chunk = on_text_chunk
        self.dispatcher    = ToolDispatcher(
            memory=memory,
            status_callback=self.on_status,
        )
        # Try to get the agent bus (may not be available if JARVIS is running standalone)
        self._bus = _get_bus()

    def reply(self, user_query: str) -> str:
        """
        Main entry point. Routes to agent bus or local engine.
        Always synchronous from the caller's perspective.
        """
        debug_log(f"Query: '{user_query}'", "engine")
        t_start = time.monotonic()

        # ── 1. Check if a sub-agent should handle this ────────────────────────
        if self._bus:
            delegated = self._try_delegate(user_query)
            if delegated:
                elapsed = time.monotonic() - t_start
                debug_log(f"Delegated reply in {elapsed:.2f}s", "engine")
                # Store in memory
                self.memory.add_message("user",      user_query)
                self.memory.add_message("assistant", delegated)
                return delegated

        # ── 2. Local reply with tools ─────────────────────────────────────────
        return self._local_reply(user_query, t_start)

    def _try_delegate(self, query: str) -> str | None:
        """
        Try to delegate query to a sub-agent via the agent bus.
        Returns response string or None if handled locally.
        Runs the async bus in a new event loop to keep the engine synchronous.
        """
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(self._bus.dispatch(query))
            finally:
                loop.close()
                asyncio.set_event_loop(None)

            # Explicitly return None if bus said "handle locally"
            if result is None:
                return None
            if isinstance(result, str) and result.strip():
                return result
            return None
        except Exception as e:
            debug_log(f"Agent bus dispatch failed: {e}", "engine")
            return None

    def _local_reply(self, user_query: str, t_start: float) -> str:
        """Local LLM + tool loop. Same as v2 engine."""
        # Build context
        memory_context = ""
        if hasattr(self.memory, "recall"):
            memory_context = self.memory.recall(user_query)

        system   = build_system_prompt(
            user_name     = self.cfg.user_name,
            extra_context = memory_context,
        )
        history  = self.memory.get_recent_history(turns=8)
        messages: List[Dict[str, str]] = list(history)
        messages.append({"role": "user", "content": user_query})

        final_text   = ""
        tool_results: List[str] = []
        response     = ""

        for loop in range(MAX_TOOL_LOOPS):
            debug_log(f"LLM call #{loop + 1}", "engine")

            if tool_results:
                tool_context = "\n\n".join(tool_results)
                augmented    = list(messages) + [{
                    "role":    "user",
                    "content": f"Tool results:\n{tool_context}\n\nNow respond.",
                }]
            else:
                augmented = messages

            response = call_groq_with_history(
                system_prompt=system,
                messages=augmented,
                temperature=0.7,
                max_tokens=512,
            )

            if not response:
                debug_log("Empty LLM response", "engine")
                return self._fallback()

            tool_call = extract_tool_call(response)
            if tool_call:
                tool_name, tool_args = tool_call
                debug_log(f"Tool: {tool_name}({tool_args})", "engine")
                self.on_status(f"Running {tool_name}…")
                result = self.dispatcher.dispatch(tool_name, tool_args)
                tool_results.append(f"[{tool_name}]: {result}")
                messages.append({
                    "role":    "assistant",
                    "content": strip_tool_calls(response),
                })
                continue

            final_text = strip_tool_calls(response)
            break
        else:
            final_text = strip_tool_calls(response) if response else self._fallback()

        # Store in memory
        if final_text:
            self.memory.add_message("user",      user_query)
            self.memory.add_message("assistant", final_text)

        elapsed = time.monotonic() - t_start
        debug_log(f"Local reply in {elapsed:.2f}s", "engine")
        return final_text

    def _fallback(self) -> str:
        return (
            "I'm having difficulty connecting to my reasoning systems, "
            f"{self.cfg.user_name}. "
            "Please verify that GROQ_API_KEY is set correctly in .env."
        )

    def classify_intent(self, text: str) -> str:
        """Quick intent classifier using fast model."""
        result = call_groq_fast(
            "Classify into exactly one word: "
            "command | question | conversation | system",
            f"Utterance: {text}\nCategory:",
            max_tokens=5,
        )
        if result:
            for cat in ("command", "question", "conversation", "system"):
                if cat in result.lower():
                    return cat
        return "question"

    def start_network(self) -> dict[str, bool]:
        """Start all sub-agent MCP servers via the agent bus."""
        if not self._bus:
            return {}
        info_log("Starting Stark agent network…")
        return self._bus.start_all()

    def stop_network(self):
        """Stop all sub-agent MCP servers."""
        if self._bus:
            self._bus.stop_all()

    def network_status(self) -> dict[str, str]:
        """Return status of all sub-agents."""
        if not self._bus:
            return {}
        return self._bus.get_status()
