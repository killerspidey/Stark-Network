@echo off
title E.D.I.T.H. Installer
color 02

echo.
echo  =======================================================
echo    E . D . I . T . H .   INSTALLER  v1.0
echo    Even Dead, I'm The Hero
echo    Research ^& OSINT Agent
echo  =======================================================
echo.

:: ── Python check ──────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Install Python 3.11+ from python.org
    pause & exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo  [OK] Python %PYVER%

:: ── uv check / install ─────────────────────────────────────
uv --version >nul 2>&1
if errorlevel 1 (
    echo  [*] Installing uv...
    pip install uv --quiet
)
echo  [OK] uv ready

:: ── Install dependencies ───────────────────────────────────
echo.
echo  [*] Installing E.D.I.T.H. dependencies...
uv sync
if errorlevel 1 (
    echo  [!] uv sync failed, trying pip...
    pip install -r requirements.txt --quiet
)
echo  [OK] Dependencies installed

:: ── .env setup ─────────────────────────────────────────────
if not exist ".env" (
    echo.
    copy .env.example .env >nul
    echo  ============================================================
    echo   ACTION REQUIRED: Configure E.D.I.T.H.
    echo.
    echo   Required:
    echo     GROQ_API_KEY     → https://console.groq.com (free)
    echo     LIVEKIT_URL      → https://cloud.livekit.io (free)
    echo     LIVEKIT_API_KEY
    echo     LIVEKIT_API_SECRET
    echo     OPENAI_API_KEY   → TTS voice
    echo.
    echo   Optional (enhances capabilities):
    echo     SERPER_API_KEY   → Better web search
    echo     SHODAN_API_KEY   → OSINT / internet scans
    echo     FIRECRAWL_API_KEY→ Deep web scraping
    echo  ============================================================
    echo.
    echo  Press any key to open .env for editing...
    pause >nul
    notepad .env
) else (
    echo  [OK] .env exists
)

:: ── Run scripts ────────────────────────────────────────────
(
    echo @echo off
    echo cd /d "%%~dp0"
    echo echo Starting E.D.I.T.H. MCP Server on :8002...
    echo uv run edith
) > run_edith_server.bat

(
    echo @echo off
    echo cd /d "%%~dp0"
    echo echo Starting E.D.I.T.H. Voice Agent...
    echo uv run edith_voice
) > run_edith_voice.bat

echo.
echo  =======================================================
echo   [OK] E.D.I.T.H. INSTALLATION COMPLETE
echo.
echo   To run E.D.I.T.H.:
echo     Terminal 1: run_edith_server.bat  (MCP server)
echo     Terminal 2: run_edith_voice.bat   (voice agent)
echo.
echo   Voice: American female (alloy)
echo   STT:   English + Hindi → responds in English
echo   LLM:   Groq llama-3.3-70b (free)
echo  =======================================================
echo.
pause
