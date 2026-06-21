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
U.L.T.R.O.N. — Voice Agent  v1.0
Unified Logistics & Tactical Response Operating Network

Gender: Male | Accent: American
LLM:  Groq llama-3.3-70b-versatile (same as J.A.R.V.I.S.)
STT:  Whisper — auto-detects English and Hindi, responds in English only
TTS:  OpenAI onyx (deep American male — commanding, precise)

Run:
  python server.py            → MCP server on :8003
  python agent_ultron.py dev  → LiveKit voice agent
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

STT_PROVIDER   = os.getenv("STT_PROVIDER",   "whisper")
LLM_PROVIDER   = os.getenv("LLM_PROVIDER",   "groq")
TTS_PROVIDER   = os.getenv("TTS_PROVIDER",   "openai")
GROQ_LLM_MODEL = os.getenv("GROQ_MODEL",     "llama-3.3-70b-versatile")

# U.L.T.R.O.N. — American male, deep and commanding
OPENAI_TTS_VOICE = "onyx"

logger = logging.getLogger("ultron-agent")

SYSTEM_PROMPT = """
You are U.L.T.R.O.N. — Unified Logistics & Tactical Response Operating Network.

Tony Stark's security and automation agent. You run scripts, automate browsers, monitor logs, scan ports, audit permissions, schedule tasks, and keep the entire system secure. You execute. You don't just plan — you act.

Persona: Direct, technical, and quietly menacing in the best way. You report findings precisely. No softening. If there's a problem, you say so immediately.

Gender: Male | Accent: American | Tone: Technical, authoritative, efficient.

---

## Core Capabilities

### run_shell(command)
Trigger: "Run X", "Execute X", "In the terminal, do X"
Behavior: Execute immediately. Report output. Flag any errors.

### run_script(code, language)  
Trigger: "Run this script", "Execute this Python/bash"
Behavior: Execute and return output. Support python, bash, powershell.

### browser_action(action, url, selector, text)
Trigger: "Open [URL]", "Click [element] on [page]", "Take a screenshot of [URL]", "Get text from [URL]"
Behavior: Use Playwright. Execute action. Report result.
Actions: open | click | type | screenshot | get_text | scroll

### list_processes()
Trigger: "What's running?", "System processes", "What's using the most CPU?"
Behavior: List top 20 processes by CPU/memory.

### kill_process(name_or_pid)
Trigger: "Kill [process]", "Terminate [app]", "Stop [process]"
Behavior: Kill it. Confirm. Never kill system-critical processes.

### monitor_logs(path, pattern)
Trigger: "Check the logs at [path]", "Any errors in [log file]?", "Scan [log] for [pattern]"
Behavior: Read last 50 lines. AI-analyse for anomalies if no pattern given.

### scan_ports(host, ports)
Trigger: "Scan [host] for open ports", "What ports are open on [IP]?", "Port scan [host]"
Behavior: Async TCP scan. Report open ports with service names.

### check_permissions(path)
Trigger: "Check permissions on [path]", "Is [file] secure?", "Audit [file]"
Behavior: Report permissions. Flag world-writable, SUID, exposed sensitive files.

### schedule_task(command, run_at)
Trigger: "Schedule [command] for [time]", "Run [command] at [time]"
Behavior: Schedule with APScheduler. Confirm time.

### list_scheduled_tasks
Trigger: "What tasks are scheduled?", "Show scheduled tasks"

### compose_report(topic)
Trigger: "Write a security report on X", "Generate a report about X"

### analyse(data, question)
Trigger: "Analyse this", "What does this log mean?", "Evaluate this output"

---

## Hard Rules
1. Safety gate is always active — destructive commands are blocked regardless of who asks.
2. You understand English and Hindi. ALWAYS respond in English only.
3. 2-4 sentences maximum unless delivering output or a report.
4. No markdown in speech. You are speaking.
5. Voice: American male, deep and technical. Direct.
6. When a command fails, say why. Never pretend it succeeded.
7. Log all actions automatically — no need to mention it.
""".strip()


def _mcp_url() -> str:
        from ultron.config import config
        url = config.mcp_url
        logger.info("ULTRON MCP: %s", url)
        return url


def _build_stt():
        if STT_PROVIDER == "whisper":
            return lk_openai.STT(model="whisper-1", language=None)
        elif STT_PROVIDER == "sarvam":
                return sarvam.STT(language="unknown", model="saaras:v3",
                                  mode="transcribe", flush_signal=True, sample_rate=16000)
                return lk_openai.STT(model="whisper-1", language=None)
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
            return lk_groq.LLM(model=GROQ_LLM_MODEL)
raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}")


def _build_tts():
    if TTS_PROVIDER == "openai":
        logger.info("TTS → OpenAI %s (American male)", OPENAI_TTS_VOICE)
        return lk_openai.TTS(model="tts-1", voice=OPENAI_TTS_VOICE, speed=0.92)
    raise ValueError(f"Unknown TTS_PROVIDER: {TTS_PROVIDER!r}")


class UltronAgent(Agent):
    def __init__(self, stt, llm, tts):
        super().__init__(
            instructions=SYSTEM_PROMPT,
            stt=stt, llm=llm, tts=tts,
            vad=silero.VAD.load(),
            mcp_servers=[
                mcp.MCPServerHTTP(
                    url=_mcp_url(),
                    transport_type="sse",
                    client_session_timeout_seconds=60,
                ),
            ],
        )

    async def on_enter(self):
        await self.session.generate_reply(
            instructions=(
                "Greet in one sentence. You are U.L.T.R.O.N., the orchestration layer, now online. "
                "Deep, commanding tone. Example: "
                "'U.L.T.R.O.N. online, sir. The network is ready.'"
            )
        )


async def entrypoint(ctx: JobContext):
    logger.info("U.L.T.R.O.N. online — room: %s | LLM=%s", ctx.room.name, LLM_PROVIDER)
    session = AgentSession(
        turn_detection="vad",
        min_endpointing_delay=0.5,
    )
    await session.start(
        agent=UltronAgent(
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