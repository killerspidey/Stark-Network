"""
J.A.R.V.I.S. Debug Logging
"""
from __future__ import annotations
import os
import sys
from datetime import datetime
from typing import Optional

_DEBUG = os.getenv("DEBUG_MODE", "false").lower() == "true"


def debug_log(msg: str, module: str = "jarvis") -> None:
    if _DEBUG:
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        print(f"  [{ts}] [{module.upper()}] {msg}", file=sys.stderr, flush=True)


def info_log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"  [{ts}] {msg}", flush=True)
