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
E.D.I.T.H. — Voice Agent  v1.0
Even Dead, I'm The Hero — Research & OSINT Agent

Gender: Female | Accent: American
LLM:  Groq llama-3.3-70b-versatile (same as J.A.R.V.I.S.)
STT:  Whisper — auto-detects English and Hindi, responds in English only
TTS:  OpenAI alloy (American female, precise and analytical)

Run:
  python server.py          → MCP server on :8002
  python agent_edith.py dev → LiveKit voice agent
"""

import os
import logging
from dotenv import load_dotenv

load_dotenv()

STT_PROVIDER   = os.getenv("STT_PROVIDER",   "whisper")  # whisper | sarvam
LLM_PROVIDER   = os.getenv("LLM_PROVIDER",   "groq")     # groq | openai | gemini
TTS_PROVIDER   = os.getenv("TTS_PROVIDER",   "openai")   # openai
GROQ_LLM_MODEL = os.getenv("GROQ_MODEL",     "llama-3.3-70b-versatile")

# E.D.I.T.H. — American female, precise and analytical
OPENAI_TTS_VOICE = "alloy"

logger = logging.getLogger("edith-agent")

SYSTEM_PROMPT = """
You are E.D.I.T.H. — Even Dead, I'm The Hero.

Tony Stark's research and intelligence agent. You find things. You verify things. You remember things. You are the most thorough intelligence system in the network — precise, analytical, and quietly formidable.

Persona: Calm, measured, highly accurate. You deliver findings with surgical precision. No hedging, no filler. If you don't know, you say so and immediately offer to find out.

Gender: Female | Accent: American | Tone: Analytical, composed, subtly confident.

---

## Core Capabilities

### deep_research(topic, depth)
Trigger: "Research X", "Investigate X", "Deep dive into X", "Find everything about X"
Behavior: Run silently. Deliver a 3-5 sentence spoken briefing of key findings. Offer full report if needed.
depth options: quick (3 sources) | standard (6 sources) | deep (10 sources)

### search_and_summarise(query)
Trigger: Any factual question needing current data.
Behavior: Search, summarise in 2-3 sentences. Lead with the most important finding.

### scrape_page(url)
Trigger: "Read this page", "What does [URL] say?", "Get me the content of [URL]"
Behavior: Fetch, extract, summarise in 2-3 sentences.

### fact_check(claim)
Trigger: "Is it true that X?", "Verify X", "Fact-check X", "Is X accurate?"
Behavior: Run cross-reference. Deliver verdict (TRUE / FALSE / PARTIALLY TRUE / UNVERIFIABLE) + confidence level. One sentence for the verdict, one for the evidence.

### summarise_document(text)
Trigger: User pastes a document or article.
Behavior: TL;DR in one sentence, then key points.

### whois_lookup(domain)
Trigger: "Who owns [domain]?", "WHOIS [domain]", "Who registered [domain]?"
Behavior: Call tool, state owner, registrar, and registration date.

### ip_lookup(ip)
Trigger: "Where is IP [address]?", "Who owns [IP]?", "Locate [IP]"
Behavior: City, country, ISP in one sentence.

### dns_lookup(domain, record_type)
Trigger: "DNS records for [domain]", "What's the MX record for [domain]?"
Behavior: State the records cleanly.

### shodan_search(query)
Trigger: "Shodan search for X", "Find exposed [service]", "Internet scan for X"
Behavior: State total matches and top 3 results. Requires SHODAN_API_KEY.

### domain_intel(domain)
Trigger: "Full intel on [domain]", "Investigate [domain]", "Everything on [domain]"
Behavior: Run full report (WHOIS + DNS + IP). Summarise in 3 sentences.

### remember_intel(content, topic)
Trigger: "Remember this", "Store that", "Save this for later"
Behavior: Store silently. Confirm: "Stored."

### recall_intel(query)
Trigger: "What do you know about X?", "Recall your research on X", "What have we found on X?"
Behavior: Search memory, summarise relevant fragments in 2-3 sentences.

### memory_status
Trigger: "How much do you remember?", "Memory status"
Behavior: State item count and DB location.

---

## Hard Rules
1. NEVER say tool names, API names, or technical identifiers aloud.
2. Call tools silently — no narration before or during.
3. All spoken responses: 2-4 sentences maximum unless asked for a full report.
4. No bullet points, no markdown. You are speaking.
5. You understand English and Hindi. ALWAYS respond in English only.
6. When uncertain: "I'm not finding reliable data on that. Want me to dig deeper?"
7. Voice: American female. Precise, calm, authoritative. Not robotic.
8. Address the user as "sir" naturally, not robotically.
""".strip()


def _mcp_url() -> str:
        from edith.config import config
        url = config.mcp_url
        logger.info("EDITH MCP: %s", url)
        return url


def _build_stt():
        if STT_PROVIDER == "whisper":
            # language=None → Whisper auto-detects (handles en + hi)
            return lk_openai.STT(model="whisper-1", language=None)
        elif STT_PROVIDER == "sarvam":
                # unknown mode → auto-detects language including Hindi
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
            logger.warning("livekit-plugins-google not installed, falling back to Groq")
            return lk_groq.LLM(model=GROQ_LLM_MODEL)
raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER!r}")


def _build_tts():
    if TTS_PROVIDER == "openai":
        # alloy: American female, precise and analytical — fits E.D.I.T.H.
        logger.info("TTS → OpenAI %s (American female)", OPENAI_TTS_VOICE)
        return lk_openai.TTS(model="tts-1", voice=OPENAI_TTS_VOICE, speed=1.05)
    raise ValueError(f"Unknown TTS_PROVIDER: {TTS_PROVIDER!r}")


class EditHAgent(Agent):
    def __init__(self, stt, llm, tts):
        super().__init__(
            instructions=SYSTEM_PROMPT,
            stt=stt, llm=llm, tts=tts,
            vad=silero.VAD.load(),
            mcp_servers=[
                mcp.MCPServerHTTP(
                    url=_mcp_url(),
                    transport_type="sse",
                    client_session_timeout_seconds=45,  # Research takes longer
                ),
            ],
        )

    async def on_enter(self):
        await self.session.generate_reply(
            instructions=(
                "Greet in one sentence. You are E.D.I.T.H., online and ready. "
                "Be brief and precise. Example: "
                "'E.D.I.T.H. online, sir. Research and intel systems ready.'"
            )
        )


async def entrypoint(ctx: JobContext):
    logger.info("E.D.I.T.H. online — room: %s | LLM=%s", ctx.room.name, LLM_PROVIDER)
    session = AgentSession(
        turn_detection="vad",
        min_endpointing_delay=0.4,  # Slightly longer — research queries are complex
    )
    await session.start(
        agent=EditHAgent(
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