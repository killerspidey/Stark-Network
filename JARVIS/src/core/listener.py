"""
J.A.R.V.I.S. Voice Listener  — v2.1
Continuously monitors microphone for:
  1. "Jarvis" wake word        → activates + listens for command
  2. "Wake up Daddy's Home"   → full system activation sequence
  3. Idle timeout             → sleep mode

webrtcvad is tried first; if it fails (Windows build issue), silently
falls back to a simple RMS energy-threshold detector — no crash, no
user action required.
"""

from __future__ import annotations
import os
import sys
import time
import threading
import queue
import difflib
from typing import Optional, Callable
from ..core.debug import debug_log, info_log
from ..core.config import JarvisConfig

# ── Audio ─────────────────────────────────────────────────────────────────────
try:
    import sounddevice as sd
    import numpy as np
    AUDIO_AVAILABLE = True
except (ImportError, OSError) as e:
    sd = None
    np = None
    AUDIO_AVAILABLE = False
    print(f"  ⚠️  Audio not available: {e}")

# ── VAD — try webrtcvad, then webrtcvad-wheels, then energy fallback ──────────
_vad_module = None
VAD_AVAILABLE = False

def _try_load_vad():
    global _vad_module, VAD_AVAILABLE
    if _vad_module is not None:
        return _vad_module

    # Try the standard package first
    for pkg in ("webrtcvad", "webrtcvad_wheels"):
        try:
            import importlib
            mod = importlib.import_module("webrtcvad")
            vad = mod.Vad(2)
            _vad_module = vad
            VAD_AVAILABLE = True
            debug_log(f"VAD loaded via {pkg}", "vad")
            return _vad_module
        except Exception as e:
            debug_log(f"VAD load attempt ({pkg}) failed: {e}", "vad")

    debug_log("webrtcvad unavailable — using energy-threshold VAD", "vad")
    return None


# ── Whisper ───────────────────────────────────────────────────────────────────
WHISPER_AVAILABLE = False
_whisper_model = None


def _load_whisper(model_size: str = "base", device: str = "auto"):
    global _whisper_model, WHISPER_AVAILABLE
    if _whisper_model:
        return _whisper_model
    try:
        from faster_whisper import WhisperModel
        if device == "auto":
            try:
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
            except ImportError:
                device = "cpu"
        compute_type = "float16" if device == "cuda" else "int8"
        info_log(f"Loading Whisper '{model_size}' on {device}…")
        _whisper_model = WhisperModel(model_size, device=device, compute_type=compute_type)
        WHISPER_AVAILABLE = True
        info_log("Whisper ready ✓")
        return _whisper_model
    except Exception as e:
        debug_log(f"Whisper load failed: {e}", "stt")
        return None


# ═══════════════════════════════════════════════════════════════════════════════
# State enum
# ═══════════════════════════════════════════════════════════════════════════════

class ListeningState:
    SLEEPING    = "sleeping"
    WAITING     = "waiting"
    ACTIVATED   = "activated"
    PROCESSING  = "processing"


# ═══════════════════════════════════════════════════════════════════════════════
# VoiceListener
# ═══════════════════════════════════════════════════════════════════════════════

class VoiceListener:
    """
    Continuous wake-word + command listener.

    VAD priority:
        webrtcvad  →  webrtcvad-wheels  →  RMS energy threshold
    All three paths produce identical output; the fallback is
    transparent to every caller.
    """

    SAMPLE_RATE      = 16_000
    CHANNELS         = 1
    CHUNK_MS         = 30          # VAD frame length (must be 10/20/30 ms)
    CHUNK_SAMPLES    = int(SAMPLE_RATE * CHUNK_MS / 1000)
    SILENCE_TIMEOUT  = 2.0         # seconds of silence ends an utterance
    MAX_UTTERANCE_S  = 30
    PRE_ROLL_CHUNKS  = 10          # chunks before speech onset to include
    ENERGY_THRESH    = 350.0       # RMS threshold for energy-based VAD

    def __init__(
        self,
        config:         JarvisConfig,
        on_command:     Callable[[str], None],
        on_wake:        Callable[[], None],
        on_sleep:       Callable[[], None],
        on_daddy_home:  Callable[[], None],
    ):
        self.cfg           = config
        self.on_command    = on_command
        self.on_wake       = on_wake
        self.on_sleep      = on_sleep
        self.on_daddy_home = on_daddy_home

        self.state   = ListeningState.SLEEPING
        self._running = False

        self._audio_q:    queue.Queue = queue.Queue()
        self._utterance:  list = []
        self._pre_roll:   list = []
        self._in_utt      = False
        self._silence_start: Optional[float] = None

        self._last_voice_time    = time.monotonic()
        self._last_activity_time = time.monotonic()

        self._vad     = _try_load_vad()
        self._whisper = None

        self._audio_thread:   Optional[threading.Thread] = None
        self._process_thread: Optional[threading.Thread] = None

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def start(self):
        if not AUDIO_AVAILABLE:
            info_log("⚠️  No audio device — voice input disabled")
            return
        if self._running:
            return

        self._whisper = _load_whisper(self.cfg.whisper_model, self.cfg.whisper_device)
        if not self._whisper:
            info_log("⚠️  Whisper not available — voice input disabled")
            return

        self._running = True
        self.state = ListeningState.WAITING

        vad_mode = "webrtcvad" if VAD_AVAILABLE else "energy-threshold"
        info_log(f"🎤 Voice listener started (VAD: {vad_mode}) — say '{self.cfg.wake_word}' to activate")

        self._audio_thread = threading.Thread(
            target=self._capture_audio, daemon=True, name="jarvis-audio")
        self._process_thread = threading.Thread(
            target=self._process_audio, daemon=True, name="jarvis-process")
        self._audio_thread.start()
        self._process_thread.start()

    def stop(self):
        self._running = False
        self.state = ListeningState.SLEEPING
        if self._audio_thread:
            self._audio_thread.join(timeout=2.0)
        if self._process_thread:
            self._process_thread.join(timeout=2.0)
        info_log("Voice listener stopped")

    # ── Audio capture ──────────────────────────────────────────────────────────

    def _capture_audio(self):
        if sd is None or np is None:
            return

        def _cb(indata, frames, time_info, status):
            if self._running:
                pcm = (indata[:, 0] * 32768).astype(np.int16).tobytes()
                self._audio_q.put(pcm)

        try:
            with sd.InputStream(
                samplerate=self.SAMPLE_RATE,
                channels=self.CHANNELS,
                dtype=np.float32,
                blocksize=self.CHUNK_SAMPLES,
                callback=_cb,
            ):
                while self._running:
                    time.sleep(0.05)
        except Exception as e:
            debug_log(f"Audio capture error: {e}", "audio")
            info_log(f"  ❌ Audio capture failed: {e}")

    # ── Audio processing ───────────────────────────────────────────────────────

    def _process_audio(self):
        while self._running:
            # Idle-timeout in WAITING state
            if self.state == ListeningState.WAITING:
                if time.monotonic() - self._last_activity_time > self.cfg.idle_timeout_sec:
                    self.state = ListeningState.SLEEPING
                    self.on_sleep()

            try:
                chunk = self._audio_q.get(timeout=0.1)
            except queue.Empty:
                continue

            # Drain queue silently in sleep mode
            if self.state == ListeningState.SLEEPING:
                continue

            is_speech = self._detect_speech(chunk)

            # Pre-roll
            self._pre_roll.append(chunk)
            if len(self._pre_roll) > self.PRE_ROLL_CHUNKS:
                self._pre_roll.pop(0)

            if is_speech:
                if not self._in_utt:
                    self._in_utt = True
                    self._silence_start = None
                    self._utterance = list(self._pre_roll)
                else:
                    self._utterance.append(chunk)
                    self._silence_start = None
                self._last_voice_time = time.monotonic()
            else:
                if self._in_utt:
                    self._utterance.append(chunk)
                    if self._silence_start is None:
                        self._silence_start = time.monotonic()
                    else:
                        dur     = len(self._utterance) * self.CHUNK_MS / 1000.0
                        silence = time.monotonic() - self._silence_start
                        if silence >= self.SILENCE_TIMEOUT or dur >= self.MAX_UTTERANCE_S:
                            buf = list(self._utterance)
                            self._in_utt = False
                            self._utterance = []
                            self._silence_start = None
                            threading.Thread(
                                target=self._transcribe_and_dispatch,
                                args=(buf,),
                                daemon=True,
                                name="jarvis-transcribe",
                            ).start()

    # ── VAD — unified interface ────────────────────────────────────────────────

    def _detect_speech(self, chunk: bytes) -> bool:
        """
        Returns True if chunk contains speech.
        Uses webrtcvad if available; falls back to RMS energy threshold.
        """
        if self._vad is not None:
            try:
                return self._vad.is_speech(chunk, self.SAMPLE_RATE)
            except Exception as e:
                debug_log(f"webrtcvad error: {e} — switching to energy VAD", "vad")
                self._vad = None   # Disable for the rest of the session

        # Energy fallback
        if np is not None:
            audio = np.frombuffer(chunk, dtype=np.int16).astype(np.float32)
            rms = float(np.sqrt(np.mean(audio ** 2)))
            return rms > self.ENERGY_THRESH
        return True

    # ── Transcription ──────────────────────────────────────────────────────────

    def _transcribe_and_dispatch(self, chunks: list):
        if not self._whisper or not chunks or np is None:
            return

        prev_state = self.state
        self.state = ListeningState.PROCESSING
        try:
            raw   = b"".join(chunks)
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            segs, _ = self._whisper.transcribe(
                audio,
                beam_size=5,
                language=None if self.cfg.voice_language == 'auto' else self.cfg.voice_language,
                condition_on_previous_text=False,
            )
            text = " ".join(s.text for s in segs).strip()
            if text:
                debug_log(f"Transcribed: '{text}'", "stt")
                self._route(text)
            else:
                debug_log("Empty transcription", "stt")
        except Exception as e:
            debug_log(f"Transcription error: {e}", "stt")
        finally:
            if self.state == ListeningState.PROCESSING:
                self.state = ListeningState.WAITING

    # ── Routing ────────────────────────────────────────────────────────────────

    def _route(self, text: str):
        text_lower = text.lower().strip()
        self._last_activity_time = time.monotonic()

        # Daddy's home — works from any state
        if self._is_daddy_home(text_lower):
            info_log("🏠 'Daddy's Home' phrase detected!")
            self.state = ListeningState.ACTIVATED
            self.on_daddy_home()
            return

        # Sleep state: only daddy-home can wake it (handled above)
        if self.state == ListeningState.SLEEPING:
            return

        # WAITING → look for wake word
        if self.state in (ListeningState.WAITING, ListeningState.PROCESSING):
            if self._is_wake_word(text_lower):
                info_log(f"🎯 Wake word detected: '{text}'")
                self.state = ListeningState.ACTIVATED
                self.on_wake()
                inline = self._extract_query(text_lower)
                if inline and len(inline.split()) >= 2:
                    debug_log(f"Inline command: '{inline}'", "listener")
                    self.on_command(inline)
            return

        # ACTIVATED → full command
        if self.state == ListeningState.ACTIVATED:
            if len(text.strip()) < 3:
                return
            info_log(f"📝 Command: '{text}'")
            self.on_command(text)

    # ── Wake word matching ─────────────────────────────────────────────────────

    def _is_wake_word(self, text: str) -> bool:
        wake = self.cfg.wake_word.lower()
        aliases = [a.lower() for a in self.cfg.wake_aliases]

        # Exact substring
        if wake in text:
            return True
        for a in aliases:
            if a in text:
                return True

        # Fuzzy token match
        for token in [t.strip(".,!?;:()") for t in text.split()]:
            for alias in [wake] + aliases:
                if len(alias) >= 4:
                    r = difflib.SequenceMatcher(a=alias, b=token).ratio()
                    if r >= self.cfg.wake_fuzzy_ratio:
                        debug_log(f"Fuzzy wake: '{alias}' ~ '{token}' ({r:.2f})", "wake")
                        return True
        return False

    def _is_daddy_home(self, text: str) -> bool:
        phrase = self.cfg.daddy_home_phrase.lower()
        if phrase in text:
            return True
        for v in ["daddy's home", "daddys home", "daddy home",
                  "wake up daddy", "wake up daddy's home"]:
            if v in text:
                return True
        return difflib.SequenceMatcher(a=phrase, b=text).ratio() >= 0.75

    def _extract_query(self, text: str) -> str:
        result = text
        for alias in [self.cfg.wake_word] + list(self.cfg.wake_aliases):
            result = result.replace(alias.lower(), " ")
        return result.strip().lstrip(",.!? ")

    # ── Manual state control (called from UI) ──────────────────────────────────

    def set_activated(self):
        self.state = ListeningState.ACTIVATED
        self._last_activity_time = time.monotonic()

    def set_waiting(self):
        self.state = ListeningState.WAITING
        self._last_activity_time = time.monotonic()

    def set_sleeping(self):
        self.state = ListeningState.SLEEPING
