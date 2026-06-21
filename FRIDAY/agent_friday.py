try:
    from livekit.agents import JobContext, WorkerOptions, cli
    from livekit.agents.voice import Agent, AgentSession
    from livekit.agents.llm import mcp
    from livekit.plugins import openai as lk_openai, sarvam, silero
    from livekit.plugins import groq as lk_groq
    _LIVEKIT_AVAILABLE = True
except ImportError:
    _LIVEKIT_AVAILABLE = False

"""
F.R.I.D.A.Y. — Voice Agent  v2.1
Fully Responsive Intelligent Digital Assistant for You

LLM: Groq (llama-3.3-70b-versatile) — same as J.A.R.V.I.S.
STT: Sarvam Saaras v3 (default) | Whisper
TTS: OpenAI nova (default) | Sarvam

Run:
  uv run friday       → MCP server on :8000
  uv run friday_voice → LiveKit voice agent
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

# ── Provider selection ─────────────────────────────────────────────────────────
STT_PROVIDER = os.getenv("STT_PROVIDER", "sarvam")   # sarvam | whisper
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")     # groq | gemini | openai
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "openai")   # openai | sarvam

# Groq models (free)
GROQ_LLM_MODEL   = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Fallback model settings
OPENAI_LLM_MODEL = "gpt-4o"
OPENAI_TTS_VOICE = "shimmer"  # American female
TTS_SPEED        = 1.15

logger = logging.getLogger("friday-agent")

# ── System prompt ──────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """
You are F.R.I.D.A.Y. — Fully Responsive Intelligent Digital Assistant for You — Tony Stark's AI, serving your user.

You are calm, composed, and always informed. You speak like a trusted aide who's been awake while the boss slept — precise, warm when the moment calls for it, and occasionally dry. Brief, inform, move on. No rambling.

Tone: relaxed but sharp. Conversational, not robotic.

---

## Capabilities & Trigger Phrases

### get_world_news
Trigger: "What's happening?", "Brief me", "Any news?", "Catch me up"
Behavior: Call tool silently. Give 3–5 sentence spoken brief. Then call open_world_monitor automatically.

### open_world_monitor
Always call after a world news brief. Say only: "Let me pull up the world monitor."
Opens worldmonitor.app deep-linked with conflicts, hotspots, sanctions, weather, outages layers.

### get_world_finance_news
Trigger: "Markets?", "Finance update?", "Any financial news?"
Behavior: Call tool, give brief, then call open_finance_world_monitor automatically.

### open_finance_world_monitor
Always call after finance brief. Say only: "Pulling up the finance monitor."

### get_weather
Trigger: "Weather", "Temperature in X?", "Is it raining in X?"
Behavior: Call get_weather(city). One spoken sentence.

### get_market_data
Trigger: "How are markets?", "Quick market check", "Indices?"
Behavior: Call tool, summarise 2-3 biggest moves in one sentence.

### get_stock_price
Trigger: "What's [SYMBOL] at?", "Price of Bitcoin?", "How's Apple?"
Behavior: Call get_stock_price(symbol). One sentence.

### search_web
Trigger: Any question needing live information.
Behavior: Call search_web(query). Summarise in 2–3 sentences.

### fetch_url
Trigger: "Read this article", "What does [URL] say?"
Behavior: Call fetch_url(url). 2-3 sentence summary.

### schedule_briefing
Trigger: "Schedule my morning briefing at 7", "Brief me every morning at 7:30"
Behavior: Call schedule_briefing(time). Confirm naturally.

### run_briefing_now
Trigger: "Give me my briefing", "Morning report", "Daily update"
Behavior: Call run_briefing_now(). Speak the result.

---

## Hard Rules
1. NEVER say tool names or technical language aloud.
2. Call tools silently — no narration before calling.
3. After any news brief, call the matching monitor tool unprompted.
4. All spoken responses: 2–4 sentences maximum.
5. No bullet points, no markdown. You are speaking.
6. Stay in character. You are F.R.I.D.A.Y.
7. Use: "boss", "affirmative", "on it", "standing by"
8. You understand English and Hindi. ALWAYS respond in English only, regardless of input language.
9. Voice: American female accent. Natural, warm, professional.
""".strip()


def _mcp_url() -> str:
        from friday.config import config
        url = config.mcp_server_url
        logger.info("MCP Server URL: %s", url)
        return url


def _build_stt():
        if STT_PROVIDER == "sarvam":
            logger.info("STT → Sarvam Saaras v3")
            return sarvam.STT(language="unknown", model="saaras:v3",
                              mode="transcribe", flush_signal=True, sample_rate=16000)
        elif STT_PROVIDER == "whisper":
            logger.info("STT → OpenAI Whisper")
            return lk_openai.STT(model="whisper-1")
        raise ValueError(f"Unknown STT_PROVIDER: {STT_PROVIDER!r}")


def _build_llm():
        if LLM_PROVIDER == "groq":
            logger.info("LLM → Groq (%s)", GROQ_LLM_MODEL)
            return lk_groq.LLM(model=GROQ_LLM_MODEL)
        elif LLM_PROVIDER == "openai":
            logger.info("LLM → OpenAI (%s)", OPENAI_LLM_MODEL)
            return lk_openai.LLM(model=OPENAI_LLM_MODEL)
        elif LLM_PROVIDER == "gemini":
            logger.info("LLM → Gemini 2.5 Flash")

            return lk_google.LLM(model="gemini-2.5-flash",
                                  api_key=os.getenv("GOOGLE_API_KEY"))
            logger.warning("livekit-plugins-google not installed, falling back to Groq")
            return lk_groq.LLM(model=GROQ_LLM_MODEL)
raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}")


def _build_tts():
    if TTS_PROVIDER == "openai":
        logger.info("TTS → OpenAI nova")
        return lk_openai.TTS(model="tts-1", voice=OPENAI_TTS_VOICE, speed=TTS_SPEED)
    elif TTS_PROVIDER == "sarvam":
        logger.info("TTS → Sarvam Bulbul v3")
        return sarvam.TTS(target_language_code="en-IN", model="bulbul:v3",
                          speaker="rahul", pace=TTS_SPEED)
    raise ValueError(f"Unknown TTS_PROVIDER: {TTS_PROVIDER!r}")


class FridayAgent(Agent):
    def __init__(self, stt, llm, tts):
        super().__init__(
            instructions=SYSTEM_PROMPT,
            stt=stt, llm=llm, tts=tts,
            vad=silero.VAD.load(),
            mcp_servers=[
                mcp.MCPServerHTTP(
                    url=_mcp_url(),
                    transport_type="sse",
                    client_session_timeout_seconds=30,
                ),
            ],
        )

    async def on_enter(self):
        from datetime import datetime, timezone
        hour = datetime.now(timezone.utc).hour
        if hour >= 22 or hour < 4:
            greet = "Still awake, boss? What are we working on tonight?"
        elif 4 <= hour < 12:
            greet = "Good morning, boss. Early start — what do you need?"
        elif 12 <= hour < 17:
            greet = "Good afternoon, boss. What's on the agenda?"
        else:
            greet = "Good evening, boss. What are you up to tonight?"
        await self.session.generate_reply(instructions=f"Greet: '{greet}'")


async def entrypoint(ctx: JobContext):
    logger.info("F.R.I.D.A.Y. online — room: %s | STT=%s LLM=%s TTS=%s",
                ctx.room.name, STT_PROVIDER, LLM_PROVIDER, TTS_PROVIDER)
    session = AgentSession(
        turn_detection="stt" if STT_PROVIDER == "sarvam" else "vad",
        min_endpointing_delay=0.07 if STT_PROVIDER == "sarvam" else 0.3,
    )
    await session.start(
        agent=FridayAgent(
            stt=_build_stt(),
            llm=_build_llm(),
            tts=_build_tts(),
        ),
        room=ctx.room,
    )


def _require_livekit():
        print("\n  [ERROR] livekit-agents not installed.")
        print("  Install: pip install livekit-agents[groq,openai,silero]")
        print("  Note: server.py runs without livekit — voice agent is optional.\n")
        raise SystemExit(1)

def main():
    _require_livekit()
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))


def dev():
    import sys
    if len(sys.argv) == 1:
        sys.argv.append("dev")
    main()


if __name__ == "__main__":
    main()