# F.R.I.D.A.Y.
### Fully Responsive Intelligent Digital Assistant for You

> *"I'm transferring you now."*  
> — F.R.I.D.A.Y., Avengers: Age of Ultron (2015)

Tony Stark's daily intel agent. News briefings, live weather, market data, web search, and scheduled push delivery — all via voice. Reports to J.A.R.V.I.S. as a sub-agent.

---

## Features

| Capability | Details |
|---|---|
| **Global News** | Parallel async RSS from BBC, NYT, Al Jazeera, CNBC, Reuters — title-similarity deduped |
| **Finance News** | Bloomberg, MarketWatch, CNBC, NYT Business feeds |
| **World Monitor** | Deep-links worldmonitor.app with conflicts, hotspots, sanctions, weather, outages layers |
| **Weather** | OpenWeatherMap free tier + wttr.in fallback — no key required for basic use |
| **Market Data** | Live S&P 500, Dow, Nasdaq, BTC, ETH, Gold via yfinance — no API key |
| **Stock Price** | Any ticker symbol — live price + daily % change |
| **Web Search** | Serper.dev primary (2,500 free/month) → DuckDuckGo fallback — never returns a stub |
| **URL Fetch** | BeautifulSoup extraction — strips boilerplate, returns clean article text |
| **Daily Briefing** | APScheduler cron — news + weather + markets at a time you set |
| **Telegram Push** | Optional push delivery of briefings to your Telegram |
| **Voice Pipeline** | LiveKit Agents · Sarvam STT · Groq llama-3.3-70b LLM · OpenAI nova TTS |
| **MCP Server** | FastMCP over SSE — all tools callable by any agent on the bus |

---

## Architecture

```
Microphone ──► STT (Sarvam Saaras v3)
                    │
                    ▼
             LLM (Gemini 2.5 Flash) ◄──────► MCP Server (FastMCP / SSE :8000)
                    │                              ├─ get_world_news
                    ▼                              ├─ get_world_finance_news
             TTS (OpenAI nova)                     ├─ open_world_monitor
                    │                              ├─ get_weather
                    ▼                              ├─ get_market_data
               Speaker                             ├─ get_stock_price
                                                   ├─ search_web
                                                   ├─ fetch_url
                                                   ├─ schedule_briefing
                                                   ├─ run_briefing_now
                                                   └─ cancel_briefing / briefing_status
```

F.R.I.D.A.Y. runs as two simultaneous processes — MCP server (backend tools) and voice agent (frontend). Both must be running at the same time.

---

## Quick Start

### Prerequisites
- Python 3.11+
- [`uv`](https://github.com/astral-sh/uv) — `pip install uv`
- A free [LiveKit Cloud](https://cloud.livekit.io) project
- A free [Groq API key](https://console.groq.com) — used as the default LLM
- [Sarvam API key](https://dashboard.sarvam.ai) (for STT)
- [OpenAI API key](https://platform.openai.com/api-keys) (for TTS)
- [Google API key](https://aistudio.google.com) (optional — only if switching LLM_PROVIDER to gemini)

### Install

```bash
cd FRIDAY
uv sync
cp .env.example .env
# Fill in your API keys — see Configuration section below
```

### Run — two terminals simultaneously

**Terminal 1 — MCP server (start this first)**
```bash
uv run friday
# Starts FastMCP server on http://127.0.0.1:8000/sse
```

**Terminal 2 — Voice agent**
```bash
uv run friday_voice
# Joins LiveKit room and begins listening
```

Then open [LiveKit Agents Playground](https://agents-playground.livekit.io) and connect to your room to talk to F.R.I.D.A.Y.

---

## Usage

### Voice Commands

| Say | What happens |
|---|---|
| `"What's happening in the world?"` | Fetches live news + opens World Monitor |
| `"Brief me"` | Full briefing: news + weather + markets |
| `"What are the markets doing?"` | S&P 500, Dow, Nasdaq, BTC snapshot |
| `"How's Apple stock?"` | Live AAPL price + daily change |
| `"What's the weather in Mumbai?"` | Current conditions for any city |
| `"Search for quantum computing breakthroughs"` | Web search + summary |
| `"Pull up the world monitor"` | Opens worldmonitor.app deep link |
| `"Schedule my morning briefing at 7"` | Sets daily 07:00 briefing via APScheduler |
| `"Give me my briefing now"` | On-demand full briefing |
| `"Cancel my briefing"` | Cancels scheduled daily briefing |
| `"Check finance news"` | Finance headlines + opens finance monitor |

---

## Configuration (.env)

```env
# LiveKit (required for voice)
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=APIxxxxxxxxxxxxx
LIVEKIT_API_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx

# LLM / STT / TTS
GOOGLE_API_KEY=          # Gemini 2.5 Flash (only needed if LLM_PROVIDER=gemini)
OPENAI_API_KEY=          # OpenAI nova TTS (default TTS)
SARVAM_API_KEY=          # Sarvam STT (default STT)

# Provider selection
STT_PROVIDER=sarvam      # sarvam | whisper
LLM_PROVIDER=groq       # groq (default) | gemini | openai
TTS_PROVIDER=openai      # openai | sarvam

# Optional — improves search_web quality
# Serper.dev: 2,500 free searches/month → https://serper.dev
SERPER_API_KEY=

# Optional — improves get_weather
# OpenWeatherMap free tier → https://openweathermap.org/api
OPENWEATHER_API_KEY=

# Optional — Telegram push briefings
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# MCP server address (change if running across WSL)
MCP_HOST=127.0.0.1
MCP_PORT=8000
```

---

## Project Structure

```
FRIDAY/
├── server.py                   # uv run friday → MCP server on :8000
├── agent_friday.py             # uv run friday_voice → LiveKit voice agent
├── pyproject.toml
├── .env.example
├── agent_descriptor.json       # Agent bus registration for J.A.R.V.I.S.
├── assets/
│   └── friday_logo.png
└── friday/
    ├── config.py               # Environment config
    └── tools/
        ├── __init__.py         # Tool registry — register_all_tools(mcp)
        ├── web.py              # search_web, fetch_url, get_world_news,
        │                       # get_world_finance_news, open_world_monitor,
        │                       # open_finance_world_monitor
        ├── weather.py          # get_weather(city)
        ├── markets.py          # get_market_data, get_stock_price(symbol)
        ├── scheduler.py        # schedule_briefing, cancel_briefing,
        │                       # briefing_status, run_briefing_now
        ├── system.py           # get_current_time, get_system_info
        └── utils.py            # format_json, word_count
```

---

## Adding a New Tool

1. Create or open a file in `friday/tools/`
2. Define `register(mcp)` and decorate each tool with `@mcp.tool()`
3. Import and call `register(mcp)` inside `friday/tools/__init__.py`
4. Restart the MCP server — tools appear automatically

---

## Switching Providers

Edit the constants at the top of `agent_friday.py`:

```python
STT_PROVIDER = "sarvam"   # "sarvam" | "whisper"
LLM_PROVIDER = "groq"    # "groq" (default) | "gemini" | "openai"
TTS_PROVIDER = "openai"   # "openai" | "sarvam"
```

---

## Troubleshooting

**Voice agent can't reach MCP server**
→ Make sure `uv run friday` is running first. Check `MCP_HOST` in `.env` — if running MCP on Windows and agent in WSL, set `MCP_HOST` to your Windows IP instead of `127.0.0.1`.

**`search_web` returns no results**
→ DuckDuckGo fallback is active. Add `SERPER_API_KEY` to `.env` for reliable results.

**`get_weather` returns generic data**
→ Add `OPENWEATHER_API_KEY` to `.env`. wttr.in works without a key but is less precise.

**Scheduled briefing not firing**
→ Install APScheduler: `uv add apscheduler`. Briefings run in the MCP server process — it must be running at the scheduled time.

**`get_market_data` returns nothing**
→ Install yfinance: `uv add yfinance`. Markets may also be closed (weekends/holidays).

**Telegram push not working**
→ Verify `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are both set. Get your chat ID by messaging [@userinfobot](https://t.me/userinfobot).

---

## Roadmap Status

| Phase | Status | What's built |
|---|---|---|
| Phase 1 — Data Pipes | ✅ Complete | RSS feeds, weather, market data, web search, scheduler |
| Phase 2 — Summarisation | ✅ Complete | LLM briefing, title dedup, priority by recency |
| Phase 3 — Push Delivery | ✅ Active | APScheduler cron + Telegram push |

---

## Tech Stack

- **[FastMCP](https://github.com/jlowin/fastmcp)** — MCP server framework
- **[LiveKit Agents](https://github.com/livekit/agents)** — real-time voice pipeline
- **Sarvam Saaras v3** — STT
- **Groq llama-3.3-70b** — LLM (default, free)
- **OpenAI TTS** (`nova` voice) — TTS
- **APScheduler** — scheduled briefings
- **yfinance** — live market data (no key)
- **wttr.in / OpenWeatherMap** — weather
- **Serper.dev / DuckDuckGo** — web search
- **[uv](https://github.com/astral-sh/uv)** — Python package manager

---

*Reports to J.A.R.V.I.S. via `agent_descriptor.json`. See the agent bus spec for integration details.*
