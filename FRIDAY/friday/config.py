"""
F.R.I.D.A.Y. Configuration
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SERVER_NAME: str = os.getenv("SERVER_NAME", "FRIDAY")
    DEBUG: bool      = os.getenv("DEBUG", "false").lower() == "true"

    # ── API Keys ──────────────────────────────────────────────────────────────
    OPENAI_API_KEY:      str = os.getenv("OPENAI_API_KEY",      "")
    GOOGLE_API_KEY:      str = os.getenv("GOOGLE_API_KEY",      "")
    SARVAM_API_KEY:      str = os.getenv("SARVAM_API_KEY",      "")
    GROQ_API_KEY:        str = os.getenv("GROQ_API_KEY",        "")

    # Search — Serper.dev free tier (2,500 searches/month free)
    # Get key at: https://serper.dev  (takes 30 seconds)
    SERPER_API_KEY:      str = os.getenv("SERPER_API_KEY",      "")

    # Weather — OpenWeatherMap free tier (60 calls/min, 1M calls/month)
    # Get key at: https://openweathermap.org/api  (free)
    OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "")

    # Push delivery — Telegram (optional)
    TELEGRAM_BOT_TOKEN:  str = os.getenv("TELEGRAM_BOT_TOKEN",  "")
    TELEGRAM_CHAT_ID:    str = os.getenv("TELEGRAM_CHAT_ID",    "")

    # ── MCP Server ────────────────────────────────────────────────────────────
    # MCP_HOST replaces the fragile WSL ip-route shell hack.
    # Set explicitly in .env for any non-localhost deployment.
    # Default: 127.0.0.1 (works for same-machine, Docker, WSL with port-forward)
    MCP_HOST: str = os.getenv("MCP_HOST", "127.0.0.1")
    MCP_PORT: int = int(os.getenv("MCP_PORT", "8000"))

    @property
    def mcp_server_url(self) -> str:
        return f"http://{self.MCP_HOST}:{self.MCP_PORT}/sse"


config = Config()
