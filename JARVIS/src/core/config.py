"""
J.A.R.V.I.S. Configuration Manager
Loads and validates all settings from .env file.
"""

from __future__ import annotations
import os
import sys
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
from dotenv import load_dotenv

# Load .env from project root
_ROOT = Path(__file__).parent.parent.parent
load_dotenv(_ROOT / ".env")


@dataclass
class JarvisConfig:
    # ── Groq AI ──────────────────────────────────────────────────
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_fast_model: str = "llama-3.1-8b-instant"

    # ── Wake / Sleep ─────────────────────────────────────────────
    wake_word: str = "jarvis"
    wake_aliases: list = field(default_factory=lambda: ["jarvis", "j.a.r.v.i.s", "j a r v i s"])
    daddy_home_phrase: str = "wake up daddy's home"
    idle_timeout_sec: int = 300          # 5 min idle → sleep
    wake_fuzzy_ratio: float = 0.78

    # ── TTS / Voice Output ───────────────────────────────────────
    tts_voice: str = "en-GB"
    tts_rate: int = 175
    tts_volume: float = 0.9

    # ── Speech Recognition ───────────────────────────────────────
    whisper_model: str = "base"
    whisper_device: str = "auto"
    voice_language: str = "auto"

    # ── Identity ─────────────────────────────────────────────────
    user_name: str = "Sir"
    jarvis_name: str = "J.A.R.V.I.S."

    # ── Optional APIs ────────────────────────────────────────────
    brave_search_api_key: str = ""

    # ── Debug ────────────────────────────────────────────────────
    debug_mode: bool = False

    # ── Storage ──────────────────────────────────────────────────
    data_dir: str = str(Path.home() / ".jarvis" / "data")
    memory_db: str = str(Path.home() / ".jarvis" / "memory.db")

    def __post_init__(self):
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        Path(self.memory_db).parent.mkdir(parents=True, exist_ok=True)


def load_config() -> JarvisConfig:
    """Load configuration from environment variables."""
    cfg = JarvisConfig(
        groq_api_key=os.getenv("GROQ_API_KEY", ""),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        groq_fast_model=os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant"),
        wake_word=os.getenv("WAKE_WORD", "jarvis").lower().strip(),
        daddy_home_phrase=os.getenv("DADDY_HOME_PHRASE", "wake up daddy's home").lower().strip(),
        idle_timeout_sec=int(os.getenv("IDLE_TIMEOUT", "300")),
        tts_voice=os.getenv("TTS_VOICE", "en-GB"),
        tts_rate=int(os.getenv("TTS_RATE", "175")),
        tts_volume=float(os.getenv("TTS_VOLUME", "0.9")),
        whisper_model=os.getenv("WHISPER_MODEL", "base"),
        whisper_device=os.getenv("WHISPER_DEVICE", "auto"),
        voice_language=os.getenv("VOICE_LANGUAGE", "auto"),
        user_name=os.getenv("USER_NAME", "Sir"),
        jarvis_name=os.getenv("JARVIS_NAME", "J.A.R.V.I.S."),
        brave_search_api_key=os.getenv("BRAVE_SEARCH_API_KEY", ""),
        debug_mode=os.getenv("DEBUG_MODE", "false").lower() == "true",
    )
    # Build wake aliases from the word + variants
    ww = cfg.wake_word
    cfg.wake_aliases = list({ww, ww.replace(".", ""), ww.replace(".", " ").strip(),
                              "j.a.r.v.i.s", "jarvis", "j a r v i s", "davis",
                              "travis"})  # common mis-hearings
    return cfg


# Singleton
_config: Optional[JarvisConfig] = None


def get_config() -> JarvisConfig:
    global _config
    if _config is None:
        _config = load_config()
    return _config
