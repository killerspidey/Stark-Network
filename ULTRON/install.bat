@echo off
title U.L.T.R.O.N. Installer
color 04

echo.
echo  =======================================================
echo    U . L . T . R . O . N .   INSTALLER  v1.0
echo    Unified Logistics ^& Tactical Response Operating Network
echo    Orchestration Agent
echo  =======================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Install Python 3.11+ from python.org
    pause & exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo  [OK] Python %PYVER%

uv --version >nul 2>&1
if errorlevel 1 (
    echo  [*] Installing uv...
    pip install uv --quiet
)
echo  [OK] uv ready

echo.
echo  [*] Installing U.L.T.R.O.N. dependencies...
uv sync
if errorlevel 1 (
    pip install groq mcp httpx python-dotenv --quiet
)
echo  [OK] Dependencies installed

if not exist ".env" (
    copy .env.example .env >nul
    echo.
    echo  ============================================================
    echo   ACTION REQUIRED: Configure U.L.T.R.O.N.
    echo.
    echo   Required:
    echo     GROQ_API_KEY       → https://console.groq.com (free)
    echo     LIVEKIT_URL/KEY    → https://cloud.livekit.io (free)
    echo     OPENAI_API_KEY     → TTS voice only
    echo.
    echo   Agent Network (set after starting other agents):
    echo     FRIDAY_MCP_URL   = http://127.0.0.1:8000
    echo     VERONICA_MCP_URL = http://127.0.0.1:8001
    echo     EDITH_MCP_URL    = http://127.0.0.1:8002
    echo  ============================================================
    echo.
    echo  Press any key to open .env...
    pause >nul
    notepad .env
)

(
    echo @echo off
    echo cd /d "%%~dp0"
    echo echo Starting U.L.T.R.O.N. MCP Server on :8003...
    echo uv run ultron
) > run_ultron_server.bat

(
    echo @echo off
    echo cd /d "%%~dp0"
    echo echo Starting U.L.T.R.O.N. Voice Agent...
    echo uv run ultron_voice
) > run_ultron_voice.bat

echo.
echo  =======================================================
echo   [OK] U.L.T.R.O.N. INSTALLATION COMPLETE
echo.
echo   Terminal 1: run_ultron_server.bat  (MCP :8003)
echo   Terminal 2: run_ultron_voice.bat   (voice agent)
echo.
echo   Voice: American male (onyx) — deep, commanding
echo   STT:   English + Hindi → responds in English
echo   LLM:   Groq llama-3.3-70b (free)
echo  =======================================================
echo.
pause
