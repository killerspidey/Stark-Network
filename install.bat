@echo off
title Stark Agent Network Installer
color 0B

echo.
echo  =======================================================
echo    S T A R K   A G E N T   N E T W O R K
echo    Full Installation
echo  =======================================================
echo.

:: ── Python check ──────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python 3.11+ required.
    echo  Download from: https://python.org
    pause & exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo  [OK] Python %PYVER%

:: ── uv check / install ────────────────────────────────────
uv --version >nul 2>&1
if errorlevel 1 (
    echo  [*] Installing uv package manager...
    pip install uv --quiet
    if errorlevel 1 (
        echo  [ERROR] Could not install uv.
        pause & exit /b 1
    )
)
echo  [OK] uv ready

:: ── Virtual environment ───────────────────────────────────
if not exist ".venv" (
    echo.
    echo  [*] Creating virtual environment...
    python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip --quiet
echo  [OK] Virtual environment ready

:: ── Core dependencies ─────────────────────────────────────
echo.
echo  [*] Installing core dependencies...
pip install -r requirements.txt --quiet --no-warn-script-location
if errorlevel 1 (
    echo  [!] Some packages failed. Trying critical packages individually...
    pip install groq PyQt6 faster-whisper sounddevice "numpy<2.0.0" --quiet
    pip install edge-tts pyttsx3 pygame pyautogui psutil mss Pillow --quiet
    pip install mcp httpx python-dotenv requests beautifulsoup4 --quiet
    pip install feedparser yfinance apscheduler --quiet
    pip install google-auth-oauthlib google-api-python-client slack-sdk --quiet
)
echo  [OK] Core dependencies installed

:: ── webrtcvad Windows fix ─────────────────────────────────
pip show webrtcvad >nul 2>&1 || pip install webrtcvad-wheels --quiet
echo  [OK] VAD ready

:: ── Optional: ChromaDB for RAG memory ────────────────────
echo.
echo  [*] Installing vector memory (ChromaDB)...
pip install chromadb sentence-transformers --quiet
if errorlevel 1 (
    echo  [!] ChromaDB optional install failed - JARVIS will use SQLite memory
) else (
    echo  [OK] Vector memory ready
)

:: ── .env setup ────────────────────────────────────────────
if not exist ".env" (
    echo.
    copy .env.example .env >nul
    echo  ============================================================
    echo   ACTION REQUIRED: Configure the network
    echo.
    echo   Minimum required (opening .env now):
    echo     GROQ_API_KEY  → https://console.groq.com (free, 30 sec)
    echo.
    echo   For sub-agent voice (FRIDAY/VERONICA/EDITH/ULTRON):
    echo     LIVEKIT_URL/KEY/SECRET → https://cloud.livekit.io (free)
    echo     OPENAI_API_KEY         → https://platform.openai.com
    echo  ============================================================
    echo.
    echo  Opening .env for editing...
    notepad .env
    echo.
    echo  Press any key after saving .env to continue...
    pause >nul
) else (
    echo  [OK] .env already exists
)

:: ── Download Whisper model ────────────────────────────────
echo.
echo  [*] Pre-downloading Whisper speech model (~150 MB)...
echo      This prevents a delay on first voice activation.
python JARVIS\download_models.py
echo  [OK] Whisper model ready

:: ── V.E.R.O.N.I.C.A. Gmail OAuth ─────────────────────────
echo.
set /p DO_GMAIL="  Setup Gmail for VERONICA? [y/N] "
if /i "%DO_GMAIL%"=="y" (
    echo  [*] Starting Gmail OAuth flow...
    echo      A browser window will open. Log in with your Google account.
    python -m veronica.oauth.gmail_setup
)

:: ── V.E.R.O.N.I.C.A. Outlook OAuth ──────────────────────
set /p DO_OUTLOOK="  Setup Outlook for VERONICA? [y/N] "
if /i "%DO_OUTLOOK%"=="y" (
    echo  [*] Starting Outlook OAuth flow...
    python -m veronica.oauth.outlook_setup
)

:: ── Run scripts ────────────────────────────────────────────
(
    echo @echo off
    echo cd /d "%%~dp0"
    echo call .venv\Scripts\activate.bat
    echo python start_network.py %%*
) > start_network.bat

(
    echo @echo off
    echo cd /d "%%~dp0"
    echo call .venv\Scripts\activate.bat
    echo python start_network.py --no-jarvis %%*
) > start_agents_only.bat

(
    echo @echo off
    echo cd /d "%%~dp0"
    echo call .venv\Scripts\activate.bat
    echo python JARVIS\main.py %%*
) > start_jarvis_only.bat

:: ── Desktop shortcut ──────────────────────────────────────
set SCRIPT_DIR=%~dp0
set SHORTCUT=%USERPROFILE%\Desktop\Stark Network.lnk
set PYTHONEXE=%SCRIPT_DIR%.venv\Scripts\pythonw.exe

powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; ^
   $s  = $ws.CreateShortcut('%SHORTCUT%'); ^
   $s.TargetPath      = '%SCRIPT_DIR%start_network.bat'; ^
   $s.WorkingDirectory = '%SCRIPT_DIR%'; ^
   $s.Description     = 'Stark Agent Network'; ^
   $s.Save()" >nul 2>&1

echo.
echo  =======================================================
echo   [OK] STARK NETWORK INSTALLATION COMPLETE
echo.
echo   Launch the full network:
echo     Double-click  "Stark Network"  on Desktop
echo     OR run:  start_network.bat
echo.
echo   Launch options:
echo     start_network.bat          Full network + JARVIS UI
echo     start_agents_only.bat      Sub-agents only (headless)
echo     start_jarvis_only.bat      JARVIS standalone
echo.
echo   Sub-agent ports:
echo     F.R.I.D.A.Y.      :8000
echo     V.E.R.O.N.I.C.A.  :8001
echo     E.D.I.T.H.        :8002
echo     U.L.T.R.O.N.      :8003
echo  =======================================================
echo.
pause
