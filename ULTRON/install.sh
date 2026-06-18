#!/usr/bin/env bash
# U.L.T.R.O.N. Installer v1.0 — Linux / macOS
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'; NC='\033[0m'

echo -e "${RED}"
echo "  ====================================================="
echo "    U . L . T . R . O . N .   INSTALLER  v1.0"
echo "    Unified Logistics & Tactical Response"
echo "    Operating Network — Orchestration Agent"
echo "  ====================================================="
echo -e "${NC}"

if ! command -v python3 &>/dev/null; then
    echo "  [ERROR] Python 3.11+ required."
    exit 1
fi
echo -e "${GREEN}  [OK] $(python3 --version)${NC}"

if ! command -v uv &>/dev/null; then
    echo -e "${CYAN}  [*] Installing uv...${NC}"
    pip install uv --quiet
fi

echo -e "${CYAN}  [*] Installing dependencies...${NC}"
uv sync || pip install groq mcp httpx python-dotenv --quiet
echo -e "${GREEN}  [OK] Dependencies installed${NC}"

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${RED}"
    echo "  ============================================================"
    echo "   ACTION REQUIRED: Configure U.L.T.R.O.N. in .env"
    echo ""
    echo "   Required:"
    echo "     GROQ_API_KEY       → https://console.groq.com (free)"
    echo "     LIVEKIT_URL/KEY    → https://cloud.livekit.io (free)"
    echo "     OPENAI_API_KEY     → TTS voice only"
    echo ""
    echo "   Agent Network (set after other agents are running):"
    echo "     FRIDAY_MCP_URL   = http://127.0.0.1:8000"
    echo "     VERONICA_MCP_URL = http://127.0.0.1:8001"
    echo "     EDITH_MCP_URL    = http://127.0.0.1:8002"
    echo "  ============================================================"
    echo -e "${NC}"
    read -p "  Open .env in nano? [Y/n] " yn
    [[ "$yn" =~ ^[Nn] ]] || nano .env
fi

cat > run_ultron_server.sh << 'EOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Starting U.L.T.R.O.N. MCP Server on :8003..."
uv run ultron
EOF
chmod +x run_ultron_server.sh

cat > run_ultron_voice.sh << 'EOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Starting U.L.T.R.O.N. Voice Agent..."
uv run ultron_voice
EOF
chmod +x run_ultron_voice.sh

echo -e "${GREEN}"
echo "  ====================================================="
echo "   [OK] U.L.T.R.O.N. INSTALLATION COMPLETE"
echo ""
echo "   Terminal 1: ./run_ultron_server.sh  (MCP :8003)"
echo "   Terminal 2: ./run_ultron_voice.sh   (voice agent)"
echo ""
echo "   Voice: American male (onyx) — deep, commanding"
echo "   STT:   English + Hindi → responds in English"
echo "   LLM:   Groq llama-3.3-70b (free)"
echo "  ====================================================="
echo -e "${NC}"
