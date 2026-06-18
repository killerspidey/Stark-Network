# E.D.I.T.H.
### Even Dead, I'm The Hero

> *"EDITH — Even Dead, I'm The Hero. Nice."*  
> — Peter Parker, Spider-Man: Far From Home (2019)

Tony Stark's research and OSINT agent. Deep web research, multi-source synthesis, fact-checking, domain intelligence, IP lookup, WHOIS, DNS, Shodan scans, and persistent vector memory. Reports to J.A.R.V.I.S. as a sub-agent.

---

## Features

| Capability | Details |
|---|---|
| **Deep Research** | Multi-source research reports — Serper search + Firecrawl/BS4 scraping + Groq synthesis |
| **Web Search** | Serper.dev primary → DuckDuckGo free fallback — never returns a stub |
| **URL Scraping** | Firecrawl primary → BeautifulSoup fallback — strips boilerplate, clean article text |
| **Fact Checking** | Cross-references a claim across sources, returns verdict + confidence % |
| **Document Summary** | TL;DR + key points for any pasted text |
| **WHOIS Lookup** | Domain registration info via WHOIS / RDAP (no key needed) |
| **IP Lookup** | Geolocation, ISP, ASN (no key needed) |
| **DNS Lookup** | A, AAAA, MX, TXT, NS, CNAME via Google DNS-over-HTTPS (no key needed) |
| **Shodan Search** | Internet-exposed device/service search (requires free SHODAN_API_KEY) |
| **Domain Intel** | Full report: WHOIS + DNS + IP geolocation in one call |
| **Vector Memory** | Persistent ChromaDB — stores and semantically searches all research across sessions |
| **Voice** | Female · American accent · `alloy` (OpenAI TTS) |
| **Bilingual STT** | Understands English and Hindi — always responds in English |
| **LLM** | Groq llama-3.3-70b-versatile (free tier) — same as J.A.R.V.I.S. |
| **MCP Server** | FastMCP over SSE on port 8002 |

---

## Architecture

```
Microphone ──► STT (Whisper, language=auto)
                    │
                    ▼
             LLM (Groq llama-3.3-70b) ◄───► MCP Server (FastMCP / SSE :8002)
                    │                              │
                    ▼                    ┌─────────┼──────────┐
             TTS (OpenAI alloy)     research    osint      memory
                    │               ├─ deep_research    ├─ whois_lookup    ├─ remember_intel
                    ▼               ├─ search_and_      ├─ ip_lookup       ├─ recall_intel
               Speaker                   summarise     ├─ dns_lookup      ├─ memory_status
                                     ├─ scrape_page    ├─ shodan_search    └─ clear_memory
                                     ├─ fact_check     └─ domain_intel
                                     └─ summarise_
                                          document
```

E.D.I.T.H. runs as two simultaneous processes — MCP server (backend tools) and voice agent (frontend). Both must be running.

---

## Quick Start

### Prerequisites
- Python 3.11+
- [`uv`](https://github.com/astral-sh/uv) — `pip install uv`
- A free [LiveKit Cloud](https://cloud.livekit.io) project
- A free [Groq API key](https://console.groq.com)
- [OpenAI API key](https://platform.openai.com/api-keys) — TTS only

### Install

```bash
cd EDITH

# Windows
install.bat

# Linux / macOS
chmod +x install.sh && ./install.sh

# Manual
uv sync
cp .env.example .env
# Edit .env with your keys
```

### Run — two terminals simultaneously

**Terminal 1 — MCP server (start this first)**
```bash
uv run edith
# Starts FastMCP server on http://127.0.0.1:8002/sse
```

**Terminal 2 — Voice agent**
```bash
uv run edith_voice
```

Then connect via [LiveKit Agents Playground](https://agents-playground.livekit.io).

---

## Usage

### Voice Commands

| Say | What happens |
|---|---|
| `"Research quantum computing"` | 6-source deep research report |
| `"Quick search — who is Sam Altman?"` | Fast web search + 2-sentence summary |
| `"Read this page: [URL]"` | Scrape + extract clean text |
| `"Fact-check: the moon landing was faked"` | Cross-reference + verdict + confidence |
| `"Summarise this"` + paste text | TL;DR + key points |
| `"WHOIS google.com"` | Domain registration info |
| `"Where is IP 8.8.8.8?"` | Geolocation + ISP |
| `"DNS records for github.com"` | A/MX/TXT records |
| `"Full intel on tesla.com"` | WHOIS + DNS + IP in one report |
| `"Shodan search: apache port:80 country:IN"` | Internet scan results |
| `"Remember this: [fact]"` | Stores in persistent vector memory |
| `"What do you know about OpenAI?"` | Semantic memory search |
| `"Memory status"` | Item count and DB path |

---

## Configuration (.env)

```env
# LLM — Groq free tier (same as J.A.R.V.I.S.)
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_FAST_MODEL=llama-3.1-8b-instant

# LiveKit (voice pipeline)
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=APIxxxxxxxxxxxxx
LIVEKIT_API_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx

# TTS — OpenAI (voice output only)
OPENAI_API_KEY=sk-your-key

# Provider selection
STT_PROVIDER=whisper    # whisper | sarvam
LLM_PROVIDER=groq       # groq (default) | openai | gemini
TTS_PROVIDER=openai

# Optional — enhances research quality
SERPER_API_KEY=          # https://serper.dev (2,500 free/month)
FIRECRAWL_API_KEY=       # https://firecrawl.dev (deeper scraping)

# Optional — OSINT
SHODAN_API_KEY=          # https://shodan.io (free account)

# Vector memory path
VECTOR_DB_PATH=~/.edith/vectordb

# MCP server (port 8002)
MCP_HOST=127.0.0.1
MCP_PORT=8002

# Voice identity
# Agent: E.D.I.T.H. | Gender: Female | Accent: American
# Understands: English + Hindi | Responds: English only
VOICE_LANGUAGE=auto

USER_NAME=Sir
DEBUG=false
```

---

## Project Structure

```
EDITH/
├── server.py                   # uv run edith → MCP server on :8002
├── agent_edith.py              # uv run edith_voice → LiveKit voice agent
├── pyproject.toml
├── requirements.txt
├── .env.example
├── install.bat                 # Windows one-click installer
├── install.sh                  # Linux/macOS installer
├── agent_descriptor.json       # Agent bus registration for J.A.R.V.I.S.
├── assets/
│   └── edith_logo.png          # Green HUD logo
└── edith/
    ├── __init__.py
    ├── config.py               # Environment config
    ├── llm.py                  # Groq client
    └── tools/
        ├── __init__.py         # register_all_tools(mcp)
        ├── research.py         # deep_research, search_and_summarise,
        │                       # scrape_page, fact_check, summarise_document
        ├── osint.py            # whois_lookup, ip_lookup, dns_lookup,
        │                       # shodan_search, domain_intel
        └── memory.py           # remember_intel, recall_intel,
                                # memory_status, clear_memory
```

---

## Tool Reference

### Research Tools (5 tools)
| Tool | Description |
|---|---|
| `deep_research(topic, depth)` | Multi-source research report — quick/standard/deep |
| `search_and_summarise(query)` | Fast search + 2-3 sentence summary |
| `scrape_page(url)` | Clean article text extraction from any URL |
| `fact_check(claim)` | Cross-reference + verdict + confidence % |
| `summarise_document(text)` | TL;DR + key points for any text |

### OSINT Tools (5 tools)
| Tool | Description |
|---|---|
| `whois_lookup(domain)` | Registration info — no API key |
| `ip_lookup(ip)` | Geolocation, ISP, ASN — no API key |
| `dns_lookup(domain, type)` | DNS records via Google DoH — no API key |
| `shodan_search(query)` | Internet scan (requires SHODAN_API_KEY) |
| `domain_intel(domain)` | WHOIS + DNS + IP in one call |

### Memory Tools (4 tools)
| Tool | Description |
|---|---|
| `remember_intel(content, topic)` | Store in persistent ChromaDB |
| `recall_intel(query)` | Semantic search across stored research |
| `memory_status` | Item count and DB path |
| `clear_memory(confirm)` | Wipe all stored intel (requires confirm='YES') |

---

## Optional Enhancements

### Vector Memory
```bash
pip install chromadb sentence-transformers
```
Enables semantic search across all stored research. Without it, `remember_intel` / `recall_intel` return a helpful error.

### OSINT
```bash
pip install shodan
```
Required for `shodan_search`. Get a free API key at [shodan.io](https://shodan.io).

### Deep Scraping
Get a free [Firecrawl API key](https://firecrawl.dev) and set `FIRECRAWL_API_KEY` in `.env`. Without it, E.D.I.T.H. falls back to BeautifulSoup — still functional but less precise on complex pages.

---

## Troubleshooting

**`deep_research` returns no sources**
→ Add `SERPER_API_KEY` to `.env` for reliable results. Without it, DuckDuckGo fallback is used.

**Shodan returns "API key required"**
→ Get a free key at [shodan.io](https://shodan.io) and set `SHODAN_API_KEY` in `.env`.

**Memory tools return "not available"**
→ Install: `pip install chromadb sentence-transformers`

**MCP server conflicts with other agents**
→ E.D.I.T.H. runs on port **8002**. F.R.I.D.A.Y. = 8000, V.E.R.O.N.I.C.A. = 8001. Confirm `MCP_PORT=8002`.

**Research takes too long**
→ Use `depth="quick"` for faster results (3 sources). Standard is 6, deep is 10.

---

## Roadmap Status

| Phase | Status | What's built |
|---|---|---|
| Phase 1 — Search Layer | ✅ Complete | Serper/DDG search, Firecrawl/BS4 scraping, WHOIS, DNS, IP, Shodan |
| Phase 2 — Synthesis | ✅ Complete | Multi-source reports, fact-check, citation tracking, ChromaDB vector memory |

---

## Tech Stack

- **[FastMCP](https://github.com/jlowin/fastmcp)** — MCP server framework
- **[LiveKit Agents](https://github.com/livekit/agents)** — real-time voice pipeline
- **Groq** — LLM (llama-3.3-70b-versatile, free tier)
- **OpenAI TTS** (`alloy` voice) — American female
- **Whisper** — STT (auto-detects en + hi)
- **Serper.dev / DuckDuckGo** — web search
- **Firecrawl / BeautifulSoup** — web scraping
- **ChromaDB** — persistent vector memory (optional)
- **Google DNS-over-HTTPS** — DNS lookups (no key)
- **ipapi.co / ip-api.com** — IP geolocation (no key)
- **RDAP / WHOIS** — domain registration (no key)

---

*Reports to J.A.R.V.I.S. via `agent_descriptor.json`. Port 8002. See the agent bus spec for integration details.*
