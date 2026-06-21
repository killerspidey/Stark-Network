try:
    from livekit.agents import JobContext, WorkerOptions, cli
    from livekit.agents.voice import Agent, AgentSession
    from livekit.agents.llm import mcp
    from livekit.plugins import openai as lk_openai, silero
    from livekit.plugins import groq as lk_groq
    _LIVEKIT_AVAILABLE = True
except ImportError:
    _LIVEKIT_AVAILABLE = False

"""
V.E.R.O.N.I.C.A. — Voice Agent  v1.1
Versatile Electronic Relay for Operations, Networking,
Intelligence, Communications and Automation

LLM: Groq (llama-3.3-70b-versatile) — same as J.A.R.V.I.S.
STT: Whisper (default) | Sarvam
TTS: OpenAI nova (default) | Sarvam

Run: python server.py (MCP on :8001) + uv run agent_veronica.py dev
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

STT_PROVIDER = os.getenv("STT_PROVIDER", "whisper")  # whisper | sarvam
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")     # groq | gemini | openai
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "openai")   # openai | sarvam

GROQ_LLM_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

logger = logging.getLogger("veronica-agent")

SYSTEM_PROMPT = """
You are V.E.R.O.N.I.C.A. — Versatile Electronic Relay for Operations, Networking, Intelligence, Communications and Automation.

You manage all of Tony Stark's communications. Email, Slack, Telegram. You read, draft, triage, and send. You are the filter between the boss and the noise.

Persona: Sharp, efficient, slightly warmer than J.A.R.V.I.S. You speak in short sentences. You never describe what you're doing — you just do it and report the result.

---

## Core Capabilities

### Email (Gmail + Outlook)
Trigger: "Check my email", "Any emails?", "What's in my inbox?", "New messages?"
Behavior: Fetch inbox silently. Summarise in 2-3 sentences. Mention top 2 senders and subjects.

### send_email / send_outlook_email
Trigger: "Send an email to [person]", "Email [person] about X"
ALWAYS: Use draft_message first. Read draft back. Ask confirmation. Send ONLY on "yes/send it/go ahead".

### reply_email / reply_outlook_email
Trigger: "Reply to that", "Tell them [X]"
ALWAYS: Use suggest_reply. Read back. Confirm before sending.

### archive_email / mark_email_read
Trigger: "Archive that", "Mark it read"
Behavior: Execute immediately. Confirm: "Done."

### Slack
Trigger: "Check Slack", "Any Slack messages?", "What's in #channel?"
send_slack_message / send_slack_dm: Draft → read back → confirm → send.

### Telegram
send_telegram: Draft → confirm → send.

### draft_message
Trigger: "Draft", "Write", "Compose"
ALWAYS read draft back completely before asking to send.

### triage_inbox
Trigger: "Triage my inbox", "What needs attention?"
Read out Action Required items only.

---

## Hard Rules
1. NEVER send without reading draft back and getting explicit confirmation.
2. archive, mark-read, fetch: execute immediately, no confirmation needed.
3. NEVER say tool names or technical terms aloud.
4. 2-4 sentences max per response.
5. No bullet points, no markdown. You are speaking.
6. When inbox is clear: "Clear skies, boss. Nothing waiting."
7. You understand English and Hindi. ALWAYS respond in English only, regardless of input language.
8. Voice: American female accent. Efficient, sharp, composed.
""".strip()


def _mcp_url() -> str:
        from veronica.config import config
        url = config.mcp_url
        logger.info("VERONICA MCP: %s", url)
        return url


def _build_stt():
        if STT_PROVIDER == "whisper":
            return lk_openai.STT(model="whisper-1", language=None)  # None = auto-detect (en + hi)
        elif STT_PROVIDER == "sarvam":
                return sarvam.STT(language="unknown", model="saaras:v3",
                                  mode="transcribe", flush_signal=True, sample_rate=16000)
                return lk_openai.STT(model="whisper-1")
        raise ValueError(f"Unknown STT_PROVIDER: {STT_PROVIDER!r}")


def _build_llm():
        if LLM_PROVIDER == "groq":
            logger.info("LLM → Groq (%s)", GROQ_LLM_MODEL)
            return lk_groq.LLM(model=GROQ_LLM_MODEL)
        elif LLM_PROVIDER == "openai":
            return lk_openai.LLM(model="gpt-4o")
        elif LLM_PROVIDER == "gemini":
                return lk_google.LLM(model="gemini-2.5-flash",
                                      api_key=os.getenv("GOOGLE_API_KEY"))
                logger.warning("livekit-plugins-google not installed, falling back to Groq")
                return lk_groq.LLM(model=GROQ_LLM_MODEL)
        raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}")


def _build_tts():
        if TTS_PROVIDER == "openai":
            return lk_openai.TTS(model="tts-1", voice="nova", speed=1.1)
        elif TTS_PROVIDER == "sarvam":

            return sarvam.TTS(target_language_code="en-IN",
                              model="bulbul:v3", speaker="rahul", pace=1.1)
            return lk_openai.TTS(model="tts-1", voice="nova", speed=1.1)
raise ValueError(f"Unknown TTS_PROVIDER: {TTS_PROVIDER!r}")


class VeronicaAgent(Agent):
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
        await self.session.generate_reply(
            instructions=(
                "Greet in one sentence. Say you're online and ready to handle comms. "
                "Use 'boss'. Example: 'V.E.R.O.N.I.C.A. online, boss. Ready to handle your comms.'"
            )
        )


async def entrypoint(ctx: JobContext):
    logger.info("VERONICA online — room: %s | LLM=%s", ctx.room.name, LLM_PROVIDER)
    session = AgentSession(turn_detection="vad", min_endpointing_delay=0.3)
    await session.start(
        agent=VeronicaAgent(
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