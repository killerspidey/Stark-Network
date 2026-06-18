#!/usr/bin/env bash
# E.D.I.T.H. Installer v1.0 — Linux / macOS
set -e

GREEN='\033[0;32m'; CYAN='\033[0;36m'; YELLOW='\033[1;33m'; NC='\033[0m'

echo -e "${CYAN}"
echo "  ====================================================="
echo "    E . D . I . T . H .   INSTALLER  v1.0"
echo "    Even Dead, I'm The Hero"
echo "    Research & OSINT Agent"
echo "  ====================================================="
echo -e "${NC}"

# Python
if ! command -v python3 &>/dev/null; then
    echo "  [ERROR] Python 3.11+ required."
    exit 1
fi
echo -e "${GREEN}  [OK] $(python3 --version)${NC}"

# uv
if ! command -v uv &>/dev/null; then
    echo -e "${CYAN}  [*] Installing uv...${NC}"
    pip install uv --quiet
fi

# Dependencies
echo -e "${CYAN}  [*] Installing dependencies...${NC}"
uv sync || pip install -r requirements.txt --quiet
echo -e "${GREEN}  [OK] Dependencies installed${NC}"

# .env
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${YELLOW}"
    echo "  ============================================================"
    echo "   ACTION REQUIRED: Configure E.D.I.T.H. in .env"
    echo ""
    echo "   Required:"
    echo "     GROQ_API_KEY      → https://console.groq.com (free)"
    echo "     LIVEKIT_URL       → https://cloud.livekit.io (free)"
    echo "     LIVEKIT_API_KEY + LIVEKIT_API_SECRET"
    echo "     OPENAI_API_KEY    → TTS voice"
    echo ""
    echo "   Optional:"
    echo "     SERPER_API_KEY    → Better search"
    echo "     SHODAN_API_KEY    → OSINT scans"
    echo "     FIRECRAWL_API_KEY → Deep scraping"
    echo "  ============================================================"
    echo -e "${NC}"
    read -p "  Open .env in nano? [Y/n] " yn
    [[ "$yn" =~ ^[Nn] ]] || nano .env
fi

# Run scripts
cat > run_edith_server.sh << 'EOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Starting E.D.I.T.H. MCP Server on :8002..."
uv run edith
EOF
chmod +x run_edith_server.sh

cat > run_edith_voice.sh << 'EOF'
#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Starting E.D.I.T.H. Voice Agent..."
uv run edith_voice
EOF
chmod +x run_edith_voice.sh

echo -e "${GREEN}"
echo "  ====================================================="
echo "   [OK] E.D.I.T.H. INSTALLATION COMPLETE"
echo ""
echo "   Terminal 1: ./run_edith_server.sh  (MCP server)"
echo "   Terminal 2: ./run_edith_voice.sh   (voice agent)"
echo ""
echo "   Voice: American female (alloy)"
echo "   STT:   English + Hindi → responds in English"
echo "   LLM:   Groq llama-3.3-70b (free)"
echo "  ====================================================="
echo -e "${NC}"
