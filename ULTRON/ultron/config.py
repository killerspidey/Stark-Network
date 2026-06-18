"""U.L.T.R.O.N. Configuration — Unified Logistics & Tactical Response Operating Network"""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

_ROOT = Path(__file__).parent.parent
load_dotenv(_ROOT / ".env")


class Config:
    groq_api_key:    str  = os.getenv("GROQ_API_KEY",    "")
    groq_model:      str  = os.getenv("GROQ_MODEL",      "llama-3.3-70b-versatile")
    groq_fast_model: str  = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
    mcp_host:        str  = os.getenv("MCP_HOST",        "127.0.0.1")
    mcp_port:        int  = int(os.getenv("MCP_PORT",    "8003"))
    user_name:       str  = os.getenv("USER_NAME",       "Sir")
    debug:           bool = os.getenv("DEBUG", "false").lower() == "true"

    @property
    def mcp_url(self) -> str:
        return f"http://{self.mcp_host}:{self.mcp_port}/sse"


config = Config()
