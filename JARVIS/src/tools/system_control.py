"""
J.A.R.V.I.S. System Control Tools
OS-level operations: launch apps, control windows, take screenshots,
run commands, get system info. Cross-platform (Windows primary).
"""

from __future__ import annotations
import os
import sys
import subprocess
import platform
import shutil
import time
from typing import Optional, Dict, Any, List
from ..core.debug import debug_log

_PLATFORM = platform.system().lower()  # "windows", "linux", "darwin"


# ── App Launch ────────────────────────────────────────────────────────────────

# Common app aliases → actual executable names / paths
APP_ALIASES: Dict[str, List[str]] = {
    # Browsers
    "chrome": ["chrome", "google-chrome", "google chrome"],
    "firefox": ["firefox"],
    "edge": ["msedge", "microsoft edge"],
    "brave": ["brave", "brave-browser"],

    # Editors / Dev
    "vscode": ["code", "visual studio code"],
    "vs code": ["code"],
    "notepad": ["notepad"],
    "notepad++": ["notepad++"],
    "pycharm": ["pycharm", "pycharm64"],

    # Games / Platforms
    "steam": ["steam"],
    "epic games": ["epicgameslauncher", "epic games launcher"],
    "minecraft": ["minecraft launcher", "minecraft"],
    "discord": ["discord"],

    # System
    "task manager": ["taskmgr"],
    "calculator": ["calc", "gnome-calculator", "calculator"],
    "file manager": ["explorer", "nautilus", "finder"],
    "explorer": ["explorer"],
    "terminal": ["cmd", "powershell", "bash", "gnome-terminal", "terminal"],
    "cmd": ["cmd"],
    "powershell": ["powershell"],

    # Media
    "spotify": ["spotify"],
    "vlc": ["vlc"],

    # Office
    "word": ["winword"],
    "excel": ["excel"],
    "powerpoint": ["powerpnt"],
}


def open_app(name: str) -> str:
    """Launch an application by name. Returns status message."""
    name_lower = name.lower().strip()
    debug_log(f"open_app: '{name}'", "system")

    # Check alias map
    candidates = APP_ALIASES.get(name_lower, [name_lower, name])

    if _PLATFORM == "windows":
        # Windows: try each candidate with subprocess
        for candidate in candidates:
            try:
                subprocess.Popen(
                    candidate,
                    shell=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return f"Launching {name}."
            except Exception:
                pass

        # Try Start menu search via PowerShell
        try:
            ps_cmd = f'Start-Process "{name}"'
            subprocess.Popen(
                ["powershell", "-Command", ps_cmd],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return f"Launching {name}."
        except Exception:
            pass

    elif _PLATFORM == "linux":
        for candidate in candidates:
            if shutil.which(candidate):
                try:
                    subprocess.Popen(
                        [candidate],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    return f"Launching {name}."
                except Exception:
                    pass
        # xdg-open as last resort
        try:
            subprocess.Popen(
                ["xdg-open", name_lower],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return f"Attempting to open {name}."
        except Exception:
            pass

    elif _PLATFORM == "darwin":
        # macOS: use open command
        try:
            subprocess.Popen(
                ["open", "-a", name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return f"Launching {name}."
        except Exception:
            pass

    return f"I couldn't find an application named '{name}'. It may not be installed or accessible."


def close_app(name: str) -> str:
    """Close a running application by name."""
    import psutil
    name_lower = name.lower().strip()
    killed = []

    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            pname = (proc.info.get("name") or "").lower()
            pexe = (proc.info.get("exe") or "").lower()
            if name_lower in pname or name_lower in pexe:
                proc.terminate()
                killed.append(pname)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    if killed:
        return f"Closed: {', '.join(set(killed))}."
    return f"No running process found matching '{name}'."


def list_running_apps() -> str:
    """List notable running applications."""
    import psutil
    skip = {"system idle process", "system", "registry", "smss.exe", "csrss.exe",
            "wininit.exe", "services.exe", "lsass.exe", "svchost.exe", "dwm.exe",
            "conhost.exe", "fontdrvhost.exe", "spoolsv.exe"}
    seen = set()
    apps = []
    for proc in psutil.process_iter(["name", "status"]):
        try:
            name = (proc.info.get("name") or "").strip()
            if name and name.lower() not in skip and proc.info.get("status") == "running":
                if name not in seen:
                    apps.append(name)
                    seen.add(name)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    apps = sorted(apps)[:20]
    return "Running: " + ", ".join(apps) if apps else "Could not enumerate running applications."


# ── System Info ───────────────────────────────────────────────────────────────

def get_system_info() -> str:
    """Return CPU, RAM, disk usage summary."""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("/")

        ram_used = ram.used / (1024 ** 3)
        ram_total = ram.total / (1024 ** 3)
        disk_used = disk.used / (1024 ** 3)
        disk_total = disk.total / (1024 ** 3)

        return (
            f"System status: CPU at {cpu:.0f}%, "
            f"RAM {ram_used:.1f} of {ram_total:.1f} GB used ({ram.percent:.0f}%), "
            f"Disk {disk_used:.0f} of {disk_total:.0f} GB used ({disk.percent:.0f}%)."
        )
    except Exception as e:
        return f"Could not retrieve system info: {e}"


def get_battery_status() -> str:
    """Return battery percentage and charging status."""
    try:
        import psutil
        batt = psutil.sensors_battery()
        if batt is None:
            return "No battery detected — running on AC power."
        status = "charging" if batt.power_plugged else "discharging"
        mins = int(batt.secsleft / 60) if batt.secsleft and batt.secsleft > 0 else None
        time_str = f", {mins} minutes remaining" if mins else ""
        return f"Battery at {batt.percent:.0f}%, {status}{time_str}."
    except Exception as e:
        return f"Battery status unavailable: {e}"


# ── Screenshot / Screen ───────────────────────────────────────────────────────

def take_screenshot(save_path: Optional[str] = None) -> str:
    """Take a screenshot. Returns path or status."""
    try:
        import mss
        import mss.tools
        from datetime import datetime

        if save_path is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = os.path.join(
                os.path.expanduser("~"), "Pictures", f"jarvis_screenshot_{ts}.png"
            )
            os.makedirs(os.path.dirname(save_path), exist_ok=True)

        with mss.mss() as sct:
            monitor = sct.monitors[0]
            img = sct.grab(monitor)
            mss.tools.to_png(img.rgb, img.size, output=save_path)

        return f"Screenshot saved to {save_path}."
    except Exception as e:
        debug_log(f"Screenshot failed: {e}", "system")
        return f"Screenshot failed: {e}"


def get_screen_text() -> str:
    """Take a screenshot and OCR it."""
    try:
        import mss
        import mss.tools
        from PIL import Image
        import pytesseract
        import tempfile
        import io

        with mss.mss() as sct:
            monitor = sct.monitors[1]  # Primary monitor
            img = sct.grab(monitor)
            # Convert to PIL
            pil_img = Image.frombytes("RGB", img.size, img.rgb)

        text = pytesseract.image_to_string(pil_img)
        clean = text.strip()
        if len(clean) > 500:
            clean = clean[:500] + "..."
        return clean if clean else "No readable text found on screen."
    except ImportError:
        return "OCR not available. Install pytesseract and tesseract."
    except Exception as e:
        return f"Screen capture failed: {e}"


# ── Keyboard / Input ──────────────────────────────────────────────────────────

def type_text(text: str) -> str:
    """Type text at current cursor position."""
    try:
        import pyautogui
        pyautogui.typewrite(text, interval=0.02)
        return f"Typed: {text[:50]}{'...' if len(text) > 50 else ''}"
    except Exception as e:
        return f"Could not type text: {e}"


def press_key(key: str) -> str:
    """Press a keyboard key or combination (e.g. 'ctrl+c', 'enter', 'f5')."""
    try:
        import pyautogui
        if "+" in key:
            keys = [k.strip() for k in key.split("+")]
            pyautogui.hotkey(*keys)
        else:
            pyautogui.press(key)
        return f"Pressed: {key}"
    except Exception as e:
        return f"Could not press key '{key}': {e}"


def open_url(url: str) -> str:
    """Open a URL in the default browser."""
    import webbrowser
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    try:
        webbrowser.open(url)
        return f"Opened {url} in browser."
    except Exception as e:
        return f"Could not open URL: {e}"


# ── File Operations ───────────────────────────────────────────────────────────

def read_file(path: str) -> str:
    """Read a file safely (home directory only)."""
    home = os.path.expanduser("~")
    resolved = os.path.realpath(os.path.expanduser(path))
    if not resolved.startswith(home):
        return "Access denied: only files in your home directory can be read."
    try:
        with open(resolved, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        if len(content) > 2000:
            content = content[:2000] + "\n...[truncated]"
        return content
    except FileNotFoundError:
        return f"File not found: {path}"
    except Exception as e:
        return f"Could not read file: {e}"


def write_file(path: str, content: str) -> str:
    """Write content to a file (home directory only)."""
    home = os.path.expanduser("~")
    resolved = os.path.realpath(os.path.expanduser(path))
    if not resolved.startswith(home):
        return "Access denied: only files in your home directory can be written."
    try:
        os.makedirs(os.path.dirname(resolved), exist_ok=True)
        with open(resolved, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Written to {path}."
    except Exception as e:
        return f"Could not write file: {e}"


def list_directory(path: str = "~") -> str:
    """List directory contents."""
    home = os.path.expanduser("~")
    resolved = os.path.realpath(os.path.expanduser(path))
    if not resolved.startswith(home):
        return "Access denied: only home directory subtree is accessible."
    try:
        entries = os.listdir(resolved)
        dirs = [e + "/" for e in entries if os.path.isdir(os.path.join(resolved, e))]
        files = [e for e in entries if os.path.isfile(os.path.join(resolved, e))]
        result = []
        if dirs:
            result.append("Folders: " + ", ".join(sorted(dirs)[:20]))
        if files:
            result.append("Files: " + ", ".join(sorted(files)[:20]))
        return "\n".join(result) if result else "Empty directory."
    except Exception as e:
        return f"Could not list directory: {e}"


# ── Terminal Command ──────────────────────────────────────────────────────────

_BLOCKED_COMMANDS = {
    "rm -rf", "rmdir /s", "format", "del /f", "shutdown",
    "reboot", "halt", "poweroff", "dd if=", ":(){:", "mkfs"
}


def run_command(cmd: str, timeout: float = 10.0) -> str:
    """Run a terminal command with safety checks."""
    cmd_lower = cmd.lower()
    for blocked in _BLOCKED_COMMANDS:
        if blocked in cmd_lower:
            return f"That command is restricted for safety."

    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (result.stdout + result.stderr).strip()
        if len(output) > 1000:
            output = output[:1000] + "\n...[truncated]"
        return output if output else f"Command executed (exit code {result.returncode})."
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout:.0f} seconds."
    except Exception as e:
        return f"Command failed: {e}"


# ── Weather ───────────────────────────────────────────────────────────────────

def get_weather(location: str = "auto") -> str:
    """Get current weather using wttr.in (no API key needed)."""
    try:
        import requests
        loc = location if location != "auto" else ""
        url = f"https://wttr.in/{loc}?format=3"
        r = requests.get(url, timeout=5, headers={"User-Agent": "curl/7.68.0"})
        if r.status_code == 200:
            return r.text.strip()
        return "Weather service unavailable."
    except Exception as e:
        return f"Could not get weather: {e}"
