"""
V.E.R.O.N.I.C.A. Telegram Tools
send_telegram, get_telegram_messages

No SDK needed — pure httpx against the Bot API.
Requires: TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID in .env
"""
from __future__ import annotations
import os
import httpx
from typing import Optional


def _token() -> str:
    t = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not t:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN not set in .env.\n"
            "Create a bot via @BotFather on Telegram."
        )
    return t


def _chat_id() -> str:
    c = os.getenv("TELEGRAM_CHAT_ID", "")
    if not c:
        raise RuntimeError(
            "TELEGRAM_CHAT_ID not set in .env.\n"
            "Message @userinfobot on Telegram to get your chat ID."
        )
    return c


def register(mcp):

    @mcp.tool()
    async def send_telegram(message: str, chat_id: Optional[str] = None) -> str:
        """
        Send a message via Telegram to the configured chat.
        Use when the user asks to send a Telegram message, or for push notifications.

        Args:
            message: Text to send
            chat_id: Optional override chat ID (default: TELEGRAM_CHAT_ID from .env)
        """
        try:
            token = _token()
            cid   = chat_id or _chat_id()
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={
                        "chat_id":    cid,
                        "text":       message,
                        "parse_mode": "Markdown",
                    },
                )
                resp.raise_for_status()
            return "Telegram message sent, sir."
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Telegram send failed: {e}"

    @mcp.tool()
    async def get_telegram_messages(limit: int = 5) -> str:
        """
        Retrieve recent Telegram messages sent to the bot.
        Use when the user asks 'Any Telegram messages?' or 'Check my Telegram'.

        Args:
            limit: Number of recent messages to return (default 5)
        """
        try:
            token = _token()
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(
                    f"https://api.telegram.org/bot{token}/getUpdates",
                    params={"limit": min(limit, 20), "timeout": 0},
                )
                resp.raise_for_status()
                data    = resp.json()
                updates = data.get("result", [])

            if not updates:
                return "No recent Telegram messages, sir."

            lines = []
            for u in updates[-limit:]:
                msg  = u.get("message", {})
                user = msg.get("from", {})
                name = user.get("first_name", "") + " " + user.get("last_name", "")
                text = msg.get("text", "")
                date = msg.get("date", "")
                if text:
                    lines.append(f"[{name.strip()}] {text[:300]}")

            if not lines:
                return "No text messages in recent Telegram updates."
            return "Recent Telegram messages:\n" + "\n".join(lines)
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Telegram fetch failed: {e}"
