"""
U.L.T.R.O.N. Security + Automation Tools
Roadmap: Task runner, browser automation, OS actions,
         log monitoring, anomaly detection, permission gating.

Tools:
  run_script(code, lang)        — Execute Python/shell scripts safely
  run_shell(command)            — Run OS commands with safety gating
  browser_action(action, url)   — Playwright browser automation
  monitor_logs(path, pattern)   — Scan log files for anomalies
  scan_ports(host, ports)       — Network port scanner (nmap-style)
  check_permissions(resource)   — Audit file/process permissions
  list_processes()              — Running process list with CPU/RAM
  kill_process(name_or_pid)     — Terminate a process
  watch_file(path)              — Monitor file for changes
  schedule_task(command, time)  — Cron-style task scheduler
  compose_report(topic)         — AI structured report
  analyse(data, question)       — AI data analysis
"""
from __future__ import annotations
import os
import sys
import json
import subprocess
import platform
import time
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional
from ..llm import call_llm, call_fast

_PLATFORM  = platform.system().lower()
_DATA_DIR  = Path.home() / ".ultron"
_LOG_FILE  = _DATA_DIR / "activity.log"
_SCHED_FILE = _DATA_DIR / "scheduled_tasks.json"

# ── Safety gate ────────────────────────────────────────────────────────────────
_BLOCKED_COMMANDS = {
    "rm -rf /", "rm -rf /*", ":(){ :|:& };:", "mkfs", "dd if=/dev/zero",
    "format c:", "del /f /s /q c:\\", "shutdown", "reboot", "halt",
}

_BLOCKED_PATTERNS = [
    r"rm\s+-rf\s+/\b", r"mkfs\.", r"dd\s+if=/dev/zero",
    r">\s*/dev/sd", r"chmod\s+777\s+/",
]


def _is_safe_command(cmd: str) -> tuple[bool, str]:
    cmd_lower = cmd.lower().strip()
    for blocked in _BLOCKED_COMMANDS:
        if blocked in cmd_lower:
            return False, f"Command blocked: matches '{blocked}'"
    for pattern in _BLOCKED_PATTERNS:
        if re.search(pattern, cmd_lower):
            return False, f"Command blocked: matches safety pattern"
    return True, ""


def _log_action(action: str, result: str = ""):
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(_LOG_FILE, "a") as f:
        f.write(f"[{ts}] {action}\n")
        if result:
            f.write(f"  → {result[:200]}\n")


def register(mcp):

    # ── Task Runner ────────────────────────────────────────────────────────────

    @mcp.tool()
    def run_shell(command: str, timeout: float = 15.0) -> str:
        """
        Execute a shell command on the host system.
        Safety-gated: destructive commands are blocked.
        Use for automation tasks, file operations, system queries.

        Args:
            command: Shell command to execute
            timeout: Max execution time in seconds (default 15)
        """
        safe, reason = _is_safe_command(command)
        if not safe:
            return f"Blocked: {reason}"

        try:
            result = subprocess.run(
                command, shell=True, capture_output=True,
                text=True, timeout=timeout,
            )
            output = (result.stdout + result.stderr).strip()
            if len(output) > 2000:
                output = output[:2000] + "\n...[truncated]"
            _log_action(f"run_shell: {command[:80]}", output[:100])
            return output if output else f"Command completed (exit code {result.returncode})."
        except subprocess.TimeoutExpired:
            return f"Command timed out after {timeout:.0f}s."
        except Exception as e:
            return f"Command failed: {e}"

    @mcp.tool()
    def run_script(code: str, language: str = "python") -> str:
        """
        Execute a Python or shell script and return the output.
        Use for automation tasks that require custom logic.

        Args:
            code:     Script content to execute
            language: python | bash | powershell (default python)
        """
        import tempfile

        lang = language.lower().strip()

        # Safety: block obvious destructive patterns in scripts too
        safe, reason = _is_safe_command(code)
        if not safe:
            return f"Script blocked: {reason}"

        try:
            if lang == "python":
                with tempfile.NamedTemporaryFile(
                    suffix=".py", mode="w", delete=False
                ) as f:
                    f.write(code)
                    tmp = f.name
                result = subprocess.run(
                    [sys.executable, tmp],
                    capture_output=True, text=True, timeout=30,
                )
                os.unlink(tmp)
            elif lang in ("bash", "sh"):
                with tempfile.NamedTemporaryFile(
                    suffix=".sh", mode="w", delete=False
                ) as f:
                    f.write(code)
                    tmp = f.name
                os.chmod(tmp, 0o755)
                result = subprocess.run(
                    ["bash", tmp],
                    capture_output=True, text=True, timeout=30,
                )
                os.unlink(tmp)
            elif lang == "powershell":
                result = subprocess.run(
                    ["powershell", "-Command", code],
                    capture_output=True, text=True, timeout=30,
                )
            else:
                return f"Unsupported language: '{language}'. Use python, bash, or powershell."

            output = (result.stdout + result.stderr).strip()
            if len(output) > 2000:
                output = output[:2000] + "\n...[truncated]"
            _log_action(f"run_script ({lang})", output[:100])
            return output if output else f"Script completed (exit code {result.returncode})."
        except subprocess.TimeoutExpired:
            return "Script timed out after 30s."
        except Exception as e:
            return f"Script execution failed: {e}"

    # ── Browser Automation ─────────────────────────────────────────────────────

    @mcp.tool()
    async def browser_action(action: str, url: str = "",
                             selector: str = "", text: str = "") -> str:
        """
        Perform browser automation using Playwright.
        Requires: pip install playwright && playwright install chromium

        Actions: open | click | type | screenshot | get_text | scroll | close

        Args:
            action:   Action to perform
            url:      URL to navigate to (for 'open')
            selector: CSS selector for element (for click/type/get_text)
            text:     Text to type (for 'type' action)
        """
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return (
                "Playwright not installed. Run:\n"
                "pip install playwright && playwright install chromium"
            )

        action = action.lower().strip()

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page    = await browser.new_page()

                if action == "open":
                    if not url:
                        return "URL required for 'open' action."
                    await page.goto(url, timeout=15000)
                    title = await page.title()
                    await browser.close()
                    return f"Opened: {url} — Title: '{title}'"

                elif action == "screenshot":
                    if url:
                        await page.goto(url, timeout=15000)
                    import tempfile
                    tmp = tempfile.mktemp(suffix=".png")
                    await page.screenshot(path=tmp, full_page=True)
                    await browser.close()
                    return f"Screenshot saved to: {tmp}"

                elif action == "get_text":
                    if url:
                        await page.goto(url, timeout=15000)
                    if selector:
                        el = await page.query_selector(selector)
                        content = await el.inner_text() if el else "Element not found."
                    else:
                        content = await page.inner_text("body")
                    await browser.close()
                    return content[:3000]

                elif action == "click":
                    if not selector:
                        return "Selector required for 'click' action."
                    if url:
                        await page.goto(url, timeout=15000)
                    await page.click(selector)
                    await browser.close()
                    return f"Clicked: {selector}"

                elif action == "type":
                    if not selector or not text:
                        return "Both selector and text required for 'type' action."
                    if url:
                        await page.goto(url, timeout=15000)
                    await page.fill(selector, text)
                    await browser.close()
                    return f"Typed '{text[:30]}' into {selector}."

                elif action == "scroll":
                    if url:
                        await page.goto(url, timeout=15000)
                    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    await browser.close()
                    return "Scrolled to bottom of page."

                else:
                    await browser.close()
                    return f"Unknown action: '{action}'. Use: open|click|type|screenshot|get_text|scroll"

        except Exception as e:
            return f"Browser action failed: {e}"

    # ── Process Management ─────────────────────────────────────────────────────

    @mcp.tool()
    def list_processes(sort_by: str = "cpu") -> str:
        """
        List running processes with CPU and memory usage.
        Use for system monitoring or finding resource hogs.

        Args:
            sort_by: cpu | memory | name (default cpu)
        """
        try:
            import psutil
            procs = []
            for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
                try:
                    procs.append(p.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            # Second pass for accurate CPU
            time.sleep(0.3)
            for p in procs:
                try:
                    proc = psutil.Process(p["pid"])
                    p["cpu_percent"] = proc.cpu_percent(interval=None)
                except Exception:
                    pass

            key = {"cpu": "cpu_percent", "memory": "memory_percent", "name": "name"}.get(sort_by, "cpu_percent")
            procs = sorted(procs, key=lambda x: x.get(key, 0), reverse=(sort_by != "name"))

            lines = [f"{'PID':>7}  {'CPU%':>6}  {'MEM%':>6}  NAME"]
            lines.append("-" * 40)
            for p in procs[:20]:
                lines.append(
                    f"{p.get('pid',0):>7}  "
                    f"{p.get('cpu_percent',0):>5.1f}%  "
                    f"{p.get('memory_percent',0):>5.1f}%  "
                    f"{(p.get('name','') or '')[:30]}"
                )
            return "\n".join(lines)
        except ImportError:
            return "psutil not installed. Run: pip install psutil"

    @mcp.tool()
    def kill_process(name_or_pid: str) -> str:
        """
        Terminate a running process by name or PID.
        Safety-gated: system-critical processes are protected.

        Args:
            name_or_pid: Process name (e.g. 'chrome') or PID (e.g. '1234')
        """
        PROTECTED = {
            "system", "svchost", "csrss", "winlogon", "wininit",
            "lsass", "services", "smss", "init", "systemd",
            "kernel", "launchd",
        }
        try:
            import psutil
            killed = []

            # Try as PID first
            try:
                pid  = int(name_or_pid)
                proc = psutil.Process(pid)
                name = (proc.name() or "").lower()
                if name in PROTECTED:
                    return f"Cannot terminate '{name}' — system-critical process."
                proc.terminate()
                killed.append(f"PID {pid} ({name})")
            except ValueError:
                # It's a name
                name_lower = name_or_pid.lower()
                if name_lower in PROTECTED:
                    return f"Cannot terminate '{name_or_pid}' — system-critical process."
                for proc in psutil.process_iter(["pid", "name"]):
                    pname = (proc.info.get("name") or "").lower()
                    if name_lower in pname:
                        try:
                            proc.terminate()
                            killed.append(f"PID {proc.pid} ({pname})")
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass

            _log_action(f"kill_process: {name_or_pid}", str(killed))
            return f"Terminated: {', '.join(killed)}" if killed else f"No process found: '{name_or_pid}'"
        except ImportError:
            return "psutil not installed. Run: pip install psutil"

    # ── Log Monitoring ─────────────────────────────────────────────────────────

    @mcp.tool()
    def monitor_logs(
        path:    str,
        pattern: str = "",
        lines:   int = 50,
    ) -> str:
        """
        Scan a log file for anomalies, errors, and security events.
        AI-analyses the content for suspicious patterns if no specific pattern given.

        Args:
            path:    Path to log file
            pattern: Regex or keyword to filter lines (optional)
            lines:   Number of recent lines to analyse (default 50)
        """
        try:
            log_path = Path(os.path.expanduser(path))
            if not log_path.exists():
                return f"Log file not found: {path}"
            if not log_path.is_file():
                return f"Path is not a file: {path}"

            # Read last N lines
            with open(log_path, "r", errors="replace") as f:
                all_lines = f.readlines()

            recent = all_lines[-lines:] if len(all_lines) > lines else all_lines

            if pattern:
                import re as _re
                try:
                    filtered = [l for l in recent if _re.search(pattern, l, _re.IGNORECASE)]
                except _re.error:
                    filtered = [l for l in recent if pattern.lower() in l.lower()]
                if not filtered:
                    return f"No lines matching '{pattern}' in last {lines} lines of {path}."
                content = "".join(filtered)
            else:
                content = "".join(recent)

            if len(content) > 4000:
                content = content[:4000] + "\n...[truncated]"

            if not pattern:
                # AI anomaly detection
                system = (
                    "You are U.L.T.R.O.N., a security monitoring system. "
                    "Analyse these log lines for: errors, warnings, security events, "
                    "anomalies, failed auth, unusual patterns. "
                    "Report: severity (CRITICAL/HIGH/MEDIUM/LOW/NORMAL), "
                    "what you found, and recommended action. "
                    "Be specific — cite actual log lines."
                )
                analysis = call_llm(system, f"Log file: {path}\n\n{content}",
                                    temperature=0.1, max_tokens=500)
                return analysis or content
            return content

        except PermissionError:
            return f"Permission denied reading: {path}"
        except Exception as e:
            return f"Log monitoring failed: {e}"

    # ── Port Scanner ───────────────────────────────────────────────────────────

    @mcp.tool()
    async def scan_ports(host: str, ports: str = "80,443,22,21,25,3306,5432,6379,8080,8443") -> str:
        """
        Scan a host for open ports using async TCP connection attempts.
        No nmap required — pure Python async scanning.

        Args:
            host:  Hostname or IP to scan
            ports: Comma-separated ports or range e.g. '80,443,22' or '1-1024'
        """
        import asyncio

        # Parse ports
        port_list = []
        for part in ports.split(","):
            part = part.strip()
            if "-" in part:
                try:
                    start, end = part.split("-")
                    port_list.extend(range(int(start), int(end) + 1))
                except ValueError:
                    pass
            else:
                try:
                    port_list.append(int(part))
                except ValueError:
                    pass

        if len(port_list) > 500:
            return "Scan limited to 500 ports maximum per call."

        open_ports = []

        async def check_port(port: int):
            try:
                conn = asyncio.open_connection(host, port)
                reader, writer = await asyncio.wait_for(conn, timeout=1.5)
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass
                open_ports.append(port)
            except Exception:
                pass

        await asyncio.gather(*[check_port(p) for p in port_list])

        _log_action(f"scan_ports: {host} ports={ports}", f"open={sorted(open_ports)}")

        if not open_ports:
            return f"No open ports found on {host} (scanned {len(port_list)} ports)."

        # Known service map
        SERVICES = {
            21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
            80: "HTTP", 110: "POP3", 143: "IMAP", 443: "HTTPS",
            445: "SMB", 3306: "MySQL", 3389: "RDP", 5432: "PostgreSQL",
            6379: "Redis", 8080: "HTTP-Alt", 8443: "HTTPS-Alt",
            27017: "MongoDB", 9200: "Elasticsearch",
        }
        lines = [f"Open ports on {host} ({len(open_ports)}/{len(port_list)} scanned):\n"]
        for p in sorted(open_ports):
            svc = SERVICES.get(p, "unknown")
            lines.append(f"  {p:>5}/tcp  {svc}")

        return "\n".join(lines)

    # ── Permission Audit ───────────────────────────────────────────────────────

    @mcp.tool()
    def check_permissions(path: str) -> str:
        """
        Audit permissions on a file or directory.
        Flags world-writable, SUID, or overly permissive settings.

        Args:
            path: File or directory path to check
        """
        try:
            import stat
            target = Path(os.path.expanduser(path))
            if not target.exists():
                return f"Path not found: {path}"

            st   = target.stat()
            mode = stat.filemode(st.st_mode)
            size = st.st_size
            uid  = st.st_uid
            gid  = st.st_gid

            issues = []
            # World-writable
            if st.st_mode & stat.S_IWOTH:
                issues.append("⚠️  WORLD-WRITABLE — any user can modify this")
            # World-readable (on sensitive files)
            if st.st_mode & stat.S_IROTH:
                name = target.name.lower()
                if any(kw in name for kw in [".env", "secret", "password", "key", "token", "credential"]):
                    issues.append("⚠️  WORLD-READABLE — sensitive file exposed to all users")
            # SUID bit (Linux/macOS)
            if _PLATFORM != "windows" and st.st_mode & stat.S_ISUID:
                issues.append("⚠️  SUID bit set — runs as file owner, potential privilege escalation")
            # SGID bit
            if _PLATFORM != "windows" and st.st_mode & stat.S_ISGID:
                issues.append("⚠️  SGID bit set")

            result = (
                f"Path: {target}\n"
                f"Permissions: {mode}\n"
                f"Size: {size} bytes\n"
                f"UID/GID: {uid}/{gid}\n"
            )
            if issues:
                result += "\nSecurity Issues:\n" + "\n".join(issues)
            else:
                result += "\nNo permission issues detected."

            return result
        except PermissionError:
            return f"Permission denied inspecting: {path}"
        except Exception as e:
            return f"Permission check failed: {e}"

    # ── Task Scheduler ─────────────────────────────────────────────────────────

    @mcp.tool()
    def schedule_task(command: str, run_at: str, label: str = "") -> str:
        """
        Schedule a shell command to run at a specific time using APScheduler.
        One-time execution at the specified time.

        Args:
            command: Shell command to execute
            run_at:  Time to run — HH:MM (today) or ISO format YYYY-MM-DDTHH:MM
            label:   Optional name for this task
        """
        safe, reason = _is_safe_command(command)
        if not safe:
            return f"Task blocked: {reason}"

        try:
            from apscheduler.schedulers.background import BackgroundScheduler
        except ImportError:
            return "APScheduler not installed. Run: pip install apscheduler"

        try:
            from datetime import datetime as dt
            now = dt.now()
            if "T" in run_at or "-" in run_at:
                run_time = dt.fromisoformat(run_at)
            else:
                h, m = run_at.split(":")
                run_time = now.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
                if run_time <= now:
                    from datetime import timedelta
                    run_time += timedelta(days=1)
        except ValueError as e:
            return f"Invalid time format '{run_at}': {e}. Use HH:MM or YYYY-MM-DDTHH:MM."

        # Save to schedule file
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        tasks = {}
        if _SCHED_FILE.exists():
            try:
                tasks = json.loads(_SCHED_FILE.read_text())
            except Exception:
                pass

        task_id = f"task_{int(time.time())}"
        tasks[task_id] = {
            "command": command,
            "run_at":  run_time.isoformat(),
            "label":   label or command[:40],
            "created": datetime.now().isoformat(),
        }
        _SCHED_FILE.write_text(json.dumps(tasks, indent=2))

        def _exec():
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
            _log_action(f"scheduled_task [{label or command[:40]}]",
                        (result.stdout + result.stderr)[:200])

        # Schedule it
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(_exec, "date", run_date=run_time, id=task_id)
        _scheduler.start()

        lbl = f" '{label}'" if label else ""
        return f"Task{lbl} scheduled for {run_time.strftime('%Y-%m-%d %H:%M')}: {command[:60]}"

    @mcp.tool()
    def list_scheduled_tasks() -> str:
        """List all scheduled tasks saved by U.L.T.R.O.N."""
        if not _SCHED_FILE.exists():
            return "No scheduled tasks."
        try:
            tasks = json.loads(_SCHED_FILE.read_text())
            if not tasks:
                return "No scheduled tasks."
            lines = [f"{'ID':>16}  {'RUN AT':>19}  LABEL"]
            lines.append("-" * 60)
            for tid, t in tasks.items():
                lines.append(f"{tid:>16}  {t.get('run_at','?')[:19]}  {t.get('label','?')[:30]}")
            return "\n".join(lines)
        except Exception as e:
            return f"Could not read tasks: {e}"

    # ── Intelligence ───────────────────────────────────────────────────────────

    @mcp.tool()
    def compose_report(topic: str, sections: str = "") -> str:
        """
        Generate a structured multi-section intelligence report.

        Args:
            topic:    Report subject
            sections: Comma-separated section names (optional)
        """
        sec_list = (
            [s.strip() for s in sections.split(",") if s.strip()]
            if sections else
            ["Executive Summary", "Key Findings", "Risk Assessment", "Recommendations"]
        )
        system = (
            "You are U.L.T.R.O.N., a security and automation intelligence system. "
            "Generate a concise, factual report. "
            "Each section: 2-4 sentences. Professional tone. No padding."
        )
        prompt = (
            f"Write a structured report on: {topic}\n"
            f"Sections: {', '.join(sec_list)}\n"
            f"Date: {datetime.now().strftime('%B %d, %Y')}"
        )
        return call_llm(system, prompt, temperature=0.2, max_tokens=700) or \
               "Report generation failed. Check GROQ_API_KEY."

    @mcp.tool()
    def analyse(data: str, question: str = "") -> str:
        """
        AI analysis of any data, logs, or text.
        Identifies patterns, anomalies, and recommended actions.

        Args:
            data:     Content to analyse
            question: Specific question to answer (optional)
        """
        if len(data) > 6000:
            data = data[:6000] + "\n...[truncated]"
        focus  = f"\nFocus on: {question}" if question else ""
        system = (
            "You are U.L.T.R.O.N., a security and automation analyst. "
            "Analyse the data. State: key patterns, anomalies, security implications, "
            "recommended actions. 3-5 sentences. No padding."
        )
        return call_llm(system, f"Data:\n{data}{focus}", temperature=0.2, max_tokens=400) or \
               "Analysis failed. Check GROQ_API_KEY."
