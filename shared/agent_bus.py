"""
Stark Network — Agent Bus
JARVIS's brain for routing queries to sub-agents.
"""
from __future__ import annotations
import os
import sys
import json
import asyncio
import subprocess
import threading
import time
import httpx
from pathlib import Path
from typing import Optional

# Robust shared import — works whether called from network root or JARVIS/
_NET_ROOT = Path(__file__).parent.parent
if str(_NET_ROOT) not in sys.path:
    sys.path.insert(0, str(_NET_ROOT))

from shared.config import get_config
from shared import llm as LLM

class AgentProcess:
    """Manages a single sub-agent MCP server subprocess."""

    def __init__(self, name: str, server_script: Path, port: int):
        self.name    = name
        self.script  = server_script
        self.port    = port
        self.url     = f"http://127.0.0.1:{port}"
        self.process: subprocess.Popen | None = None
        self.healthy = False

    def start(self) -> bool:
        if not self.script.exists():
            return False
        env = os.environ.copy()
        env["MCP_PORT"] = str(self.port)
        try:
            self.process = subprocess.Popen(
                [sys.executable, str(self.script)],
                cwd=str(self.script.parent),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            # Give it 3 seconds to start
            for _ in range(15):
                time.sleep(0.2)
                if self._ping_sync():
                    self.healthy = True
                    return True
            return False
        except Exception:
            return False

    def stop(self):
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None
            self.healthy = False

    def _ping_sync(self) -> bool:
        """Ping the FastMCP SSE endpoint to check if server is alive."""
        try:
            import urllib.request
            # FastMCP exposes /sse as its primary endpoint
            urllib.request.urlopen(f"{self.url}/sse", timeout=0.8)
            return True
        except Exception:
            try:
                urllib.request.urlopen(f"{self.url}/", timeout=0.8)
                return True
            except Exception:
                return False

    async def ping(self) -> bool:
        """Async ping — tries /sse then / (FastMCP primary endpoint is /sse)."""
        for endpoint in ["/sse", "/"]:
            try:
                async with httpx.AsyncClient(timeout=1.5) as client:
                    await client.get(f"{self.url}{endpoint}")
                    self.healthy = True
                    return True
            except Exception:
                pass
        self.healthy = False
        return False

    async def call_tool(self, tool: str, args: dict) -> str:
        """
        Call a tool on this agent's FastMCP server.
        FastMCP HTTP API: POST /call_tool  body: {"name": tool_name, "arguments": {...}}
        """
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{self.url}/call_tool",
                    json={"name": tool, "arguments": args},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list):
                        # FastMCP returns list of content blocks
                        texts = [
                            block.get("text", "")
                            for block in data
                            if isinstance(block, dict) and block.get("type") == "text"
                        ]
                        return "\n".join(texts) if texts else str(data)
                    if isinstance(data, dict):
                        return (data.get("result") or
                                data.get("content") or
                                str(data))
                    return str(data)
                return f"{self.name} returned HTTP {resp.status_code}"
        except httpx.TimeoutException:
            return f"{self.name} timed out."
        except Exception as e:
            return f"{self.name} unreachable: {e}"


# ── Agent bus ─────────────────────────────────────────────────────────────────

class AgentBus:
    """
    Routes JARVIS queries to sub-agents using LLM-based intent classification.
    Manages all sub-agent MCP server processes.
    """

    # Agent metadata — used for routing decisions
    AGENTS = {
        "friday": {
            "description": "Daily intel: news, weather, market data, web search, scheduled briefings.",
            "keywords": ["news", "weather", "market", "stock", "bitcoin", "brief", "headlines",
                         "what's happening", "temperature", "forecast", "search for",
                         "latest", "finance", "world", "schedule briefing"],
        },
        "veronica": {
            "description": "Communications: Gmail, Outlook, Slack, Telegram, AI email drafting.",
            "keywords": ["email", "inbox", "slack", "telegram", "send", "reply", "draft",
                         "message", "unread", "mail", "dm", "direct message", "triage"],
        },
        "edith": {
            "description": "Research and OSINT: deep research, fact-checking, WHOIS, IP lookup, DNS, Shodan, vector memory.",
            "keywords": ["research", "investigate", "who owns", "whois", "ip address", "dns",
                         "fact check", "verify", "summarise this", "read this", "remember",
                         "recall", "what do you know about", "shodan", "osint"],
        },
        "ultron": {
            "description": "Security and automation: run scripts, browser automation, process management, log monitoring, port scanning.",
            "keywords": ["run", "execute", "script", "terminal", "process", "kill", "browser",
                         "open url", "screenshot", "logs", "scan ports", "permissions",
                         "schedule task", "automate"],
        },
    }

    def __init__(self, status_callback=None):
        cfg = get_config()
        self._cfg = cfg
        self._status = status_callback or (lambda msg: None)

        # Sub-agent processes
        self._agents = {
            "friday":   AgentProcess("F.R.I.D.A.Y.",   _NET_ROOT / "FRIDAY"   / "server.py", cfg.friday_port),
            "veronica": AgentProcess("V.E.R.O.N.I.C.A.", _NET_ROOT / "VERONICA" / "server.py", cfg.veronica_port),
            "edith":    AgentProcess("E.D.I.T.H.",      _NET_ROOT / "EDITH"    / "server.py", cfg.edith_port),
            "ultron":   AgentProcess("U.L.T.R.O.N.",    _NET_ROOT / "ULTRON"   / "server.py", cfg.ultron_port),
        }

        self._start_lock = threading.Lock()

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start_all(self) -> dict[str, bool]:
        """Start all sub-agent MCP servers. Returns {name: success}."""
        results = {}
        threads = []

        def _start_one(name: str, proc: AgentProcess):
            self._status(f"Starting {proc.name}…")
            ok = proc.start()
            results[name] = ok
            status_str = "online" if ok else "failed to start"
            self._status(f"{proc.name} {status_str}")

        for name, proc in self._agents.items():
            t = threading.Thread(target=_start_one, args=(name, proc), daemon=True)
            t.start()
            threads.append(t)

        for t in threads:
            t.join(timeout=10)

        return results

    def stop_all(self):
        """Gracefully stop all sub-agent processes."""
        for proc in self._agents.values():
            proc.stop()

    async def health_check(self) -> dict[str, bool]:
        """Ping all agents. Returns {name: is_healthy}."""
        tasks = {name: proc.ping() for name, proc in self._agents.items()}
        results = {}
        for name, coro in tasks.items():
            try:
                results[name] = await coro
            except Exception:
                results[name] = False
        return results

    def get_status(self) -> dict[str, str]:
        """Return human-readable status for each agent."""
        return {
            name: "online" if proc.healthy else "offline"
            for name, proc in self._agents.items()
        }

    # ── Routing ───────────────────────────────────────────────────────────────

    def classify_intent(self, query: str) -> list[str]:
        """
        Use Groq fast model to decide which agent(s) should handle this query.
        Returns list of agent names in priority order.
        Falls back to keyword matching if LLM call fails.
        """
        agents_desc = "\n".join(
            f"- {name}: {data['description']}"
            for name, data in self.AGENTS.items()
        )

        # Only route to agents that are actually online
        online = [name for name, proc in self._agents.items() if proc.healthy]
        if not online:
            return []  # No sub-agents online — handle locally

        online_desc = "\n".join(
            f"- {name}: {self.AGENTS[name]['description']}"
            for name in online
        )

        system = (
            "You route user queries to the correct AI sub-agent. "
            "Output ONLY a JSON array of agent names in priority order. "
            "Output 'jarvis' if the query is best handled locally (system control, chat, general knowledge). "
            f"Available agents:\n{online_desc}\n- jarvis: system control, open apps, take screenshots, general questions\n\n"
            "Examples:\n"
            '{"query":"latest news","agents":["friday"]}\n'
            '{"query":"check my email and research the sender","agents":["veronica","edith"]}\n'
            '{"query":"open chrome","agents":["jarvis"]}\n'
            '{"query":"who owns tesla.com and send me a briefing","agents":["edith","friday"]}'
        )

        result = LLM.call_fast(system, f"Query: {query}\nAgents (JSON array only):", max_tokens=40)

        if result:
            try:
                cleaned = result.strip().strip("```json").strip("```").strip()
                # Handle both {"agents":[...]} and [...] formats
                if cleaned.startswith("{"):
                    parsed = json.loads(cleaned)
                    agents = parsed.get("agents", parsed.get("agent", []))
                else:
                    agents = json.loads(cleaned)
                if isinstance(agents, list):
                    # Filter to valid agent names
                    valid = [a for a in agents if a in list(self.AGENTS.keys()) + ["jarvis"]]
                    if valid:
                        return valid
            except (json.JSONDecodeError, KeyError):
                pass

        # Keyword fallback
        query_lower = query.lower()
        scores = {}
        for name, data in self.AGENTS.items():
            if name not in online:
                continue
            score = sum(1 for kw in data["keywords"] if kw in query_lower)
            if score > 0:
                scores[name] = score

        if scores:
            return sorted(scores, key=scores.get, reverse=True)[:2]

        return ["jarvis"]  # Default: handle locally

    async def dispatch(self, query: str) -> str | None:
        """
        Route query to the right sub-agent and return the result.
        Returns None if handled locally (JARVIS handles it directly).
        """
        agents = self.classify_intent(query)

        if not agents or agents == ["jarvis"]:
            return None  # JARVIS handles locally

        # Single agent
        if len(agents) == 1:
            name = agents[0]
            if name == "jarvis":
                return None
            return await self._dispatch_to(name, query)

        # Multi-agent: run primary, use secondary if needed
        primary = agents[0]
        result  = await self._dispatch_to(primary, query)

        # If multiple agents flagged, also run secondary and combine
        if len(agents) > 1 and agents[1] != "jarvis":
            secondary = await self._dispatch_to(agents[1], query)
            if secondary and result:
                # Let LLM synthesise both results
                combined = LLM.call_fast(
                    "You combine two AI agent responses into one coherent answer. "
                    "Keep it concise. No duplication.",
                    f"Query: {query}\n\nResult 1:\n{result}\n\nResult 2:\n{secondary}",
                    max_tokens=300,
                )
                return combined or result
            return result or secondary

        return result

    async def _dispatch_to(self, agent_name: str, query: str) -> str | None:
        """
        Dispatch a natural-language query to a sub-agent.
        First asks the sub-agent's LLM (via tool routing) what tool to call,
        then calls that tool.
        """
        proc = self._agents.get(agent_name)
        if not proc or not proc.healthy:
            return f"{agent_name.upper()} is offline."

        # Use Groq to decide which specific tool to call on this agent
        agent_tools = self._get_agent_tools(agent_name)
        if not agent_tools:
            return None

        tools_list = "\n".join(f"- {t}" for t in agent_tools)
        tool_selection = LLM.call_fast(
            f"You select the correct tool for a query directed at {agent_name}. "
            f"Output ONLY: tool_name|{{\"arg1\":\"val1\"}} — nothing else.\n\n"
            f"Available tools:\n{tools_list}",
            f"Query: {query}",
            max_tokens=60,
        )

        if not tool_selection or "|" not in tool_selection:
            # Can't determine tool — pass raw query as a generic search
            return await proc.call_tool(
                "search_and_summarise" if agent_name == "edith" else
                "get_world_news"       if agent_name == "friday" else
                "get_unread_count",
                {}
            )

        parts = tool_selection.strip().split("|", 1)
        tool  = parts[0].strip()
        try:
            args = json.loads(parts[1].strip()) if len(parts) > 1 else {}
        except json.JSONDecodeError:
            args = {}

        return await proc.call_tool(tool, args)

    def _get_agent_tools(self, agent: str) -> list[str]:
        """Return tool names for an agent from its descriptor."""
        desc_path = _NET_ROOT / agent.upper() / "agent_descriptor.json"
        if not desc_path.exists():
            return []
        try:
            data  = json.loads(desc_path.read_text())
            tools = data.get("tools", [])
            return [
                f"{t['name']}({t.get('description','')})"
                for t in tools
            ]
        except Exception:
            return []