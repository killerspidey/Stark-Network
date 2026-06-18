"""E.D.I.T.H. Configuration"""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

_ROOT = Path(__file__).parent.parent
load_dotenv(_ROOT / ".env")


class Config:
    groq_api_key:      str  = os.getenv("GROQ_API_KEY",      "")
    groq_model:        str  = os.getenv("GROQ_MODEL",        "llama-3.3-70b-versatile")
    groq_fast_model:   str  = os.getenv("GROQ_FAST_MODEL",   "llama-3.1-8b-instant")
    serper_api_key:    str  = os.getenv("SERPER_API_KEY",    "")
    shodan_api_key:    str  = os.getenv("SHODAN_API_KEY",    "")
    firecrawl_api_key: str  = os.getenv("FIRECRAWL_API_KEY", "")
    vector_db_path:    str  = os.getenv("VECTOR_DB_PATH",    str(Path.home() / ".edith" / "vectordb"))
    mcp_host:          str  = os.getenv("MCP_HOST",          "127.0.0.1")
    mcp_port:          int  = int(os.getenv("MCP_PORT",      "8002"))
    user_name:         str  = os.getenv("USER_NAME",         "Sir")
    debug:             bool = os.getenv("DEBUG", "false").lower() == "true"

    @property
    def mcp_url(self) -> str:
        return f"http://{self.mcp_host}:{self.mcp_port}/sse"


config = Config()
