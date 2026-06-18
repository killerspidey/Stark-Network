# -*- mode: python ; coding: utf-8 -*-
# J.A.R.V.I.S. PyInstaller build spec
# Build: pyinstaller jarvis.spec

import sys
from pathlib import Path

ROOT = Path(SPEC).parent

block_cipher = None

a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / 'assets'), 'assets'),
        (str(ROOT / '.env.example'), '.'),
    ],
    hiddenimports=[
        'src.core.config',
        'src.core.llm',
        'src.core.tts',
        'src.core.listener',
        'src.core.engine',
        'src.core.system_prompt',
        'src.core.debug',
        'src.tools.web_search',
        'src.tools.system_control',
        'src.tools.dispatcher',
        'src.utils.memory',
        'src.ui.app',
        'groq',
        'faster_whisper',
        'sounddevice',
        'webrtcvad',
        'pyttsx3',
        'pyttsx3.drivers',
        'pyttsx3.drivers.sapi5',
        'pyttsx3.drivers.nsss',
        'pyttsx3.drivers.espeak',
        'PyQt6',
        'PyQt6.QtWidgets',
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'psutil',
        'pyautogui',
        'mss',
        'bs4',
        'requests',
        'dotenv',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'scipy', 'pandas'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JARVIS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,        # No console window (GUI app)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / 'assets' / 'jarvis_logo.png'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JARVIS',
)
