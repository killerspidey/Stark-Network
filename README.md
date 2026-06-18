# Stark Agent Network

Five AI agents. One command to run them all.

```
python start_network.py
```

---

## Agents

| Agent | Role | Port | Voice |
|---|---|---|---|
| **J.A.R.V.I.S.** | Master — desktop app, system control, orchestrator | Desktop | British male |
| **F.R.I.D.A.Y.** | Intel — news, weather, markets, briefings | 8000 | American female |
| **V.E.R.O.N.I.C.A.** | Comms — Gmail, Outlook, Slack, Telegram | 8001 | American female |
| **E.D.I.T.H.** | Research — OSINT, fact-check, vector memory | 8002 | American female |
| **U.L.T.R.O.N.** | Security — scripts, browser, logs, port scan | 8003 | American male |

All agents use **Groq llama-3.3-70b** (free). All understand English and Hindi, respond in English.

---

## Structure

```
STARK_NETWORK/
├── start_network.py         ← Single entry point for everything
├── .env                     ← ONE config file for all agents
├── requirements.txt         ← ONE dependency file
├── install.bat              ← Windows installer
├── install.sh               ← Linux/macOS installer
├── shared/
│   ├── config.py            ← Shared config (all agents import from here)
│   ├── llm.py               ← Shared Groq client
│   ├── memory.py            ← Shared RAG memory (ChromaDB + SQLite)
│   └── agent_bus.py         ← Agent routing + subprocess management
├── JARVIS/                  ← Master agent (desktop app)
│   ├── main.py
│   ├── src/
│   │   ├── core/            ← LLM, TTS, STT, config, engine
│   │   ├── ui/              ← PyQt6 HUD + network status panel
│   │   ├── agents/          ← Agent bus integration
│   │   └── tools/           ← System control, web search
│   └── assets/jarvis_logo.png
├── FRIDAY/                  ← Sub-agent (MCP server only)
│   ├── server.py
│   └── friday/tools/
├── VERONICA/                ← Sub-agent (MCP server only)
│   ├── server.py
│   └── veronica/tools/
├── EDITH/                   ← Sub-agent (MCP server only)
│   ├── server.py
│   └── edith/tools/
└── ULTRON/                  ← Sub-agent (MCP server only)
    ├── server.py
    └── ultron/tools/
```

---

## Quick start

### 1. Install

```bash
# Windows
install.bat

# Linux / macOS
chmod +x install.sh && ./install.sh
```

### 2. Configure

Edit `.env` — minimum required:
```env
GROQ_API_KEY=gsk_your_key_here   # https://console.groq.com (free)
```

### 3. Run

```bash
# Windows
start_network.bat

# Linux / macOS
./start_network.sh
```

That's it. JARVIS opens, all sub-agents start automatically.

---

## Running options

```bash
# Full network (default)
python start_network.py

# Sub-agents only, no JARVIS UI (headless/server mode)
python start_network.py --no-jarvis

# Specific agents only
python start_network.py --agents friday edith

# Debug mode
python start_network.py --debug

# JARVIS standalone (no sub-agents)
python JARVIS/main.py
```

---

## How JARVIS routes to sub-agents

When you say something to JARVIS, the engine classifies intent using Groq's fast model and routes to the right agent:

```
"What's the news?" → F.R.I.D.A.Y. → get_world_news()
"Check my email"   → V.E.R.O.N.I.C.A. → read_inbox()
"Research Tesla"   → E.D.I.T.H. → deep_research("Tesla")
"Scan open ports"  → U.L.T.R.O.N. → scan_ports("localhost")
"Open Chrome"      → JARVIS local → open_app("chrome")
```

Multi-agent queries are handled automatically:
```
"Research Tesla and email the summary to John"
→ E.D.I.T.H. researches → V.E.R.O.N.I.C.A. emails
```

---

## Memory

JARVIS learns from conversations using RAG (Retrieval-Augmented Generation):

- Every conversation is summarised and embedded in ChromaDB
- Relevant memories are retrieved and injected into context at query time
- Facts you tell JARVIS are stored permanently
- Works across sessions — JARVIS remembers what you told it last week

```
"Remember: my standup is at 10am every day"
→ Stored in ChromaDB + SQLite
→ Retrieved automatically when relevant ("what's happening at 10?")
```

Install ChromaDB for full RAG (already done if you ran the installer):
```bash
pip install chromadb sentence-transformers
```

Falls back to SQLite keyword search if ChromaDB is not installed.

---

## API keys

| Key | Required | Where |
|---|---|---|
| `GROQ_API_KEY` | ✅ Yes | console.groq.com (free) |
| `LIVEKIT_*` | Sub-agent voice | cloud.livekit.io (free) |
| `OPENAI_API_KEY` | Sub-agent TTS | platform.openai.com |
| `SERPER_API_KEY` | Better search | serper.dev (2,500 free/mo) |
| `OPENWEATHER_API_KEY` | Better weather | openweathermap.org (free) |
| `SLACK_BOT_TOKEN` | Slack | api.slack.com |
| `TELEGRAM_BOT_TOKEN` | Telegram | @BotFather |
| `SHODAN_API_KEY` | OSINT | shodan.io (free) |

Gmail and Outlook use OAuth — run the setup scripts once:
```bash
python VERONICA/veronica/oauth/gmail_setup.py
python VERONICA/veronica/oauth/outlook_setup.py
```

---

## Troubleshooting

**Sub-agent won't start**
→ Check the port isn't already in use: `netstat -an | grep 800`
→ Check `GROQ_API_KEY` is set in `.env`

**"JARVIS can't reach F.R.I.D.A.Y."**
→ FRIDAY must be running before JARVIS tries to connect
→ `start_network.py` handles this — sub-agents start first

**Whisper model missing**
→ `python JARVIS/download_models.py`

**ChromaDB errors**
→ Delete `~/.jarvis_network/vectordb/` and restart — it rebuilds automatically

**Port conflict**
→ Change `FRIDAY_PORT`, `VERONICA_PORT`, `EDITH_PORT`, or `ULTRON_PORT` in `.env`
