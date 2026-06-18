"""
J.A.R.V.I.S. Tool Dispatcher
Parses TOOL_CALL JSON from LLM output and routes to implementations.
"""

from __future__ import annotations
import json
import re
from typing import Optional, Tuple, Callable, Any, Dict
from ..core.debug import debug_log

# Tool call pattern the LLM outputs
_TOOL_PATTERN = re.compile(
    r'TOOL_CALL:\s*(\{.*?\})',
    re.DOTALL | re.IGNORECASE
)


def extract_tool_call(text: str) -> Optional[Tuple[str, Dict]]:
    """
    Extract tool call from LLM response text.
    Returns (tool_name, args_dict) or None.
    """
    m = _TOOL_PATTERN.search(text)
    if not m:
        return None
    try:
        payload = json.loads(m.group(1))
        tool = payload.get("tool", "")
        args = payload.get("args", {})
        if tool:
            return (tool, args)
    except json.JSONDecodeError as e:
        debug_log(f"Tool call JSON parse error: {e} — raw: {m.group(1)[:100]}", "tools")
    return None


def strip_tool_calls(text: str) -> str:
    """Remove TOOL_CALL lines from text before displaying to user."""
    return _TOOL_PATTERN.sub("", text).strip()


class ToolDispatcher:
    """
    Dispatches parsed tool calls to their implementations.
    All tools return a string result that gets injected back into context.
    """

    def __init__(self, memory=None, status_callback: Optional[Callable[[str], None]] = None):
        self.memory = memory
        self.status = status_callback or (lambda msg: None)

        # Import tools lazily to avoid heavy imports at startup
        self._web_search_fn = None
        self._system_fn = None

    def _get_web_search(self):
        if self._web_search_fn is None:
            from ..tools.web_search import web_search
            self._web_search_fn = web_search
        return self._web_search_fn

    def _get_system(self):
        if self._system_fn is None:
            import src.tools.system_control as sc
            self._system_fn = sc
        return self._system_fn

    def dispatch(self, tool_name: str, args: Dict) -> str:
        """
        Route tool_name to its implementation.
        Returns result string to inject into conversation.
        """
        debug_log(f"Dispatching: {tool_name}({args})", "tools")
        self.status(f"⚙️  Running: {tool_name}...")

        try:
            return self._route(tool_name, args)
        except Exception as e:
            debug_log(f"Tool dispatch error: {e}", "tools")
            return f"Tool '{tool_name}' encountered an error: {e}"

    def _route(self, tool: str, args: Dict) -> str:
        sc = self._get_system()

        # ── Web & Info ───────────────────────────────────────────────
        if tool == "web_search":
            query = args.get("query", args.get("search_query", ""))
            return self._get_web_search()(query, status_callback=self.status)

        if tool == "open_url":
            return sc.open_url(args.get("url", ""))

        if tool == "get_weather":
            return sc.get_weather(args.get("location", "auto"))

        # ── App Control ──────────────────────────────────────────────
        if tool == "open_app":
            return sc.open_app(args.get("name", args.get("app", "")))

        if tool == "close_app":
            return sc.close_app(args.get("name", args.get("app", "")))

        if tool == "list_apps":
            return sc.list_running_apps()

        # ── System ───────────────────────────────────────────────────
        if tool == "get_system_info":
            return sc.get_system_info()

        if tool == "get_battery":
            return sc.get_battery_status()

        if tool == "take_screenshot":
            return sc.take_screenshot(args.get("path"))

        if tool == "get_screen_text":
            return sc.get_screen_text()

        if tool == "run_command":
            return sc.run_command(args.get("command", args.get("cmd", "")))

        # ── Input ────────────────────────────────────────────────────
        if tool == "type_text":
            return sc.type_text(args.get("text", ""))

        if tool == "press_key":
            return sc.press_key(args.get("key", ""))

        # ── Files ────────────────────────────────────────────────────
        if tool == "read_file":
            return sc.read_file(args.get("path", ""))

        if tool == "write_file":
            return sc.write_file(args.get("path", ""), args.get("content", ""))

        if tool == "list_directory":
            return sc.list_directory(args.get("path", "~"))

        # ── Memory ───────────────────────────────────────────────────
        if tool == "remember":
            if self.memory:
                key = args.get("key", args.get("fact", ""))
                value = args.get("value", "")
                if not value:
                    # Treat the whole thing as key=fact
                    key, value = "note", args.get("key", str(args))
                self.memory.remember(key, value)
                return f"Remembered: {key}."
            return "Memory not available."

        if tool == "recall":
            if self.memory:
                topic = args.get("topic", args.get("query", ""))
                facts = self.memory.recall(topic)
                if facts:
                    lines = [f"{f['key']}: {f['value']}" for f in facts]
                    return "From memory:\n" + "\n".join(lines)
                return f"Nothing stored about '{topic}'."
            return "Memory not available."

        return f"Unknown tool: '{tool}'. No action taken."
