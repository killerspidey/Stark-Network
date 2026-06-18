"""
Stark Network — start_network.py
Single entry point for the entire agent network.

Usage:
  python start_network.py              # Start everything
  python start_network.py --no-ui      # MCP servers only (headless)
  python start_network.py --agents friday veronica  # Start specific agents

What it does:
  1. Validates .env (one file at network root)
  2. Starts FRIDAY, VERONICA, EDITH, ULTRON MCP servers as subprocesses
  3. Launches JARVIS desktop app (which connects to all of them)
  4. On Ctrl+C: gracefully stops all agents
"""
from __future__ import annotations
import sys
import os
import time
import signal
import argparse
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).parent

CYAN  = "\033[0;36m"
GREEN = "\033[0;32m"
RED   = "\033[0;31m"
GOLD  = "\033[0;33m"
DIM   = "\033[0;90m"
NC    = "\033[0m"


def banner():
    print(f"""
{CYAN}  ╔══════════════════════════════════════════════════════╗
  ║     S T A R K   A G E N T   N E T W O R K           ║
  ║                                                      ║
  ║   J.A.R.V.I.S.  ·  F.R.I.D.A.Y.  ·  V.E.R.O.N.I.C.A.  ║
  ║         E.D.I.T.H.  ·  U.L.T.R.O.N.                ║
  ╚══════════════════════════════════════════════════════╝{NC}
""")


def check_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        example = ROOT / ".env.example"
        if example.exists():
            import shutil
            shutil.copy(example, env_file)
            print(f"  {GOLD}[!] Created .env from .env.example{NC}")
            print(f"  {GOLD}[!] Add your GROQ_API_KEY before continuing{NC}\n")
        else:
            print(f"  {RED}[✗] No .env file found at {ROOT}{NC}")
            print(f"  {DIM}    Create .env with GROQ_API_KEY=gsk_...{NC}\n")
        sys.exit(1)

    from dotenv import load_dotenv
    load_dotenv(env_file)

    groq_key = os.getenv("GROQ_API_KEY", "")
    if not groq_key or groq_key == "your_groq_api_key_here":
        print(f"  {RED}[✗] GROQ_API_KEY not set in .env{NC}")
        print(f"  {DIM}    Get a free key at: https://console.groq.com{NC}\n")
        sys.exit(1)

    print(f"  {GREEN}[✓] Configuration loaded{NC}")
    return True


# Sub-agent definitions: name → (server script path, port)
SUB_AGENTS = {
    "friday":   (ROOT / "FRIDAY"   / "server.py", int(os.getenv("FRIDAY_PORT",   "8000"))),
    "veronica": (ROOT / "VERONICA" / "server.py", int(os.getenv("VERONICA_PORT", "8001"))),
    "edith":    (ROOT / "EDITH"    / "server.py", int(os.getenv("EDITH_PORT",    "8002"))),
    "ultron":   (ROOT / "ULTRON"   / "server.py", int(os.getenv("ULTRON_PORT",   "8003"))),
}

DISPLAY_NAMES = {
    "friday":   "F.R.I.D.A.Y.",
    "veronica": "V.E.R.O.N.I.C.A.",
    "edith":    "E.D.I.T.H.",
    "ultron":   "U.L.T.R.O.N.",
}

_processes: dict[str, subprocess.Popen] = {}


def start_agent(name: str, script: Path, port: int) -> bool:
    """Start a sub-agent MCP server subprocess."""
    if not script.exists():
        print(f"  {RED}[✗]{NC} {DISPLAY_NAMES[name]:<20} server.py not found at {script}")
        return False

    env = os.environ.copy()
    env["MCP_PORT"]   = str(port)
    env["MCP_HOST"]   = os.getenv("MCP_HOST", "127.0.0.1")
    env["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY", "")

    # Copy all relevant env vars
    for key in ("SERPER_API_KEY", "OPENWEATHER_API_KEY", "BRAVE_SEARCH_API_KEY",
                "SLACK_BOT_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
                "SHODAN_API_KEY", "FIRECRAWL_API_KEY", "VECTOR_DB_PATH",
                "GMAIL_TOKEN_FILE", "GMAIL_CREDENTIALS_FILE",
                "OUTLOOK_CLIENT_ID", "OUTLOOK_CLIENT_SECRET", "OUTLOOK_TOKEN_FILE"):
        val = os.getenv(key, "")
        if val:
            env[key] = val

    try:
        proc = subprocess.Popen(
            [sys.executable, str(script)],
            cwd=str(script.parent),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _processes[name] = proc

        # Wait up to 4 seconds for it to become responsive
        import urllib.request
        host = env["MCP_HOST"]
        for _ in range(20):
            time.sleep(0.2)
            try:
                urllib.request.urlopen(f"http://{host}:{port}/", timeout=0.3)
                return True
            except Exception:
                pass
            if proc.poll() is not None:
                return False  # Process died
        return True  # Optimistic — some servers don't expose /

    except Exception as e:
        print(f"  {RED}[✗]{NC} {DISPLAY_NAMES[name]}: {e}")
        return False


def start_agents(agent_names: list[str]):
    """Start selected sub-agents in parallel."""
    results = {}
    threads = []

    def _start(name):
        script, port = SUB_AGENTS[name]
        ok = start_agent(name, script, port)
        results[name] = ok
        _, port = SUB_AGENTS[name]
        mark  = f"{GREEN}[✓]{NC}" if ok else f"{RED}[✗]{NC}"
        state = "online" if ok else "failed"
        print(f"  {mark} {DISPLAY_NAMES[name]:<22} port {port}  {state}")

    for name in agent_names:
        if name not in SUB_AGENTS:
            print(f"  {RED}[✗] Unknown agent: {name}{NC}")
            continue
        t = threading.Thread(target=_start, args=(name,), daemon=True)
        t.start()
        threads.append(t)

    for t in threads:
        t.join(timeout=12)

    return results


def stop_all():
    """Gracefully terminate all sub-agent processes."""
    for name, proc in _processes.items():
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
        except Exception:
            pass
    _processes.clear()
    print(f"\n  {DIM}All sub-agents stopped.{NC}")


def start_jarvis(no_ui: bool = False):
    """Launch JARVIS desktop app (or CLI in headless mode)."""
    jarvis_main = ROOT / "JARVIS" / "main.py"
    if not jarvis_main.exists():
        print(f"  {RED}[✗] JARVIS main.py not found at {jarvis_main}{NC}")
        return None

    args = [sys.executable, str(jarvis_main)]
    if no_ui:
        args.append("--text")

    proc = subprocess.Popen(args, cwd=str(jarvis_main.parent))
    _processes["jarvis"] = proc
    return proc


def main():
    banner()

    parser = argparse.ArgumentParser(description="Stark Agent Network")
    parser.add_argument("--no-ui",    action="store_true", help="Headless mode — MCP servers only")
    parser.add_argument("--no-jarvis", action="store_true", help="Start sub-agents only")
    parser.add_argument("--agents",   nargs="+",
                        choices=list(SUB_AGENTS.keys()),
                        help="Start specific sub-agents only")
    args = parser.parse_args()

    # Validate config
    check_env()

    # Determine which agents to start
    agents_to_start = args.agents if args.agents else list(SUB_AGENTS.keys())

    # ── Start sub-agents ──────────────────────────────────────────────────────
    print(f"\n  {CYAN}Starting sub-agent network…{NC}\n")
    results = start_agents(agents_to_start)
    online  = sum(1 for v in results.values() if v)
    total   = len(results)
    print(f"\n  {CYAN}Network: {online}/{total} agents online{NC}")

    if online == 0 and not args.no_jarvis:
        print(f"  {GOLD}[!] No sub-agents online — JARVIS will run standalone{NC}")

    # ── Start JARVIS ──────────────────────────────────────────────────────────
    if not args.no_jarvis:
        print(f"\n  {CYAN}Launching J.A.R.V.I.S.…{NC}")
        jarvis_proc = start_jarvis(no_ui=args.no_ui)
        if jarvis_proc:
            print(f"  {GREEN}[✓]{NC} J.A.R.V.I.S.             desktop app  online\n")
        else:
            print(f"  {RED}[✗]{NC} J.A.R.V.I.S. failed to launch\n")
            stop_all()
            sys.exit(1)
    else:
        print(f"\n  {GOLD}[!] JARVIS skipped (--no-jarvis){NC}")
        jarvis_proc = None

    # ── Wait for shutdown ─────────────────────────────────────────────────────
    print(f"  {DIM}Press Ctrl+C to stop the network.{NC}\n")

    def _shutdown(sig, frame):
        print(f"\n  {GOLD}Shutting down Stark network…{NC}")
        stop_all()
        sys.exit(0)

    signal.signal(signal.SIGINT,  _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    # Keep alive — watch JARVIS process
    try:
        if jarvis_proc:
            jarvis_proc.wait()  # Block until JARVIS window closes
        else:
            while True:
                time.sleep(1)
                # Check if any agents died
                for name, proc in list(_processes.items()):
                    if proc.poll() is not None:
                        print(f"  {GOLD}[!] {DISPLAY_NAMES.get(name, name)} stopped unexpectedly{NC}")
    except KeyboardInterrupt:
        pass
    finally:
        stop_all()


if __name__ == "__main__":
    main()
