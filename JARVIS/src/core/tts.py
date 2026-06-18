"""
J.A.R.V.I.S. Text-to-Speech Engine — v2.2
Agent: J.A.R.V.I.S. | Gender: Male | Accent: British

Priority chain:
  1. edge-tts  en-GB-RyanNeural   (Microsoft neural, British male, free, online)
  2. pyttsx3   British male voice  (offline fallback)
  3. print()                       (last resort)
"""

from __future__ import annotations
import threading
import queue
import re
import time
import os
import asyncio
import tempfile
from typing import Optional, Callable
from ..core.debug import debug_log

_EDGE_AVAILABLE: Optional[bool] = None
_PYGAME_AVAILABLE = False

try:
    import pygame
    pygame.mixer.init()
    _PYGAME_AVAILABLE = True
except Exception:
    pass

_tts_engine   = None
_tts_lock     = threading.Lock()
_speaking_ev  = threading.Event()
_speech_queue: queue.Queue = queue.Queue()
_tts_thread:   Optional[threading.Thread] = None
_stop_ev      = threading.Event()

# J.A.R.V.I.S. = British male
EDGE_VOICE  = os.getenv("TTS_EDGE_VOICE", "en-GB-RyanNeural")
TTS_BACKEND = os.getenv("TTS_BACKEND",    "auto")


def _clean(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'TOOL_CALL:\s*\{.*?\}', '', text, flags=re.DOTALL)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*',     r'\1', text)
    text = re.sub(r'`(.+?)`',       r'\1', text)
    text = re.sub(r'#+\s*',         '',    text)
    text = re.sub(r'^\s*[-•]\s*',   '',    text, flags=re.MULTILINE)
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    text = text.replace("CPU","C.P.U.").replace("RAM","R.A.M.")
    return text.strip()


def _test_edge() -> bool:
    global _EDGE_AVAILABLE
    if _EDGE_AVAILABLE is not None:
        return _EDGE_AVAILABLE
    try:
        import edge_tts  # noqa
        _EDGE_AVAILABLE = True
    except ImportError:
        _EDGE_AVAILABLE = False
    return _EDGE_AVAILABLE


def _speak_edge_sync(text: str) -> bool:
    if not _test_edge():
        return False
    try:
        import edge_tts
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp = f.name
        async def _gen():
            await edge_tts.Communicate(text, EDGE_VOICE).save(tmp)
        try:
            asyncio.run(_gen())
        except RuntimeError:
            loop = asyncio.new_event_loop()
            loop.run_until_complete(_gen())
            loop.close()
        if _PYGAME_AVAILABLE:
            pygame.mixer.music.load(tmp)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                if _stop_ev.is_set():
                    pygame.mixer.music.stop()
                    break
                time.sleep(0.05)
            pygame.mixer.music.unload()
        else:
            import subprocess, platform
            if platform.system() == "Windows":
                subprocess.run(["powershell","-c",f"(New-Object Media.SoundPlayer '{tmp}').PlaySync()"], capture_output=True)
            elif platform.system() == "Darwin":
                subprocess.run(["afplay", tmp], capture_output=True)
            else:
                subprocess.run(["mpg123","-q", tmp], capture_output=True)
        try:
            os.unlink(tmp)
        except Exception:
            pass
        return True
    except Exception as e:
        debug_log(f"edge-tts failed: {e}", "tts")
        if "connect" in str(e).lower() or "network" in str(e).lower():
            global _EDGE_AVAILABLE
            _EDGE_AVAILABLE = False
        return False


def _init_pyttsx3():
    global _tts_engine
    try:
        import pyttsx3
        engine = pyttsx3.init()
        voices = engine.getProperty("voices") or []
        selected = None
        for v in voices:
            vid, vname = (v.id or "").lower(), (v.name or "").lower()
            if any(x in vid or x in vname for x in ["gb","uk","british","ryan"]):
                selected = v.id
                break
        if not selected:
            for v in voices:
                if "en" in (v.id or "").lower() or "english" in (v.name or "").lower():
                    selected = v.id
                    break
        if selected:
            engine.setProperty("voice", selected)
        engine.setProperty("rate",   int(os.getenv("TTS_RATE",   "175")))
        engine.setProperty("volume", float(os.getenv("TTS_VOLUME","0.9")))
        return engine
    except Exception as e:
        debug_log(f"pyttsx3 init failed: {e}", "tts")
        return None


def _speak_pyttsx3_sync(text: str) -> bool:
    global _tts_engine
    with _tts_lock:
        if _tts_engine is None:
            _tts_engine = _init_pyttsx3()
        if _tts_engine is None:
            return False
        try:
            if not _stop_ev.is_set():
                _tts_engine.say(text)
                _tts_engine.runAndWait()
            return True
        except Exception as e:
            debug_log(f"pyttsx3 failed: {e}", "tts")
            try: _tts_engine.stop()
            except Exception: pass
            _tts_engine = None
            return False


def _use_edge() -> bool:
    b = TTS_BACKEND.lower()
    if b == "pyttsx3": return False
    if b == "edge":    return True
    return _test_edge()


def _do_speak(text: str):
    _speaking_ev.set()
    try:
        spoken = False
        if _use_edge():
            spoken = _speak_edge_sync(text)
        if not spoken:
            spoken = _speak_pyttsx3_sync(text)
        if not spoken:
            print(f"\n[J.A.R.V.I.S.] {text}\n")
    finally:
        _speaking_ev.clear()


def speak(text: str, on_start: Optional[Callable]=None, on_done: Optional[Callable]=None):
    clean = _clean(text)
    if not clean: return
    _speech_queue.put((clean, on_start, on_done))
    _ensure_worker()


def speak_blocking(text: str):
    clean = _clean(text)
    if not clean: return
    _do_speak(clean)


def is_speaking() -> bool:
    return _speaking_ev.is_set()


def stop_speaking():
    _stop_ev.set()
    if _PYGAME_AVAILABLE:
        try: pygame.mixer.music.stop()
        except Exception: pass
    with _tts_lock:
        if _tts_engine:
            try: _tts_engine.stop()
            except Exception: pass
    _stop_ev.clear()
    _speaking_ev.clear()


def get_active_backend() -> str:
    return f"edge-tts ({EDGE_VOICE})" if _use_edge() else "pyttsx3 (offline)"


def _worker():
    while True:
        try:
            item = _speech_queue.get(timeout=0.5)
        except queue.Empty:
            continue
        if item is None:
            break
        text, on_start, on_done = item
        if _stop_ev.is_set():
            _speech_queue.task_done()
            continue
        if on_start:
            try: on_start()
            except Exception: pass
        _do_speak(text)
        _speech_queue.task_done()
        if on_done:
            try: on_done()
            except Exception: pass


def _ensure_worker():
    global _tts_thread
    if _tts_thread is None or not _tts_thread.is_alive():
        _tts_thread = threading.Thread(target=_worker, daemon=True, name="jarvis-tts")
        _tts_thread.start()


def shutdown_tts():
    _speech_queue.put(None)
    if _tts_thread:
        _tts_thread.join(timeout=2.0)
