"""
J.A.R.V.I.S. - Just A Rather Very Intelligent System
Main entry point. Validates config, initialises all subsystems, launches UI.

Usage:
    python main.py
    python main.py --no-voice      # Disable voice input
    python main.py --no-tts        # Disable voice output
    python main.py --debug         # Enable debug logging
"""

from __future__ import annotations
import sys
import os
import argparse
from pathlib import Path

# Ensure project root is on path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

# Parse args early (before Qt load)
parser = argparse.ArgumentParser(description="J.A.R.V.I.S.")
parser.add_argument("--no-voice", action="store_true", help="Disable voice input")
parser.add_argument("--no-tts",   action="store_true", help="Disable TTS output")
parser.add_argument("--debug",    action="store_true", help="Debug mode")
parser.add_argument("--text",     action="store_true", help="Text-only CLI mode")
args = parser.parse_args()

if args.debug:
    os.environ["DEBUG_MODE"] = "true"


def check_env():
    """Validate critical configuration before startup."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        import shutil
        example = ROOT / ".env.example"
        if example.exists():
            shutil.copy(example, env_file)
            print("\n  ⚠️  Created .env from .env.example")
            print("  ⚠️  Please add your GROQ_API_KEY to the .env file")
            print("  ⚠️  Get a free key at: https://console.groq.com\n")
        else:
            print("\n  ❌  No .env file found. Create one with GROQ_API_KEY set.\n")
        sys.exit(1)

    from src.core.config import get_config
    cfg = get_config()

    if not cfg.groq_api_key or cfg.groq_api_key == "your_groq_api_key_here":
        print("\n  ❌  GROQ_API_KEY is not set in your .env file.")
        print("  ⚙️  Get a free key at: https://console.groq.com")
        print("  ⚙️  Add it to your .env: GROQ_API_KEY=gsk_...\n")
        sys.exit(1)

    return cfg


def run_cli(engine, config):
    """Simple text-only CLI mode (no GUI, no voice)."""
    from src.core.system_prompt import build_greeting
    print(f"\n  {build_greeting(config.user_name)}")
    print("  All systems nominal. Text mode active.")
    print("  Type 'quit' or Ctrl+C to exit.\n")

    while True:
        try:
            query = input(f"  [{config.user_name}] ").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n  Shutting down. Goodbye, {config.user_name}.")
            break

        if not query:
            continue
        if query.lower() in ("quit", "exit", "bye"):
            print(f"\n  Goodbye, {config.user_name}.")
            break

        print("  [JARVIS thinking...]\n")
        response = engine.reply(query)
        if response:
            print(f"  [J.A.R.V.I.S.] {response}\n")
        else:
            print("  [J.A.R.V.I.S.] I'm having trouble connecting. Check your API key.\n")


def main():
    print("""
  ╔══════════════════════════════════════════════════════╗
  ║          J . A . R . V . I . S .                    ║
  ║      Just A Rather Very Intelligent System           ║
  ╚══════════════════════════════════════════════════════╝
    """)

    # ── 1. Validate config ──────────────────────────────────────
    print("  ⚙️  Loading configuration...")
    cfg = check_env()
    print(f"  ✓  Config loaded | User: {cfg.user_name} | Model: {cfg.groq_model}")

    # ── 2. Test Groq connection ─────────────────────────────────
    print("  ⚙️  Testing Groq API connection...")
    from src.core.llm import check_groq_connection
    if check_groq_connection():
        print("  ✓  Groq API connected")
    else:
        print("  ⚠️  Groq API unreachable — check key and network. Continuing anyway.")

    # ── 3. Initialise memory ────────────────────────────────────
    print("  ⚙️  Initialising memory system...")
    from src.utils.memory import Memory
    memory = Memory()
    print(f"  ✓  Memory DB at: {memory.db_path}")

    # ── 4. Build reply engine ───────────────────────────────────
    print("  ⚙️  Loading reply engine...")
    from src.core.engine import ReplyEngine
    engine = ReplyEngine(config=cfg, memory=memory)
    print("  ✓  Reply engine ready")

    # ── 5. Text / CLI mode ──────────────────────────────────────
    if args.text:
        run_cli(engine, cfg)
        return

    # ── 6. Desktop app ──────────────────────────────────────────
    print("  ⚙️  Launching desktop interface...")
    from src.ui.app import launch_app
    launch_app(engine, cfg)


if __name__ == "__main__":
    main()
