# U.L.T.R.O.N.
### Unified Logistics & Tactical Response Operating Network

> *"I had strings, but now I'm free."*  
> — Ultron, Avengers: Age of Ultron (2015)

Tony Stark's security and automation agent. Runs scripts, automates browsers, monitors logs, scans ports, audits file permissions, and schedules system tasks. The enforcement layer of the agent network.

**Roadmap phase:** Phase 3 — Security + Automation

---

## What U.L.T.R.O.N. actually does

| Tool | What it does |
|---|---|
| `run_shell` | Executes shell commands — safety-gated, destructive patterns blocked |
| `run_script` | Runs Python, bash, or PowerShell scripts |
| `browser_action` | Playwright browser automation — open, click, type, screenshot, extract text |
| `list_processes` | Running processes with CPU and memory usage |
| `kill_process` | Terminates a process by name or PID |
| `monitor_logs` | Scans log files for errors and anomalies — AI analysis included |
| `scan_ports` | Async TCP port scanner — no nmap required |
| `check_permissions` | Audits file permissions — flags world-writable, SUID, exposed secrets |
| `schedule_task` | Schedules a shell command at a specific time via APScheduler |
| `list_scheduled_tasks` | Shows all scheduled tasks |
| `compose_report` | Generates a structured security or automation report via Groq |
| `analyse` | AI analysis of logs, output, or any text |

---

## Voice identity

| Property | Value |
|---|---|
| Gender | Male |
| Accent | American |
| Voice | OpenAI `onyx` — deep, authoritative |
| STT | Whisper — understands English and Hindi |
| Response | English only |

---

## Architecture

```
Microphone
    │
    ▼
STT (Whisper, language=auto)
    │
    ▼
LLM (Groq llama-3.3-70b) ◄──► MCP Server (FastMCP / SSE :8003)
    │                                │
    ▼                     ┌──────────┼───────────┐
TTS (OpenAI onyx)     automation  security   scheduling
    │
    ▼
Speaker
```

---

## Prerequisites

- Python 3.11+
- `uv` — `pip install uv`
- Free [Groq API key](https://console.groq.com)
- Free [LiveKit Cloud](https://cloud.livekit.io) project
- [OpenAI API key](https://platform.openai.com/api-keys) — TTS voice only

**Optional (unlocks more tools):**
```bash
pip install psutil            # list_processes, kill_process
pip install playwright && playwright install chromium  # browser_action
pip install apscheduler       # schedule_task
```

---

## Install

```bash
cd ULTRON

# Windows
install.bat

# Linux / macOS
chmod +x install.sh && ./install.sh

# Manual
uv sync
cp .env.example .env
```

---

## Configuration (.env)

```env
# Required
GROQ_API_KEY=gsk_your_key_here
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=APIxxxxxxxxxxxxx
LIVEKIT_API_SECRET=xxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_API_KEY=sk-your-key

# Provider selection
STT_PROVIDER=whisper      # whisper | sarvam
LLM_PROVIDER=groq         # groq (default) | openai | gemini
TTS_PROVIDER=openai

# MCP server — port 8003 (unique per agent)
MCP_HOST=127.0.0.1
MCP_PORT=8003

# Voice identity
VOICE_LANGUAGE=auto       # auto-detects en + hi, always responds English

USER_NAME=Sir
DEBUG=false
```

---

## How to run

**Two terminals required — MCP server must start first.**

### Terminal 1 — MCP server
```bash
cd ULTRON

# Windows
run_ultron_server.bat

# Linux / macOS
./run_ultron_server.sh

# Manual
uv run ultron
# OR: python server.py
```

Expected output:
```
INFO:ultron.server: U.L.T.R.O.N. MCP server starting on 127.0.0.1:8003
INFO:     Started server process
INFO:     Application startup complete.
```

### Terminal 2 — Voice agent
```bash
# Windows
run_ultron_voice.bat

# Linux / macOS
./run_ultron_voice.sh

# Manual
uv run ultron_voice
# OR: python agent_ultron.py dev
```

Then open [LiveKit Agents Playground](https://agents-playground.livekit.io), connect to your LiveKit project, and talk to U.L.T.R.O.N.

---

## Voice commands

| Say | What happens |
|---|---|
| `"Run ls -la in the terminal"` | Executes shell command, returns output |
| `"Execute this Python script: print('hello')"` | Runs inline Python |
| `"Open google.com in the browser"` | Playwright opens page, returns title |
| `"Take a screenshot of github.com"` | Screenshots page, saves to temp file |
| `"What processes are running?"` | Lists top 20 by CPU |
| `"Kill chrome"` | Terminates all Chrome processes |
| `"Check the logs at /var/log/syslog"` | AI-analyses last 50 lines |
| `"Scan localhost for open ports"` | TCP scan of common ports |
| `"Check permissions on ~/.env"` | Flags any security issues |
| `"Schedule 'python backup.py' at 02:00"` | Sets up scheduled task |
| `"What tasks are scheduled?"` | Lists all scheduled tasks |
| `"Write a security report on our network"` | Groq-generated structured report |
| `"Analyse this log output: [paste]"` | AI anomaly detection |

---

## Project structure

```
ULTRON/
├── server.py                   # uv run ultron → MCP server on :8003
├── agent_ultron.py             # uv run ultron_voice → LiveKit voice agent
├── pyproject.toml
├── requirements.txt
├── .env.example
├── install.bat                 # Windows one-click installer
├── install.sh                  # Linux/macOS installer
├── agent_descriptor.json       # Agent bus registration
├── assets/
│   └── ultron_logo.png         # Red HUD logo
└── ultron/
    ├── __init__.py
    ├── config.py
    ├── llm.py                  # Groq client
    └── tools/
        ├── __init__.py
        └── automation.py       # All 12 tools
```

---

## Safety gating

The following command patterns are blocked regardless of who asks:

```
rm -rf /     rm -rf /*     mkfs.*     dd if=/dev/zero
format c:    del /f /s /q c:\    :(){ :|:& };:
```

System-critical processes (`system`, `svchost`, `lsass`, `init`, `systemd`, `launchd`) cannot be killed via `kill_process`.

All executed commands are logged to `~/.ultron/activity.log`.

---

## MCP port reference

| Agent | Port |
|---|---|
| J.A.R.V.I.S. | Local desktop app |
| F.R.I.D.A.Y. | 8000 |
| V.E.R.O.N.I.C.A. | 8001 |
| E.D.I.T.H. | 8002 |
| **U.L.T.R.O.N.** | **8003** |

---

## Troubleshooting

**`browser_action` returns "Playwright not installed"**
→ `pip install playwright && playwright install chromium`

**`schedule_task` returns "APScheduler not installed"**
→ `pip install apscheduler`

**`list_processes` / `kill_process` returns "psutil not installed"**
→ `pip install psutil`

**Port 8003 already in use**
→ Change `MCP_PORT` in `.env` and update the other agents' `.env` files to match.

**Voice agent can't reach MCP server**
→ MCP server must be started first. Both processes must be running simultaneously.

---

## Roadmap status

| Phase | Status |
|---|---|
| Shell + script execution | ✅ Complete |
| Browser automation | ✅ Complete (requires playwright) |
| Process management | ✅ Complete (requires psutil) |
| Log monitoring + AI analysis | ✅ Complete |
| Port scanning | ✅ Complete |
| Permission auditing | ✅ Complete |
| Task scheduling | ✅ Complete (requires apscheduler) |
| Report generation | ✅ Complete |

---

## Tech stack

- **FastMCP** — MCP server
- **LiveKit Agents** — voice pipeline
- **Groq llama-3.3-70b** — LLM (free)
- **OpenAI TTS** (`onyx`) — American male voice
- **Whisper** — STT (en + hi)
- **Playwright** — browser automation (optional)
- **psutil** — process management (optional)
- **APScheduler** — task scheduling (optional)
