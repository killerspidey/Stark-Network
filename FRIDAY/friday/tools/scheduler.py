"""
F.R.I.D.A.Y. Scheduler Tool
Provides schedule_briefing / cancel_briefing / briefing_status MCP tools.
Runs APScheduler in-process (BackgroundScheduler).

Push delivery:
  - Telegram (TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID in .env)  — optional
  - Console log                                                 — always

Phase 3 push delivery from the roadmap.
"""

from __future__ import annotations
import asyncio
import logging
import os
import threading
from datetime import datetime
from typing import Optional

logger = logging.getLogger("friday.scheduler")

# ── Scheduler singleton ────────────────────────────────────────────────────────
_scheduler      = None
_scheduler_lock = threading.Lock()
_briefing_cb    = None       # callable(text: str) set by agent on startup


def _get_scheduler():
    global _scheduler
    with _scheduler_lock:
        if _scheduler is None:
            try:
                from apscheduler.schedulers.background import BackgroundScheduler
                _scheduler = BackgroundScheduler(timezone="local")
                _scheduler.start()
                logger.info("APScheduler started")
            except ImportError:
                logger.warning("APScheduler not installed — run: pip install apscheduler")
        return _scheduler


# ── Briefing generation ────────────────────────────────────────────────────────

async def _generate_morning_briefing() -> str:
    """Pull news + weather + markets and return a spoken briefing string."""
    import httpx
    import xml.etree.ElementTree as ET
    import re

    parts = []

    # News (BBC world RSS — most reliable)
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=8,
            headers={"User-Agent": "FRIDAY-AI/2.0"},
        ) as client:
            resp = await client.get("https://feeds.bbci.co.uk/news/world/rss.xml")
            if resp.status_code == 200:
                root  = ET.fromstring(resp.content)
                items = root.findall(".//item")[:4]
                titles = []
                for item in items:
                    t = (item.findtext("title") or "").strip()
                    if t:
                        titles.append(t)
                if titles:
                    parts.append("Top stories: " + ". ".join(titles[:3]) + ".")
    except Exception as e:
        logger.warning("Briefing news fetch failed: %s", e)

    # Weather
    try:
        async with httpx.AsyncClient(
            timeout=5,
            headers={"User-Agent": "curl/7.68.0"},
        ) as client:
            resp = await client.get("https://wttr.in/?format=3")
            if resp.status_code == 200:
                parts.append(f"Weather: {resp.text.strip()}.")
    except Exception:
        pass

    # Markets — sync in thread
    try:
        def _mkt():
            import yfinance as yf
            out = []
            for sym, label in [("^GSPC", "S&P 500"), ("BTC-USD", "Bitcoin")]:
                try:
                    fi    = yf.Ticker(sym).fast_info
                    price = getattr(fi, "last_price", None)
                    prev  = getattr(fi, "previous_close", None)
                    if price and prev:
                        pct = (price - prev) / prev * 100
                        out.append(f"{label} {'+' if pct >= 0 else ''}{pct:.1f}%")
                except Exception:
                    pass
            return ", ".join(out)

        loop = asyncio.new_event_loop()
        mkt  = await loop.run_in_executor(None, _mkt)
        if mkt:
            parts.append(f"Markets: {mkt}.")
    except Exception:
        pass

    if not parts:
        return "Morning briefing: all data feeds unresponsive right now, boss."

    now = datetime.now().strftime("%A, %B %d")
    return f"Good morning. It's {now}. " + " ".join(parts)


def _fire_briefing():
    """Called by APScheduler (sync context)."""
    logger.info("Scheduled morning briefing firing")
    try:
        loop = asyncio.new_event_loop()
        text = loop.run_until_complete(_generate_morning_briefing())
        loop.close()
    except Exception as e:
        text = f"Morning briefing generation failed: {e}"
        logger.error(text)

    # Push to Telegram if configured
    _push_telegram(text)

    # Call agent callback if registered
    if _briefing_cb:
        try:
            _briefing_cb(text)
        except Exception as e:
            logger.warning("Briefing callback failed: %s", e)

    logger.info("Briefing delivered: %s", text[:80])


def _push_telegram(text: str):
    """Send text to Telegram chat (optional)."""
    token   = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        return
    try:
        import httpx
        httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=5,
        )
    except Exception as e:
        logger.warning("Telegram push failed: %s", e)


def set_briefing_callback(cb):
    """Register a callback so the agent can speak the briefing when it fires."""
    global _briefing_cb
    _briefing_cb = cb


# ── Tool registration ─────────────────────────────────────────────────────────

def register(mcp):

    @mcp.tool()
    def schedule_briefing(time: str = "07:00") -> str:
        """
        Schedule a daily morning briefing at a specific time (HH:MM, 24-hour local time).
        The briefing covers top news, weather, and market snapshot.
        Optionally pushed to Telegram if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are in .env.

        Example: schedule_briefing("07:30")
        """
        scheduler = _get_scheduler()
        if scheduler is None:
            return (
                "Scheduler not available, boss. "
                "Install it with: pip install apscheduler"
            )

        try:
            parts = time.strip().split(":")
            if len(parts) != 2:
                raise ValueError
            hour, minute = int(parts[0]), int(parts[1])
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError
        except ValueError:
            return f"Invalid time '{time}'. Use HH:MM format, e.g. '07:00'."

        job_id = "friday_morning_briefing"
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)

        scheduler.add_job(
            _fire_briefing,
            trigger="cron",
            hour=hour,
            minute=minute,
            id=job_id,
            replace_existing=True,
        )

        telegram_note = (
            " I'll also push it to your Telegram."
            if os.getenv("TELEGRAM_BOT_TOKEN") else
            " Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env to also receive it on Telegram."
        )
        return f"Daily briefing locked in for {time:s}, boss.{telegram_note}"

    @mcp.tool()
    def cancel_briefing() -> str:
        """Cancel the scheduled daily morning briefing."""
        scheduler = _get_scheduler()
        if scheduler and scheduler.get_job("friday_morning_briefing"):
            scheduler.remove_job("friday_morning_briefing")
            return "Daily briefing cancelled, boss."
        return "No briefing was scheduled."

    @mcp.tool()
    def briefing_status() -> str:
        """Check whether a daily briefing is scheduled and when it's set for."""
        scheduler = _get_scheduler()
        if not scheduler:
            return "Scheduler not running."
        job = scheduler.get_job("friday_morning_briefing")
        if job:
            next_run = job.next_run_time
            time_str = next_run.strftime("%H:%M") if next_run else "unknown"
            return f"Daily briefing is active, next run at {time_str}."
        return "No briefing scheduled. Say 'schedule my morning briefing' to set one up."

    @mcp.tool()
    async def run_briefing_now() -> str:
        """
        Immediately generate and deliver a morning briefing on demand.
        Use this when the user says 'give me my briefing' or 'morning update'.
        """
        return await _generate_morning_briefing()
