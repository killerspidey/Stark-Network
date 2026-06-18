"""
J.A.R.V.I.S. Desktop Application
PyQt6-based desktop app with Iron Man HUD aesthetic.
Features: animated arc reactor, voice waveform, conversation log, status bar.
"""

from __future__ import annotations
import sys
import os
import time
import threading
from typing import Optional
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QTextEdit, QLineEdit, QPushButton, QSystemTrayIcon,
    QMenu, QSizePolicy, QFrame, QScrollArea, QStackedWidget,
    QGraphicsOpacityEffect,
)
from PyQt6.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QPropertyAnimation,
    QEasingCurve, QSize, QPoint, QRect, pyqtProperty, QObject,
)
from PyQt6.QtGui import (
    QFont, QColor, QPainter, QPen, QBrush, QLinearGradient,
    QRadialGradient, QPixmap, QPainterPath, QFontDatabase,
    QIcon, QAction, QKeySequence, QShortcut, QTextCursor,
    QConicalGradient,
)

# ── Colour palette (MCU JARVIS / Iron Man HUD) ──────────────────
C_BG          = "#050d15"       # Near-black background
C_BG2         = "#0a1520"       # Slightly lighter panels
C_ACCENT      = "#00c8ff"       # Cyan / arc reactor blue
C_ACCENT_DIM  = "#007499"       # Dimmed cyan
C_ACCENT_GLOW = "#33d4ff"       # Bright glow
C_GOLD        = "#ffc107"       # Iron Man gold
C_RED         = "#ff3c3c"       # Alert red
C_GREEN       = "#00ff9f"       # Success green
C_TEXT        = "#cce8f4"       # Primary text
C_TEXT_DIM    = "#4a7a99"       # Dim text / labels
C_JARVIS      = "#00c8ff"       # JARVIS speech colour
C_USER        = "#ffc107"       # User speech colour
C_BORDER      = "#0d2233"       # Panel borders

FONT_MONO     = "Consolas"      # Fallback monospace
FONT_UI       = "Segoe UI"


# ═══════════════════════════════════════════════════════════════════════════════
# Worker thread – runs JARVIS brain without blocking UI
# ═══════════════════════════════════════════════════════════════════════════════

class JarvisWorker(QObject):
    """Runs the JARVIS engine in a background thread."""
    response_ready  = pyqtSignal(str)        # Final response text
    status_update   = pyqtSignal(str)        # Status bar message
    speaking_start  = pyqtSignal()
    speaking_done   = pyqtSignal()
    error_signal    = pyqtSignal(str)

    def __init__(self, engine, tts_speak, tts_stop):
        super().__init__()
        self.engine    = engine
        self._speak    = tts_speak
        self._stop     = tts_stop
        self._busy     = False

    @property
    def busy(self):
        return self._busy

    def process(self, query: str):
        if self._busy:
            return
        self._busy = True
        self.status_update.emit("Processing…")
        try:
            response = self.engine.reply(query)
            if response:
                self.response_ready.emit(response)
                self.speaking_start.emit()
                from src.core.tts import speak
                speak(response, on_done=lambda: self.speaking_done.emit())
            else:
                self.error_signal.emit("No response generated.")
        except Exception as e:
            self.error_signal.emit(str(e))
        finally:
            self._busy = False
            self.status_update.emit("Ready")


# ═══════════════════════════════════════════════════════════════════════════════
# Arc Reactor Widget  (animated glowing circle)
# ═══════════════════════════════════════════════════════════════════════════════

class ArcReactorWidget(QWidget):
    """Animated arc reactor – pulses when listening, spins when processing."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(120, 120)
        self._angle       = 0.0
        self._pulse       = 0.0
        self._pulse_dir   = 1
        self._state       = "idle"   # idle | listening | processing | speaking

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)   # ~33 fps

    def set_state(self, state: str):
        self._state = state

    def _tick(self):
        if self._state == "processing":
            self._angle = (self._angle + 4) % 360
        elif self._state == "listening":
            self._angle = (self._angle + 1) % 360
        elif self._state == "speaking":
            self._angle = (self._angle + 2) % 360

        self._pulse += 0.05 * self._pulse_dir
        if self._pulse >= 1.0:
            self._pulse_dir = -1
        elif self._pulse <= 0.0:
            self._pulse_dir = 1

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx, cy = self.width() / 2, self.height() / 2
        r = min(cx, cy) - 8

        # ── Outer glow ring ────────────────────────────────────────
        glow_alpha = int(80 + 80 * self._pulse)
        if self._state == "idle":
            glow_color = QColor(0, 120, 180, glow_alpha // 2)
        elif self._state == "listening":
            glow_color = QColor(0, 200, 255, glow_alpha)
        elif self._state == "processing":
            glow_color = QColor(255, 193, 7, glow_alpha)
        elif self._state == "speaking":
            glow_color = QColor(0, 255, 159, glow_alpha)
        else:
            glow_color = QColor(0, 120, 180, glow_alpha // 2)

        for i in range(6, 0, -1):
            pen = QPen(glow_color, i * 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))
            glow_color.setAlpha(glow_color.alpha() // 2)

        # ── Main circle ────────────────────────────────────────────
        grad = QRadialGradient(cx, cy, r)
        grad.setColorAt(0.0, QColor(C_ACCENT_GLOW).darker(110))
        grad.setColorAt(0.4, QColor(C_ACCENT))
        grad.setColorAt(1.0, QColor(C_BG2))
        painter.setBrush(QBrush(grad))
        pen = QPen(QColor(C_ACCENT), 2)
        painter.setPen(pen)
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r - 4), int(r - 4))

        # ── Spinning arc (processing / listening) ─────────────────
        if self._state in ("processing", "listening", "speaking"):
            arc_pen = QPen(QColor(C_ACCENT_GLOW), 3)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            span = 120 if self._state == "processing" else 60
            painter.drawArc(
                int(cx - r + 6), int(cy - r + 6),
                int((r - 6) * 2), int((r - 6) * 2),
                int(self._angle * 16), span * 16
            )

        # ── Inner hexagonal core ───────────────────────────────────
        inner_r = r * 0.35
        hex_pts = []
        import math
        for i in range(6):
            angle = math.radians(60 * i - 30)
            hx = cx + inner_r * math.cos(angle)
            hy = cy + inner_r * math.sin(angle)
            hex_pts.append(QPoint(int(hx), int(hy)))

        core_color = QColor(C_ACCENT_GLOW)
        core_color.setAlpha(int(180 + 60 * self._pulse))
        painter.setBrush(QBrush(core_color))
        painter.setPen(QPen(QColor(C_ACCENT), 1))

        path = QPainterPath()
        path.moveTo(hex_pts[0])
        for pt in hex_pts[1:]:
            path.lineTo(pt)
        path.closeSubpath()
        painter.drawPath(path)

        painter.end()


# ═══════════════════════════════════════════════════════════════════════════════
# Chat Bubble  (single message)
# ═══════════════════════════════════════════════════════════════════════════════

class ChatBubble(QFrame):
    def __init__(self, text: str, role: str = "jarvis", parent=None):
        super().__init__(parent)
        self.role = role
        self.setObjectName("bubble_" + role)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(2)

        # Role label
        label_text = "J.A.R.V.I.S." if role == "jarvis" else "You"
        label_color = C_JARVIS if role == "jarvis" else C_USER
        lbl = QLabel(label_text)
        lbl.setFont(QFont(FONT_MONO, 8, QFont.Weight.Bold))
        lbl.setStyleSheet(f"color: {label_color}; background: transparent;")
        layout.addWidget(lbl)

        # Message text
        msg = QLabel(text)
        msg.setWordWrap(True)
        msg.setFont(QFont(FONT_MONO, 10))
        msg.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        msg.setStyleSheet(f"color: {C_TEXT}; background: transparent;")
        layout.addWidget(msg)

        # Timestamp
        ts = QLabel(datetime.now().strftime("%H:%M:%S"))
        ts.setFont(QFont(FONT_MONO, 7))
        ts.setStyleSheet(f"color: {C_TEXT_DIM}; background: transparent;")
        layout.addWidget(ts)

        bg = "#0d1e2f" if role == "jarvis" else "#101a10"
        border = C_JARVIS if role == "jarvis" else C_USER
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: 1px solid {border}33;
                border-left: 3px solid {border};
                border-radius: 4px;
            }}
        """)


# ═══════════════════════════════════════════════════════════════════════════════
# Waveform Widget  (voice visualiser)
# ═══════════════════════════════════════════════════════════════════════════════

class WaveformWidget(QWidget):
    """Animated waveform shown when JARVIS is speaking or listening."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(40)
        self._bars   = [0.0] * 20
        self._active = False
        self._color  = QColor(C_ACCENT)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def set_active(self, active: bool, color: str = C_ACCENT):
        self._active = active
        self._color  = QColor(color)

    def _tick(self):
        import random, math
        if self._active:
            self._bars = [
                abs(math.sin(time.monotonic() * 6 + i) * 0.7 + random.uniform(-0.15, 0.15))
                for i in range(20)
            ]
        else:
            self._bars = [max(0.0, v - 0.07) for v in self._bars]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        bar_w = w / len(self._bars)
        for i, v in enumerate(self._bars):
            bh = max(2, int(v * (h - 4)))
            x  = int(i * bar_w + 1)
            y  = (h - bh) // 2
            color = QColor(self._color)
            color.setAlpha(int(120 + 135 * v))
            painter.fillRect(x, y, int(bar_w - 2), bh, color)
        painter.end()


# ═══════════════════════════════════════════════════════════════════════════════
# Status Bar Widget
# ═══════════════════════════════════════════════════════════════════════════════

class JarvisStatusBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(28)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(16)

        self._state_lbl = QLabel("● IDLE")
        self._state_lbl.setFont(QFont(FONT_MONO, 8, QFont.Weight.Bold))
        self._state_lbl.setStyleSheet(f"color: {C_ACCENT_DIM};")

        self._msg_lbl = QLabel("System nominal.")
        self._msg_lbl.setFont(QFont(FONT_MONO, 8))
        self._msg_lbl.setStyleSheet(f"color: {C_TEXT_DIM};")

        self._time_lbl = QLabel("")
        self._time_lbl.setFont(QFont(FONT_MONO, 8))
        self._time_lbl.setStyleSheet(f"color: {C_TEXT_DIM};")
        self._time_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)

        layout.addWidget(self._state_lbl)
        layout.addWidget(self._msg_lbl, 1)
        layout.addWidget(self._time_lbl)

        self.setStyleSheet(f"background: {C_BG2}; border-top: 1px solid {C_BORDER};")

        self._clock = QTimer(self)
        self._clock.timeout.connect(self._update_clock)
        self._clock.start(1000)
        self._update_clock()

    def set_state(self, state: str):
        states = {
            "idle":       ("● IDLE",       C_ACCENT_DIM),
            "listening":  ("◉ LISTENING",  C_ACCENT),
            "processing": ("◈ THINKING",   C_GOLD),
            "speaking":   ("◎ SPEAKING",   C_GREEN),
            "sleeping":   ("○ SLEEP",      C_TEXT_DIM),
        }
        text, color = states.get(state, ("● IDLE", C_ACCENT_DIM))
        self._state_lbl.setText(text)
        self._state_lbl.setStyleSheet(f"color: {color};")

    def set_message(self, msg: str):
        self._msg_lbl.setText(msg)

    def _update_clock(self):
        self._time_lbl.setText(datetime.now().strftime("%a %d %b  %H:%M:%S"))


# ═══════════════════════════════════════════════════════════════════════════════
# Main Window
# ═══════════════════════════════════════════════════════════════════════════════

class JarvisWindow(QMainWindow):

    # Signals from worker thread → UI
    _sig_add_message   = pyqtSignal(str, str)   # text, role
    _sig_status        = pyqtSignal(str)
    _sig_set_state     = pyqtSignal(str)
    _sig_show_banner   = pyqtSignal(str)

    def __init__(self, engine, config):
        super().__init__()
        self.engine = engine
        self.cfg    = config
        self._listener = None
        self._worker   = None
        self._worker_thread = None

        self._setup_signals()
        self._setup_ui()
        self._setup_tray()
        self._setup_hotkeys()
        self._setup_worker()

        # Auto-start voice listener
        QTimer.singleShot(1500, self._start_listener)

    # ── Signal wiring ──────────────────────────────────────────────────────────

    def _setup_signals(self):
        self._sig_add_message.connect(self._add_message_ui)
        self._sig_status.connect(self._on_status)
        self._sig_set_state.connect(self._on_state_change)
        self._sig_show_banner.connect(self._show_banner)

    # ── UI construction ────────────────────────────────────────────────────────

    def _setup_ui(self):
        self.setWindowTitle("J.A.R.V.I.S.")
        self.setMinimumSize(820, 640)
        self.resize(1000, 700)
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background-color: {C_BG}; color: {C_TEXT}; }}
            QScrollBar:vertical {{ background: {C_BG2}; width: 8px; border-radius: 4px; }}
            QScrollBar::handle:vertical {{ background: {C_ACCENT_DIM}; border-radius: 4px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QLineEdit {{
                background: {C_BG2}; color: {C_TEXT}; border: 1px solid {C_BORDER};
                border-bottom: 2px solid {C_ACCENT_DIM}; border-radius: 4px;
                padding: 6px 10px; font-family: {FONT_MONO}; font-size: 11pt;
            }}
            QLineEdit:focus {{ border-bottom: 2px solid {C_ACCENT}; }}
            QPushButton {{
                background: {C_BG2}; color: {C_ACCENT}; border: 1px solid {C_ACCENT_DIM};
                border-radius: 4px; padding: 6px 14px;
                font-family: {FONT_MONO}; font-size: 9pt; font-weight: bold;
            }}
            QPushButton:hover {{ background: #0d2233; border-color: {C_ACCENT}; }}
            QPushButton:pressed {{ background: #051525; }}
            QPushButton:disabled {{ color: {C_TEXT_DIM}; border-color: {C_BORDER}; }}
        """)

        # ── Central widget ────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header bar ────────────────────────────────────────────
        header = self._build_header()
        root.addWidget(header)

        # ── Main content area ─────────────────────────────────────
        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)

        # Left panel: arc reactor + info
        left = self._build_left_panel()
        content.addWidget(left)

        # Right panel: chat
        right = self._build_chat_panel()
        content.addWidget(right, 1)

        root.addLayout(content, 1)

        # ── Input bar ─────────────────────────────────────────────
        input_bar = self._build_input_bar()
        root.addWidget(input_bar)

        # ── Status bar ────────────────────────────────────────────
        self._status_bar = JarvisStatusBar()
        root.addWidget(self._status_bar)

    def _build_header(self) -> QWidget:
        frame = QFrame()
        frame.setFixedHeight(56)
        frame.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {C_BG}, stop:0.5 #061825, stop:1 {C_BG});
                border-bottom: 1px solid {C_ACCENT_DIM};
            }}
        """)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 0, 16, 0)

        # Logo
        logo_path = str(Path(__file__).parent.parent.parent / "assets" / "jarvis_logo.png")
        if os.path.exists(logo_path):
            logo = QLabel()
            pix  = QPixmap(logo_path).scaledToHeight(40, Qt.TransformationMode.SmoothTransformation)
            logo.setPixmap(pix)
            layout.addWidget(logo)

        # Title
        title = QLabel("J.A.R.V.I.S.")
        title.setFont(QFont(FONT_MONO, 18, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C_ACCENT}; letter-spacing: 4px;")
        layout.addWidget(title)

        subtitle = QLabel("Just A Rather Very Intelligent System")
        subtitle.setFont(QFont(FONT_UI, 8))
        subtitle.setStyleSheet(f"color: {C_TEXT_DIM}; padding-left: 10px;")
        layout.addWidget(subtitle)

        layout.addStretch()

        # State indicator
        self._header_state = QLabel("INITIALIZING")
        self._header_state.setFont(QFont(FONT_MONO, 9, QFont.Weight.Bold))
        self._header_state.setStyleSheet(f"color: {C_ACCENT_DIM};")
        layout.addWidget(self._header_state)

        return frame

    def _build_left_panel(self) -> QWidget:
        panel = QFrame()
        panel.setFixedWidth(190)
        panel.setStyleSheet(f"""
            QFrame {{
                background: {C_BG2};
                border-right: 1px solid {C_BORDER};
            }}
        """)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Arc reactor
        self._arc = ArcReactorWidget()
        layout.addWidget(self._arc, 0, Qt.AlignmentFlag.AlignHCenter)

        # State label
        self._arc_label = QLabel("IDLE")
        self._arc_label.setFont(QFont(FONT_MONO, 9, QFont.Weight.Bold))
        self._arc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._arc_label.setStyleSheet(f"color: {C_ACCENT_DIM};")
        layout.addWidget(self._arc_label)

        # Divider
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet(f"background: {C_BORDER};")
        div.setFixedHeight(1)
        layout.addWidget(div)

        # ── Network status panel ──────────────────────────────────────────────
        net_label = QLabel("AGENT NETWORK")
        net_label.setFont(QFont(FONT_MONO, 7, QFont.Weight.Bold))
        net_label.setStyleSheet(f"color: {C_TEXT_DIM}; letter-spacing: 2px;")
        layout.addWidget(net_label)

        # One indicator row per sub-agent
        self._agent_indicators: dict = {}
        agent_colors = {
            "F.R.I.D.A.Y.":   "#ff9800",  # orange
            "V.E.R.O.N.I.C.A.": "#c455f5", # purple
            "E.D.I.T.H.":      "#50e888",  # green
            "U.L.T.R.O.N.":   "#ff4444",  # red
        }
        for agent_name, color in agent_colors.items():
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)

            dot = QLabel("●")
            dot.setFont(QFont(FONT_MONO, 10))
            dot.setFixedWidth(16)
            dot.setStyleSheet(f"color: {C_TEXT_DIM};")  # grey = offline

            lbl = QLabel(agent_name)
            lbl.setFont(QFont(FONT_MONO, 7))
            lbl.setStyleSheet(f"color: {C_TEXT_DIM};")

            row.addWidget(dot)
            row.addWidget(lbl, 1)

            row_widget = QWidget()
            row_widget.setLayout(row)
            layout.addWidget(row_widget)

            self._agent_indicators[agent_name] = (dot, lbl, color)

        # Network start/stop button
        self._network_btn = QPushButton("▶  START NETWORK")
        self._network_btn.setFixedHeight(30)
        self._network_btn.setStyleSheet(f"""
            QPushButton {{
                background: #0a1a0a; color: {C_GREEN};
                border: 1px solid {C_GREEN}55; border-radius: 4px;
                font-family: {FONT_MONO}; font-size: 8pt; font-weight: bold;
            }}
            QPushButton:hover {{ background: #0d220d; border-color: {C_GREEN}; }}
        """)
        self._network_btn.clicked.connect(self._toggle_network)
        layout.addWidget(self._network_btn)

        # Network poll timer
        self._net_timer = QTimer(self)
        self._net_timer.timeout.connect(self._poll_network_status)
        self._net_timer.start(5000)  # Poll every 5 seconds

        # Divider
        div2 = QFrame()
        div2.setFrameShape(QFrame.Shape.HLine)
        div2.setStyleSheet(f"background: {C_BORDER};")
        div2.setFixedHeight(1)
        layout.addWidget(div2)

        # Quick action buttons
        for label, action in [
            ("🎤  MIC",        self._toggle_mic),
            ("📸  SCREENSHOT", self._do_screenshot),
            ("⚙️  SYSINFO",    self._do_sysinfo),
            ("🗑️  CLEAR",      self._clear_chat),
        ]:
            btn = QPushButton(label)
            btn.clicked.connect(action)
            btn.setFixedHeight(30)
            layout.addWidget(btn)

        layout.addStretch()

        # Waveform
        self._waveform = WaveformWidget()
        layout.addWidget(self._waveform)

        # Wake word hint
        hint = QLabel(f'Say "{self.cfg.wake_word.upper()}" to activate')
        hint.setFont(QFont(FONT_MONO, 7))
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color: {C_TEXT_DIM};")
        layout.addWidget(hint)

        return panel

    def _toggle_network(self):
        """Start or stop the sub-agent network."""
        import threading
        btn_text = self._network_btn.text()
        if "START" in btn_text:
            self._network_btn.setText("◌  STARTING…")
            self._network_btn.setEnabled(False)
            def _start():
                results = self.engine.start_network()
                # Update UI on main thread
                QTimer.singleShot(0, lambda: self._on_network_started(results))
            threading.Thread(target=_start, daemon=True).start()
        else:
            self.engine.stop_network()
            self._network_btn.setText("▶  START NETWORK")
            self._network_btn.setStyleSheet(self._network_btn.styleSheet())
            for name, (dot, lbl, color) in self._agent_indicators.items():
                dot.setStyleSheet(f"color: {C_TEXT_DIM};")
                lbl.setStyleSheet(f"color: {C_TEXT_DIM};")

    def _on_network_started(self, results: dict):
        self._network_btn.setEnabled(True)
        online = sum(1 for v in results.values() if v)
        total  = len(results)
        if online == total:
            self._network_btn.setText("■  STOP NETWORK")
            self._network_btn.setStyleSheet(f"""
                QPushButton {{
                    background: #1a0a0a; color: {C_RED};
                    border: 1px solid {C_RED}55; border-radius: 4px;
                    font-family: {FONT_MONO}; font-size: 8pt; font-weight: bold;
                }}
                QPushButton:hover {{ background: #220d0d; border-color: {C_RED}; }}
            """)
        else:
            self._network_btn.setText(f"▶  RETRY ({online}/{total})")
        self._poll_network_status()

    def _poll_network_status(self):
        """Poll agent bus for live status and update indicators."""
        try:
            status = self.engine.network_status()
            agent_map = {
                "friday":   "F.R.I.D.A.Y.",
                "veronica": "V.E.R.O.N.I.C.A.",
                "edith":    "E.D.I.T.H.",
                "ultron":   "U.L.T.R.O.N.",
            }
            for key, display in agent_map.items():
                if display not in self._agent_indicators:
                    continue
                dot, lbl, color = self._agent_indicators[display]
                is_online = status.get(key, "offline") == "online"
                if is_online:
                    dot.setStyleSheet(f"color: {color};")
                    lbl.setStyleSheet(f"color: {color};")
                else:
                    dot.setStyleSheet(f"color: {C_TEXT_DIM};")
                    lbl.setStyleSheet(f"color: {C_TEXT_DIM};")
        except Exception:
            pass

    def _build_chat_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Banner (for wake-up messages)
        self._banner = QLabel("")
        self._banner.setFixedHeight(0)
        self._banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._banner.setFont(QFont(FONT_MONO, 10, QFont.Weight.Bold))
        self._banner.setStyleSheet(f"background: #0d1e0d; color: {C_GREEN}; padding: 4px;")
        layout.addWidget(self._banner)

        # Scroll area for chat bubbles
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet("background: transparent;")
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._chat_container = QWidget()
        self._chat_container.setStyleSheet("background: transparent;")
        self._chat_layout = QVBoxLayout(self._chat_container)
        self._chat_layout.setContentsMargins(12, 12, 12, 12)
        self._chat_layout.setSpacing(8)
        self._chat_layout.addStretch()

        self._scroll.setWidget(self._chat_container)
        layout.addWidget(self._scroll, 1)

        return panel

    def _build_input_bar(self) -> QWidget:
        frame = QFrame()
        frame.setFixedHeight(56)
        frame.setStyleSheet(f"""
            QFrame {{
                background: {C_BG2};
                border-top: 1px solid {C_BORDER};
            }}
        """)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        prompt_lbl = QLabel(">_")
        prompt_lbl.setFont(QFont(FONT_MONO, 11, QFont.Weight.Bold))
        prompt_lbl.setStyleSheet(f"color: {C_ACCENT};")
        layout.addWidget(prompt_lbl)

        self._input = QLineEdit()
        self._input.setPlaceholderText(f'Type a command or query… (or say "{self.cfg.wake_word}")')
        self._input.returnPressed.connect(self._on_text_submit)
        layout.addWidget(self._input, 1)

        send_btn = QPushButton("SEND")
        send_btn.setFixedWidth(70)
        send_btn.clicked.connect(self._on_text_submit)
        layout.addWidget(send_btn)

        stop_btn = QPushButton("STOP")
        stop_btn.setFixedWidth(60)
        stop_btn.setStyleSheet(f"color: {C_RED}; border-color: {C_RED}55;")
        stop_btn.clicked.connect(self._stop_speaking)
        layout.addWidget(stop_btn)

        return frame

    # ── System tray ────────────────────────────────────────────────────────────

    def _setup_tray(self):
        icon_path = str(Path(__file__).parent.parent.parent / "assets" / "jarvis_logo.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else self.style().standardIcon(
            self.style().StandardPixmap.SP_ComputerIcon)

        self._tray = QSystemTrayIcon(icon, self)
        menu = QMenu()
        menu.addAction("Show JARVIS",  self.show)
        menu.addAction("Hide",         self.hide)
        menu.addSeparator()
        menu.addAction("Quit",         QApplication.quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.raise_()

    # ── Hotkeys ────────────────────────────────────────────────────────────────

    def _setup_hotkeys(self):
        QShortcut(QKeySequence("Ctrl+L"), self, self._clear_chat)
        QShortcut(QKeySequence("Escape"), self, self._stop_speaking)

    # ── Worker thread ──────────────────────────────────────────────────────────

    def _setup_worker(self):
        from src.core.tts import speak, stop_speaking

        self._worker_thread = QThread()
        self._worker = JarvisWorker(self.engine, speak, stop_speaking)
        self._worker.moveToThread(self._worker_thread)

        self._worker.response_ready.connect(
            lambda text: self._sig_add_message.emit(text, "jarvis"))
        self._worker.status_update.connect(
            lambda msg: self._sig_status.emit(msg))
        self._worker.speaking_start.connect(
            lambda: self._sig_set_state.emit("speaking"))
        self._worker.speaking_done.connect(
            lambda: self._sig_set_state.emit("listening"))
        self._worker.error_signal.connect(
            lambda e: self._sig_add_message.emit(f"Error: {e}", "jarvis"))

        self._worker_thread.start()

    # ── Voice listener ─────────────────────────────────────────────────────────

    def _start_listener(self):
        from src.core.listener import VoiceListener
        from src.core.system_prompt import build_wakeup_speech
        from src.core.tts import speak, stop_speaking

        def on_command(text: str):
            self._sig_add_message.emit(text, "user")
            self._sig_set_state.emit("processing")
            threading.Thread(
                target=self._worker.process,
                args=(text,),
                daemon=True
            ).start()

        def on_wake():
            self._sig_set_state.emit("listening")
            self._sig_status.emit("Listening…")
            speak("Yes, " + self.cfg.user_name + "?")

        def on_sleep():
            self._sig_set_state.emit("sleeping")
            self._sig_status.emit("Idle — say JARVIS to wake")
            speak("Going dormant. I'll be here when you need me, " + self.cfg.user_name + ".")

        def on_daddy_home():
            speech = build_wakeup_speech(self.cfg.user_name)
            self._sig_set_state.emit("listening")
            self._sig_show_banner.emit("⚡ ALL SYSTEMS ACTIVATED")
            speak(speech)
            self._sig_status.emit("Ready for your commands, " + self.cfg.user_name)

        self._listener = VoiceListener(
            config=self.cfg,
            on_command=on_command,
            on_wake=on_wake,
            on_sleep=on_sleep,
            on_daddy_home=on_daddy_home,
        )
        self._listener.start()
        self._sig_set_state.emit("idle")
        self._sig_status.emit("Voice listener active")

    # ── UI Slot callbacks ──────────────────────────────────────────────────────

    def _add_message_ui(self, text: str, role: str):
        """Insert a chat bubble into the conversation."""
        bubble = ChatBubble(text, role)
        # Insert before the trailing stretch
        count = self._chat_layout.count()
        self._chat_layout.insertWidget(count - 1, bubble)
        # Scroll to bottom
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _on_status(self, msg: str):
        self._status_bar.set_message(msg)

    def _on_state_change(self, state: str):
        self._arc.set_state(state)
        self._status_bar.set_state(state)

        labels = {
            "idle":       ("IDLE",       C_ACCENT_DIM),
            "listening":  ("LISTENING",  C_ACCENT),
            "processing": ("THINKING",   C_GOLD),
            "speaking":   ("SPEAKING",   C_GREEN),
            "sleeping":   ("DORMANT",    C_TEXT_DIM),
        }
        text, color = labels.get(state, ("IDLE", C_ACCENT_DIM))
        self._arc_label.setText(text)
        self._arc_label.setStyleSheet(f"color: {color};")
        self._header_state.setText(text)
        self._header_state.setStyleSheet(f"color: {color};")

        active = state in ("listening", "processing")
        color_map = {"speaking": C_GREEN, "processing": C_GOLD, "listening": C_ACCENT}
        self._waveform.set_active(active, color_map.get(state, C_ACCENT))

    def _show_banner(self, text: str):
        self._banner.setText(text)
        anim = QPropertyAnimation(self._banner, b"maximumHeight")
        anim.setDuration(300)
        anim.setStartValue(0)
        anim.setEndValue(36)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        self._banner_anim = anim
        QTimer.singleShot(4000, self._hide_banner)

    def _hide_banner(self):
        anim = QPropertyAnimation(self._banner, b"maximumHeight")
        anim.setDuration(300)
        anim.setStartValue(36)
        anim.setEndValue(0)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        anim.start()
        self._banner_anim2 = anim

    def _scroll_to_bottom(self):
        vsb = self._scroll.verticalScrollBar()
        vsb.setValue(vsb.maximum())

    def _on_text_submit(self):
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._add_message_ui(text, "user")
        self._on_state_change("processing")
        threading.Thread(
            target=self._worker.process,
            args=(text,),
            daemon=True,
        ).start()

    def _toggle_mic(self):
        if self._listener:
            from src.core.listener import ListeningState
            if self._listener.state == ListeningState.SLEEPING:
                self._listener.set_waiting()
                self._on_state_change("idle")
            else:
                self._listener.set_sleeping()
                self._on_state_change("sleeping")

    def _do_screenshot(self):
        threading.Thread(
            target=lambda: self._worker.process("take a screenshot"),
            daemon=True,
        ).start()

    def _do_sysinfo(self):
        threading.Thread(
            target=lambda: self._worker.process("give me a system status report"),
            daemon=True,
        ).start()

    def _clear_chat(self):
        while self._chat_layout.count() > 1:
            item = self._chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _stop_speaking(self):
        from src.core.tts import stop_speaking
        stop_speaking()
        self._on_state_change("idle")

    # ── Window events ─────────────────────────────────────────────────────────

    def closeEvent(self, event):
        """Minimise to tray instead of quit."""
        event.ignore()
        self.hide()
        self._tray.showMessage(
            "J.A.R.V.I.S.",
            "Still running in the background, " + self.cfg.user_name + ".",
            QSystemTrayIcon.MessageIcon.Information,
            2000,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# Entry point
# ═══════════════════════════════════════════════════════════════════════════════

def launch_app(engine, config):
    """Launch the JARVIS desktop application."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("J.A.R.V.I.S.")
    app.setOrganizationName("Stark Industries")
    app.setQuitOnLastWindowClosed(False)

    window = JarvisWindow(engine, config)
    window.show()

    # Boot greeting
    from src.core.tts import speak_blocking
    from src.core.system_prompt import build_greeting
    QTimer.singleShot(
        800,
        lambda: threading.Thread(
            target=speak_blocking,
            args=(build_greeting(config.user_name) + " All systems online.",),
            daemon=True,
        ).start()
    )

    sys.exit(app.exec())
