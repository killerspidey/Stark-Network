"""
Stark Network — Shared Configuration
One .env file at the network root. All five agents import from here.
Sub-agents receive their config via environment variables set by JARVIS
when it spawns them as subprocesses.
"""
from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

# Network root is two levels up from shared/
_NETWORK_ROOT = Path(__file__).parent.parent
_ENV_FILE = _NETWORK_ROOT / ".env"
load_dotenv(_ENV_FILE)


@dataclass
class NetworkConfig:
    # ── LLM (shared by all agents) ────────────────────────────────────────────
    groq_api_key:      str = ""
    groq_model:        str = "llama-3.3-70b-versatile"
    groq_fast_model:   str = "llama-3.1-8b-instant"

    # ── JARVIS identity ───────────────────────────────────────────────────────
    user_name:         str = "Sir"
    wake_word:         str = "jarvis"
    daddy_home_phrase: str = "wake up daddy's home"
    idle_timeout_sec:  int = 300
    whisper_model:     str = "base"
    whisper_device:    str = "auto"
    voice_language:    str = "auto"

    # ── TTS ───────────────────────────────────────────────────────────────────
    tts_backend:       str = "auto"      # auto | edge | pyttsx3
    tts_edge_voice:    str = "en-GB-RyanNeural"
    tts_rate:          int = 175
    tts_volume:        float = 0.9

    # ── Sub-agent MCP ports ───────────────────────────────────────────────────
    friday_port:       int = 8000
    veronica_port:     int = 8001
    edith_port:        int = 8002
    ultron_port:       int = 8003
    mcp_host:          str = "127.0.0.1"

    # ── LiveKit (sub-agent voice pipelines — optional) ────────────────────────
    livekit_url:       str = ""
    livekit_api_key:   str = ""
    livekit_api_secret: str = ""

    # ── OpenAI (sub-agent TTS) ────────────────────────────────────────────────
    openai_api_key:    str = ""

    # ── Search ────────────────────────────────────────────────────────────────
    serper_api_key:    str = ""
    brave_api_key:     str = ""

    # ── Weather ───────────────────────────────────────────────────────────────
    openweather_api_key: str = ""

    # ── Comms (VERONICA) ─────────────────────────────────────────────────────
    slack_bot_token:   str = ""
    telegram_bot_token: str = ""
    telegram_chat_id:  str = ""

    # ── OSINT (EDITH) ────────────────────────────────────────────────────────
    shodan_api_key:    str = ""
    firecrawl_api_key: str = ""

    # ── Storage ───────────────────────────────────────────────────────────────
    data_dir:          str = str(Path.home() / ".jarvis_network")
    vector_db_path:    str = str(Path.home() / ".jarvis_network" / "vectordb")

    # ── Debug ─────────────────────────────────────────────────────────────────
    debug:             bool = False

    def __post_init__(self):
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        Path(self.vector_db_path).mkdir(parents=True, exist_ok=True)

    @property
    def friday_url(self)   -> str: return f"http://{self.mcp_host}:{self.friday_port}"
    @property
    def veronica_url(self) -> str: return f"http://{self.mcp_host}:{self.veronica_port}"
    @property
    def edith_url(self)    -> str: return f"http://{self.mcp_host}:{self.edith_port}"
    @property
    def ultron_url(self)   -> str: return f"http://{self.mcp_host}:{self.ultron_port}"

    def agent_url(self, agent: str) -> str:
        return {
            "friday":   self.friday_url,
            "veronica": self.veronica_url,
            "edith":    self.edith_url,
            "ultron":   self.ultron_url,
        }.get(agent.lower(), "")


def load_config() -> NetworkConfig:
    return NetworkConfig(
        groq_api_key       = os.getenv("GROQ_API_KEY", ""),
        groq_model         = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        groq_fast_model    = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant"),
        user_name          = os.getenv("USER_NAME", "Sir"),
        wake_word          = os.getenv("WAKE_WORD", "jarvis").lower(),
        daddy_home_phrase  = os.getenv("DADDY_HOME_PHRASE", "wake up daddy's home").lower(),
        idle_timeout_sec   = int(os.getenv("IDLE_TIMEOUT", "300")),
        whisper_model      = os.getenv("WHISPER_MODEL", "base"),
        whisper_device     = os.getenv("WHISPER_DEVICE", "auto"),
        voice_language     = os.getenv("VOICE_LANGUAGE", "auto"),
        tts_backend        = os.getenv("TTS_BACKEND", "auto"),
        tts_edge_voice     = os.getenv("TTS_EDGE_VOICE", "en-GB-RyanNeural"),
        tts_rate           = int(os.getenv("TTS_RATE", "175")),
        tts_volume         = float(os.getenv("TTS_VOLUME", "0.9")),
        friday_port        = int(os.getenv("FRIDAY_PORT", "8000")),
        veronica_port      = int(os.getenv("VERONICA_PORT", "8001")),
        edith_port         = int(os.getenv("EDITH_PORT", "8002")),
        ultron_port        = int(os.getenv("ULTRON_PORT", "8003")),
        mcp_host           = os.getenv("MCP_HOST", "127.0.0.1"),
        livekit_url        = os.getenv("LIVEKIT_URL", ""),
        livekit_api_key    = os.getenv("LIVEKIT_API_KEY", ""),
        livekit_api_secret = os.getenv("LIVEKIT_API_SECRET", ""),
        openai_api_key     = os.getenv("OPENAI_API_KEY", ""),
        serper_api_key     = os.getenv("SERPER_API_KEY", ""),
        brave_api_key      = os.getenv("BRAVE_SEARCH_API_KEY", ""),
        openweather_api_key= os.getenv("OPENWEATHER_API_KEY", ""),
        slack_bot_token    = os.getenv("SLACK_BOT_TOKEN", ""),
        telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id   = os.getenv("TELEGRAM_CHAT_ID", ""),
        shodan_api_key     = os.getenv("SHODAN_API_KEY", ""),
        firecrawl_api_key  = os.getenv("FIRECRAWL_API_KEY", ""),
        data_dir           = os.getenv("DATA_DIR", str(Path.home() / ".jarvis_network")),
        vector_db_path     = os.getenv("VECTOR_DB_PATH",
                                        str(Path.home() / ".jarvis_network" / "vectordb")),
        debug              = os.getenv("DEBUG", "false").lower() == "true",
    )


_cfg: NetworkConfig | None = None

def get_config() -> NetworkConfig:
    global _cfg
    if _cfg is None:
        _cfg = load_config()
    return _cfg
