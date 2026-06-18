@echo off
title J.A.R.V.I.S. Installer v2.1
color 0B

echo.
echo  =======================================================
echo    J . A . R . V . I . S .   INSTALLER  v2.1
echo    Just A Rather Very Intelligent System
echo  =======================================================
echo.

:: ── Python check ──────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Install Python 3.10+ from python.org
    pause & exit /b 1
)
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo  [OK] Python %PYVER% found

:: ── Virtual environment ────────────────────────────────────
if not exist ".venv" (
    echo.
    echo  [*] Creating virtual environment...
    python -m venv .venv
    echo  [OK] Virtual environment created
) else (
    echo  [OK] Virtual environment already exists
)
call .venv\Scripts\activate.bat

:: ── Upgrade pip ────────────────────────────────────────────
echo.
echo  [*] Upgrading pip...
python -m pip install --upgrade pip --quiet

:: ── Install dependencies ───────────────────────────────────
echo.
echo  [*] Installing Python packages (may take a few minutes)...
echo.

:: Install everything from requirements.txt
pip install -r requirements.txt --quiet --no-warn-script-location

:: webrtcvad Windows safety net:
:: requirements.txt already requests webrtcvad-wheels on Windows,
:: but if it failed (e.g. older pip), try the wheels package explicitly.
pip show webrtcvad >nul 2>&1 || (
    echo  [!] webrtcvad missing, trying webrtcvad-wheels...
    pip install webrtcvad-wheels --quiet --no-warn-script-location
)

:: edge-tts safety net
pip show edge-tts >nul 2>&1 || (
    echo  [!] edge-tts missing, installing now...
    pip install edge-tts --quiet
)

echo  [OK] All packages installed

:: ── .env setup ────────────────────────────────────────────
if not exist ".env" (
    echo.
    echo  [*] Creating .env configuration file...
    copy .env.example .env >nul
    echo.
    echo  ============================================================
    echo   ACTION REQUIRED: Set your Groq API key in .env
    echo   1. Get FREE key at: https://console.groq.com  (30 seconds)
    echo   2. Open .env  (opening now)
    echo   3. Replace:  your_groq_api_key_here
    echo      With:     gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxx
    echo  ============================================================
    echo.
    echo  Press any key to open .env for editing...
    pause >nul
    notepad .env
) else (
    echo  [OK] .env file exists
)

:: ── Pre-download Whisper model ─────────────────────────────
echo.
echo  [*] Pre-downloading Whisper speech model...
echo      (This prevents a stall on first voice activation.)
echo      (~150 MB for 'base' model — can take 1-3 minutes)
echo.
python download_models.py
echo  [OK] Whisper model ready

:: ── Desktop shortcut ──────────────────────────────────────
echo.
echo  [*] Creating desktop shortcut...
set SCRIPT_DIR=%~dp0
set SHORTCUT=%USERPROFILE%\Desktop\JARVIS.lnk
set PYTHONEXE=%SCRIPT_DIR%.venv\Scripts\pythonw.exe
set TARGET=%SCRIPT_DIR%main.py

powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; ^
   $s = $ws.CreateShortcut('%SHORTCUT%'); ^
   $s.TargetPath = '%PYTHONEXE%'; ^
   $s.Arguments = '"%TARGET%"'; ^
   $s.WorkingDirectory = '%SCRIPT_DIR%'; ^
   $s.Description = 'J.A.R.V.I.S.'; ^
   $s.Save()" >nul 2>&1

if exist "%SHORTCUT%" (
    echo  [OK] Desktop shortcut created
) else (
    echo  [!] Shortcut failed — use run_jarvis.bat instead
)

:: ── Create run_jarvis.bat ──────────────────────────────────
(
    echo @echo off
    echo cd /d "%%~dp0"
    echo call .venv\Scripts\activate.bat
    echo python main.py %%*
) > run_jarvis.bat

:: ── Done ──────────────────────────────────────────────────
echo.
echo  =======================================================
echo   [OK] INSTALLATION COMPLETE
echo.
echo   Launch JARVIS:
echo     Double-click  JARVIS  on your Desktop
echo     OR run:       run_jarvis.bat
echo     Text-only:    python main.py --text
echo.
echo   Voice quality:
echo     edge-tts (Microsoft neural, en-GB-RyanNeural)
echo     Falls back to pyttsx3 when offline
echo.
echo   TTS backend can be forced in .env:
echo     TTS_BACKEND=edge      # always use edge-tts
echo     TTS_BACKEND=pyttsx3   # always use pyttsx3
echo     TTS_BACKEND=auto      # default: edge when online
echo  =======================================================
echo.
pause
