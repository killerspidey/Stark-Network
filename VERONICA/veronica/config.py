"""
V.E.R.O.N.I.C.A. Configuration
"""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

_ROOT = Path(__file__).parent.parent
load_dotenv(_ROOT / ".env")


class Config:
    # LLM
    groq_api_key:        str = os.getenv("GROQ_API_KEY", "")
    groq_model:          str = os.getenv("GROQ_MODEL",   "llama-3.3-70b-versatile")
    groq_fast_model:     str = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")

    # Gmail
    gmail_credentials:   str = os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json")
    gmail_token:         str = os.getenv("GMAIL_TOKEN_FILE",        "token.json")
    gmail_user:          str = os.getenv("GMAIL_USER",              "me")

    # Outlook
    outlook_client_id:   str = os.getenv("OUTLOOK_CLIENT_ID",    "")
    outlook_secret:      str = os.getenv("OUTLOOK_CLIENT_SECRET", "")
    outlook_tenant:      str = os.getenv("OUTLOOK_TENANT_ID",     "common")
    outlook_token_file:  str = os.getenv("OUTLOOK_TOKEN_FILE",    "outlook_token.json")

    # Slack
    slack_token:         str = os.getenv("SLACK_BOT_TOKEN", "")

    # Telegram
    telegram_token:      str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id:    str = os.getenv("TELEGRAM_CHAT_ID",   "")

    # MCP
    mcp_host:            str = os.getenv("MCP_HOST", "127.0.0.1")
    mcp_port:            int = int(os.getenv("MCP_PORT", "8001"))

    # Identity
    user_name:           str = os.getenv("USER_NAME", "Sir")
    debug:               bool = os.getenv("DEBUG", "false").lower() == "true"

    @property
    def mcp_url(self) -> str:
        return f"http://{self.mcp_host}:{self.mcp_port}/sse"


config = Config()
