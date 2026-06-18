"""
J.A.R.V.I.S. Agent Base Class
All sub-agents inherit from this. Enforces the run() -> str contract
that the orchestrator (JARVIS engine) depends on.
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Optional
from ..core.debug import debug_log


class BaseAgent(ABC):
    """
    Contract every sub-agent must satisfy:
        agent.run(query: str) -> str
        agent.name            -> str  (e.g. "F.R.I.D.A.Y.")
        agent.description     -> str  (one-line capability summary)
        agent.triggers        -> list[str]  (keywords that route to this agent)
    """

    name:        str = "BaseAgent"
    description: str = "A JARVIS sub-agent."
    triggers:    list = []

    @abstractmethod
    def run(self, query: str) -> str:
        """
        Process a query and return a natural-language response string.
        Must never raise — catch internally and return an error string.
        """
        ...

    def is_triggered_by(self, query: str) -> bool:
        """Keyword-based trigger check. Engine uses this for routing."""
        q = query.lower()
        return any(t in q for t in self.triggers)

    def _log(self, msg: str):
        debug_log(msg, self.name.lower().replace(".", ""))
