#!/usr/bin/env bash
# Stark Agent Network — Linux/macOS Installer
set -e

CYAN='\033[0;36m'; GREEN='\033[0;32m'
GOLD='\033[0;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${CYAN}"
echo "  ====================================================="
echo "    S T A R K   A G E N T   N E T W O R K"
echo "    Full Installation"
echo "  ====================================================="
echo -e "${NC}"

# ── Python ────────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    echo -e "${RED}  [✗] Python 3.11+ required.${NC}"
    exit 1
fi
PYVER=$(python3 --version 2>&1 | cut -d' ' -f2)
echo -e "${GREEN}  [OK] Python $PYVER${NC}"

# ── System audio/TTS dependencies ─────────────────────────────
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    echo -e "${CYAN}  [*] Installing system packages...${NC}"
    if command -v apt-get &>/dev/null; then
        sudo apt-get install -y -q \
            portaudio19-dev espeak-ng python3-dev build-essential \
            libsndfile1 ffmpeg mpg123 tesseract-ocr 2>/dev/null || true
    elif command -v pacman &>/dev/null; then
        sudo pacman -S --noconfirm portaudio espeak-ng ffmpeg mpg123 tesseract 2>/dev/null || true
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y portaudio-devel espeak-ng ffmpeg mpg123 tesseract 2>/dev/null || true
    fi
fi

if [[ "$OSTYPE" == "darwin"* ]] && command -v brew &>/dev/null; then
    echo -e "${CYAN}  [*] Installing Homebrew packages...${NC}"
    brew install portaudio espeak ffmpeg mpg123 tesseract 2>/dev/null || true
fi

# ── uv ────────────────────────────────────────────────────────
if ! command -v uv &>/dev/null; then
    echo -e "${CYAN}  [*] Installing uv...${NC}"
    pip install uv --quiet
fi
echo -e "${GREEN}  [OK] uv ready${NC}"

# ── Virtual environment ────────────────────────────────────────
if [ ! -d ".venv" ]; then
    echo -e "${CYAN}  [*] Creating virtual environment...${NC}"
    python3 -m venv .venv
fi
source .venv/bin/activate
pip install --upgrade pip --quiet
echo -e "${GREEN}  [OK] Virtual environment ready${NC}"

# ── Core dependencies ──────────────────────────────────────────
echo -e "${CYAN}  [*] Installing core dependencies...${NC}"
pip install -r requirements.txt --quiet || {
    echo -e "${GOLD}  [!] Bulk install failed — trying individually...${NC}"
    pip install groq PyQt6 faster-whisper sounddevice "numpy<2.0.0" --quiet || true
    pip install edge-tts pyttsx3 pygame pyautogui psutil mss Pillow --quiet || true
    pip install mcp httpx python-dotenv requests beautifulsoup4 --quiet || true
    pip install feedparser yfinance apscheduler --quiet || true
    pip install google-auth-oauthlib google-api-python-client slack-sdk --quiet || true
}
echo -e "${GREEN}  [OK] Core dependencies installed${NC}"

# ── webrtcvad ─────────────────────────────────────────────────
pip show webrtcvad &>/dev/null || pip install webrtcvad --quiet || true
echo -e "${GREEN}  [OK] VAD ready${NC}"

# ── ChromaDB (optional) ───────────────────────────────────────
echo -e "${CYAN}  [*] Installing vector memory (optional)...${NC}"
pip install chromadb sentence-transformers --quiet && \
    echo -e "${GREEN}  [OK] ChromaDB ready${NC}" || \
    echo -e "${GOLD}  [!] ChromaDB skipped — JARVIS will use SQLite memory${NC}"

# ── .env setup ────────────────────────────────────────────────
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${GOLD}"
    echo "  ============================================================"
    echo "   ACTION REQUIRED: Configure the network"
    echo "   Edit .env and add at minimum:"
    echo "     GROQ_API_KEY → https://console.groq.com (free)"
    echo "  ============================================================"
    echo -e "${NC}"
    if command -v nano &>/dev/null; then
        read -p "  Open .env in nano now? [Y/n] " yn
        [[ "$yn" =~ ^[Nn] ]] || nano .env
    fi
fi

# ── Download Whisper model ────────────────────────────────────
echo -e "${CYAN}  [*] Pre-downloading Whisper model (~150 MB)...${NC}"
python JARVIS/download_models.py || echo -e "${GOLD}  [!] Model download failed — will retry on first launch${NC}"

# ── Gmail OAuth (optional) ────────────────────────────────────
read -p "  Setup Gmail for VERONICA? [y/N] " yn
if [[ "$yn" =~ ^[Yy] ]]; then
    cd VERONICA && python -m veronica.oauth.gmail_setup; cd ..
fi

read -p "  Setup Outlook for VERONICA? [y/N] " yn
if [[ "$yn" =~ ^[Yy] ]]; then
    cd VERONICA && python -m veronica.oauth.outlook_setup; cd ..
fi

# ── Run scripts ────────────────────────────────────────────────
cat > start_network.sh << 'EOF'
#!/usr/bin/env bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/.venv/bin/activate"
python "$DIR/start_network.py" "$@"
EOF
chmod +x start_network.sh

cat > start_agents_only.sh << 'EOF'
#!/usr/bin/env bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/.venv/bin/activate"
python "$DIR/start_network.py" --no-jarvis "$@"
EOF
chmod +x start_agents_only.sh

cat > start_jarvis_only.sh << 'EOF'
#!/usr/bin/env bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/.venv/bin/activate"
python "$DIR/JARVIS/main.py" "$@"
EOF
chmod +x start_jarvis_only.sh

# ── Desktop entry (Linux) ─────────────────────────────────────
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    DENTRY="$HOME/.local/share/applications/stark-network.desktop"
    mkdir -p "$(dirname "$DENTRY")"
    cat > "$DENTRY" << DEOF
[Desktop Entry]
Name=Stark Agent Network
Comment=J.A.R.V.I.S. + Sub-agents
Exec=$(pwd)/start_network.sh
Icon=$(pwd)/JARVIS/assets/jarvis_logo.png
Terminal=false
Type=Application
Categories=Utility;AI;
DEOF
    chmod +x "$DENTRY"
    echo -e "${GREEN}  [OK] Desktop entry created${NC}"
fi

echo -e "${GREEN}"
echo "  ====================================================="
echo "   [OK] STARK NETWORK INSTALLATION COMPLETE"
echo ""
echo "   Launch the full network:"
echo "     ./start_network.sh"
echo ""
echo "   Launch options:"
echo "     ./start_network.sh               Full network + JARVIS UI"
echo "     ./start_agents_only.sh           Sub-agents only (headless)"
echo "     ./start_jarvis_only.sh           JARVIS standalone"
echo "     ./start_network.sh --debug       Debug mode"
echo ""
echo "   Sub-agent ports:"
echo "     F.R.I.D.A.Y.      :8000"
echo "     V.E.R.O.N.I.C.A.  :8001"
echo "     E.D.I.T.H.        :8002"
echo "     U.L.T.R.O.N.      :8003"
echo "  ====================================================="
echo -e "${NC}"
