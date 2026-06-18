#!/usr/bin/env bash
# J.A.R.V.I.S. Installer v2.1 — Linux / macOS
set -e

CYAN='\033[0;36m'; GREEN='\033[0;32m'
YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${CYAN}"
echo "  ====================================================="
echo "    J . A . R . V . I . S .   INSTALLER  v2.1"
echo "    Just A Rather Very Intelligent System"
echo "  ====================================================="
echo -e "${NC}"

# ── Python ────────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    echo -e "${RED}  [ERROR] Python 3.10+ required.${NC}"
    exit 1
fi
PYVER=$(python3 --version 2>&1 | cut -d' ' -f2)
echo -e "${GREEN}  [OK] Python $PYVER${NC}"

# ── System audio + TTS deps ───────────────────────────────────
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    echo -e "${CYAN}  [*] Installing system audio/TTS packages...${NC}"
    if command -v apt-get &>/dev/null; then
        sudo apt-get install -y -q \
            portaudio19-dev espeak-ng python3-dev build-essential \
            tesseract-ocr libsndfile1 ffmpeg mpg123 2>/dev/null || true
    elif command -v pacman &>/dev/null; then
        sudo pacman -S --noconfirm portaudio espeak-ng tesseract ffmpeg mpg123 2>/dev/null || true
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y portaudio-devel espeak-ng tesseract ffmpeg mpg123 2>/dev/null || true
    fi
fi

if [[ "$OSTYPE" == "darwin"* ]] && command -v brew &>/dev/null; then
    echo -e "${CYAN}  [*] Installing Homebrew deps...${NC}"
    brew install portaudio espeak ffmpeg tesseract 2>/dev/null || true
fi

# ── Virtual environment ───────────────────────────────────────
if [ ! -d ".venv" ]; then
    echo -e "${CYAN}  [*] Creating virtual environment...${NC}"
    python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip --quiet
echo -e "${GREEN}  [OK] Virtual environment ready${NC}"

# ── Dependencies ──────────────────────────────────────────────
echo -e "${CYAN}  [*] Installing Python packages...${NC}"
pip install -r requirements.txt --quiet || {
    echo -e "${YELLOW}  [!] Bulk install had errors — installing critical packages individually...${NC}"
    pip install groq faster-whisper sounddevice "numpy<2.0.0" --quiet || true
    pip install edge-tts pyttsx3 pygame --quiet || true
    pip install PyQt6 requests beautifulsoup4 --quiet || true
    pip install psutil pyautogui mss Pillow python-dotenv --quiet || true
    pip install duckduckgo-search rapidfuzz --quiet || true
}

# webrtcvad Linux/macOS
pip show webrtcvad &>/dev/null || pip install webrtcvad --quiet || true
# edge-tts safety net
pip show edge-tts &>/dev/null || pip install edge-tts --quiet

echo -e "${GREEN}  [OK] Packages installed${NC}"

# ── .env ──────────────────────────────────────────────────────
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${YELLOW}"
    echo "  ============================================================"
    echo "   ACTION REQUIRED: Add your FREE Groq key to .env"
    echo "   1. Visit: https://console.groq.com  (30 seconds)"
    echo "   2. Edit .env — replace 'your_groq_api_key_here'"
    echo "  ============================================================"
    echo -e "${NC}"
    if command -v nano &>/dev/null; then
        read -p "  Open .env in nano now? [Y/n] " yn
        [[ "$yn" =~ ^[Nn] ]] || nano .env
    fi
fi

# ── Pre-download Whisper model ────────────────────────────────
echo -e "${CYAN}  [*] Pre-downloading Whisper model (~150 MB)...${NC}"
echo "      This prevents a delay on first voice activation."
python download_models.py || echo -e "${YELLOW}  [!] Model download failed — it will retry on first launch.${NC}"
echo -e "${GREEN}  [OK] Whisper ready${NC}"

# ── Run script + desktop entry ────────────────────────────────
cat > run_jarvis.sh << 'INNER'
#!/usr/bin/env bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/.venv/bin/activate"
python "$DIR/main.py" "$@"
INNER
chmod +x run_jarvis.sh

if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    DENTRY="$HOME/.local/share/applications/jarvis.desktop"
    mkdir -p "$(dirname "$DENTRY")"
    cat > "$DENTRY" << DEOF
[Desktop Entry]
Name=J.A.R.V.I.S.
Comment=Just A Rather Very Intelligent System
Exec=$(pwd)/run_jarvis.sh
Icon=$(pwd)/assets/jarvis_logo.png
Terminal=false
Type=Application
Categories=Utility;AI;
DEOF
    chmod +x "$DENTRY"
    echo -e "${GREEN}  [OK] Desktop entry created${NC}"
fi

echo -e "${GREEN}"
echo "  ====================================================="
echo "   [OK] INSTALLATION COMPLETE"
echo ""
echo "   Launch:        ./run_jarvis.sh"
echo "   Text-only:     ./run_jarvis.sh --text"
echo "   Debug mode:    ./run_jarvis.sh --debug"
echo ""
echo "   TTS voice: en-GB-RyanNeural (Microsoft neural)"
echo "   Falls back to pyttsx3 when offline."
echo ""
echo "   TTS_BACKEND in .env:"
echo "     auto     — edge when online, pyttsx3 offline (default)"
echo "     edge     — always use edge-tts"
echo "     pyttsx3  — always use pyttsx3"
echo "  ====================================================="
echo -e "${NC}"
