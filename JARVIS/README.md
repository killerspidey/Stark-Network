# J.A.R.V.I.S.
### Just A Rather Very Intelligent System

> *"I'm sorry, were you speaking to me? I could have sworn you were talking to the wall."*  
> — J.A.R.V.I.S., Iron Man (2008)

A fully-featured AI desktop assistant inspired by Tony Stark's JARVIS from the MCU. Voice-activated, system-aware, always listening — powered entirely by **Groq's free API**.

---

## Features

| Capability | Details |
|---|---|
| **Wake Word** | Say *"Jarvis"* — activates instantly from any state |
| **Daddy's Home** | Say *"Wake up, Daddy's Home"* — full system boot sequence |
| **Voice I/O** | Whisper STT + edge-tts (Microsoft neural, `en-GB-RyanNeural`) — pyttsx3 fallback when offline |
| **Idle Sleep** | Auto-sleeps after 5 min, wakes on command |
| **App Control** | Open/close Chrome, Steam, VS Code, Discord — anything |
| **Web Search** | DuckDuckGo primary + Wikipedia fallback, no API key needed |
| **System Info** | CPU, RAM, disk, battery on demand |
| **Screenshots** | Captures screen, optional OCR |
| **File Access** | Read/write files in your home directory |
| **Memory** | Remembers facts across sessions (SQLite) |
| **HUD Interface** | Iron Man–styled PyQt6 desktop app with arc reactor |
| **System Tray** | Minimises to tray, stays running in background |
| **Free AI** | Groq's free tier — llama-3.3-70b, auto rate-limit fallback |

---

## Quick Start

### Prerequisites
- Python 3.10+
- A free [Groq API key](https://console.groq.com) (takes 30 seconds)
- Microphone (for voice input)

### Windows
```bash
# 1. Clone / extract JARVIS
cd JARVIS

# 2. Run the installer (handles venv + deps)
install.bat

# 3. Add your Groq key to .env when prompted
# 4. Launch
run_jarvis.bat
```

### Linux / macOS
```bash
cd JARVIS
chmod +x install.sh
./install.sh
# Follow prompts to add API key
./run_jarvis.sh
```

### Manual
```bash
cd JARVIS
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Edit and add GROQ_API_KEY
python main.py
```

---

## Usage

### Voice Commands
| Say | What happens |
|---|---|
| `"Jarvis"` | Activates, ready for command |
| `"Jarvis, open Chrome"` | Launches Chrome inline (no pause) |
| `"Wake up, Daddy's Home"` | Full activation sequence + greeting |
| `"Jarvis, what's the weather?"` | Live weather lookup |
| `"Jarvis, search for quantum computing"` | Web search + summary |
| `"Jarvis, take a screenshot"` | Captures screen, saves to Pictures |
| `"Jarvis, what's my system status?"` | CPU/RAM/disk report |
| `"Jarvis, open Steam"` | Launches game platform |
| `"Jarvis, remember my birthday is March 15"` | Stores to memory |
| `"Jarvis, what do you know about me?"` | Recalls stored facts |

### Text Commands
Type anything in the input bar and press Enter or click SEND.

### Keyboard Shortcuts
| Key | Action |
|---|---|
| `Ctrl+L` | Clear chat log |
| `Escape` | Stop JARVIS speaking |

### Command Line Flags
```bash
python main.py                # Full GUI + voice
python main.py --text         # Text-only CLI (no GUI, no voice)
python main.py --no-voice     # GUI only, no microphone
python main.py --no-tts       # No voice output
python main.py --debug        # Verbose debug logging
```

---

## Configuration (.env)

```env
# Required
GROQ_API_KEY=gsk_your_key_here

# Models (both free on Groq)
GROQ_MODEL=llama-3.3-70b-versatile     # Smart responses
GROQ_FAST_MODEL=llama-3.1-8b-instant   # Quick queries

# Wake word (default: jarvis)
WAKE_WORD=jarvis
DADDY_HOME_PHRASE=wake up daddy's home

# Idle timeout in seconds (default: 300 = 5 min)
IDLE_TIMEOUT=300

# Voice
TTS_VOICE=en-GB
TTS_RATE=175

# Whisper model: tiny/base/small/medium (base is best balance)
WHISPER_MODEL=base

# Your name (how JARVIS addresses you)
USER_NAME=Sir

# Optional: Brave Search API for better results
BRAVE_SEARCH_API_KEY=
```

---

## Project Structure

```
JARVIS/
├── main.py                  # Entry point
├── requirements.txt
├── .env.example
├── install.bat              # Windows installer
├── install.sh               # Linux/macOS installer
├── jarvis.spec              # PyInstaller build spec
├── assets/
│   └── jarvis_logo.png
└── src/
    ├── core/
    │   ├── config.py        # Config loading
    │   ├── llm.py           # Groq API client
    │   ├── tts.py           # Text-to-speech engine
    │   ├── listener.py      # Wake word + STT
    │   ├── engine.py        # Reply orchestrator
    │   └── system_prompt.py # JARVIS persona
    ├── tools/
    │   ├── web_search.py    # DuckDuckGo + Wikipedia
    │   ├── system_control.py # App/OS control
    │   └── dispatcher.py    # Tool call router
    ├── utils/
    │   └── memory.py        # Persistent SQLite memory
    └── ui/
        └── app.py           # PyQt6 HUD interface
```

---

## Building a Standalone Executable

```bash
pip install pyinstaller
pyinstaller jarvis.spec
# Output: dist/JARVIS/JARVIS.exe
```

---

## Troubleshooting

**"GROQ_API_KEY not set"**
→ Open `.env`, replace `your_groq_api_key_here` with your actual key from [console.groq.com](https://console.groq.com)

**No voice input / microphone not detected**
→ Check your OS microphone permissions. Run `python main.py --text` to test without voice.

**Whisper model downloading on first launch**
→ Run `python download_models.py` after install — this pre-downloads the model (~150 MB) so JARVIS doesn't stall on first voice activation. Use `WHISPER_MODEL=tiny` (~40 MB) for a faster download at slightly lower accuracy.

**pyttsx3 no audio output on Linux**
→ Install: `sudo apt install espeak-ng`

**webrtcvad install fails on Windows**
→ The installer handles this automatically: `requirements.txt` selects `webrtcvad-wheels` on Windows. If voice detection still fails, JARVIS silently falls back to energy-threshold VAD — no crash, no user action needed.

**TTS voice sounds robotic**
→ That's pyttsx3 offline mode. Make sure `edge-tts` is installed (`pip install edge-tts`) and you have internet access. Set `TTS_BACKEND=edge` in `.env` to force it. Voice used: `en-GB-RyanNeural`.

**Rate limit errors from Groq**
→ JARVIS automatically falls back to the fast model. If persistent, wait 1 minute or check [Groq console](https://console.groq.com) for your usage limits.

---

## Architecture Notes

### Why Groq?
Groq's free tier provides access to `llama-3.3-70b-versatile` with generous rate limits. Response latency is sub-second, making voice interaction feel natural. No credit card required.

### Tool Use Pattern
JARVIS uses a prompt-based tool calling pattern. When the LLM decides to use a tool it outputs a `TOOL_CALL: {...}` JSON line. The engine parses this, executes the tool, injects the result, and calls the LLM again for a natural-language response. Up to 5 iterations per query.

### Wake Word Architecture
Continuous audio capture → 30ms VAD chunks → utterance assembly → Whisper transcription → fuzzy wake word matching. VAD priority: webrtcvad → webrtcvad-wheels → RMS energy threshold. All three paths produce identical output; fallback is transparent.

### Memory
SQLite database at `~/.jarvis/memory.db`. Stores facts, conversation history (last 8 turns kept in context), and preferences. Facts persist indefinitely; conversation history is rolling.

---

*Built with the best patterns from ada_v2 and jarvis-main codebases.*
