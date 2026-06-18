"""
V.E.R.O.N.I.C.A. Slack Tools
read_slack_messages, send_slack_message, send_slack_dm,
list_slack_channels, get_slack_unreads

Requires: SLACK_BOT_TOKEN in .env
Scopes needed: channels:read, chat:write, im:write,
               users:read, channels:history, im:history
"""
from __future__ import annotations
import os
from typing import Optional


def _client():
    token = os.getenv("SLACK_BOT_TOKEN", "")
    if not token:
        raise RuntimeError(
            "SLACK_BOT_TOKEN not set in .env.\n"
            "Get a token at: https://api.slack.com/apps"
        )
    try:
        from slack_sdk import WebClient
        return WebClient(token=token)
    except ImportError:
        raise RuntimeError(
            "slack_sdk not installed. Run: pip install slack-sdk"
        )


def _resolve_channel(client, channel_name: str) -> str | None:
    """Resolve '#channel-name' or 'channel-name' to channel ID."""
    name = channel_name.lstrip("#").lower()
    try:
        resp = client.conversations_list(types="public_channel,private_channel", limit=200)
        for ch in resp["channels"]:
            if ch["name"].lower() == name:
                return ch["id"]
    except Exception:
        pass
    # Maybe it's already an ID
    if channel_name.startswith("C") or channel_name.startswith("G"):
        return channel_name
    return None


def _resolve_user(client, username: str) -> str | None:
    """Resolve a username or display name to user ID for DMs."""
    name = username.lstrip("@").lower()
    try:
        resp = client.users_list()
        for member in resp["members"]:
            profile = member.get("profile", {})
            if (member.get("name", "").lower() == name or
                    profile.get("display_name", "").lower() == name or
                    profile.get("real_name", "").lower() == name):
                return member["id"]
    except Exception:
        pass
    return None


def register(mcp):

    @mcp.tool()
    def list_slack_channels() -> str:
        """
        List all available Slack channels VERONICA can access.
        Use before sending to confirm the channel name.
        """
        try:
            client = _client()
            resp   = client.conversations_list(types="public_channel,private_channel", limit=100)
            channels = resp.get("channels", [])
            if not channels:
                return "No Slack channels found."
            lines = [f"#{c['name']}" + (" (private)" if c.get("is_private") else "")
                     for c in channels]
            return "Slack channels:\n" + "\n".join(sorted(lines))
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Slack error: {e}"

    @mcp.tool()
    def read_slack_messages(channel: str, limit: int = 10) -> str:
        """
        Read recent messages from a Slack channel.
        Use when the user asks 'what's happening in #general?' or 'check Slack'.

        Args:
            channel: Channel name (e.g. 'general') or ID
            limit:   Number of messages to return (default 10)
        """
        try:
            client     = _client()
            channel_id = _resolve_channel(client, channel)
            if not channel_id:
                return f"Channel '#{channel}' not found. Try list_slack_channels first."

            resp     = client.conversations_history(channel=channel_id, limit=min(limit, 50))
            messages = resp.get("messages", [])
            if not messages:
                return f"No messages in #{channel}."

            # Resolve user IDs to names
            user_cache: dict[str, str] = {}
            def get_name(uid: str) -> str:
                if uid not in user_cache:
                    try:
                        info = client.users_info(user=uid)
                        user_cache[uid] = info["user"]["profile"].get("display_name") or \
                                          info["user"]["profile"].get("real_name") or uid
                    except Exception:
                        user_cache[uid] = uid
                return user_cache[uid]

            lines = []
            for m in reversed(messages):  # Chronological order
                uid  = m.get("user", "")
                name = get_name(uid) if uid else "App"
                text = m.get("text", "").strip()
                if text:
                    lines.append(f"[{name}] {text[:300]}")

            return f"#{channel} recent messages:\n\n" + "\n".join(lines)
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Slack error: {e}"

    @mcp.tool()
    def send_slack_message(channel: str, message: str) -> str:
        """
        Send a message to a Slack channel.
        Use when the user asks to post or send something to Slack.

        Args:
            channel: Channel name (e.g. 'general') or ID
            message: Message text to send
        """
        try:
            client     = _client()
            channel_id = _resolve_channel(client, channel)
            if not channel_id:
                return f"Channel '#{channel}' not found."

            client.chat_postMessage(channel=channel_id, text=message)
            return f"Message sent to #{channel}, sir."
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Failed to send Slack message: {e}"

    @mcp.tool()
    def send_slack_dm(username: str, message: str) -> str:
        """
        Send a direct message to a Slack user.
        Use when the user asks to DM someone on Slack.

        Args:
            username: Slack username or display name (e.g. 'john' or '@john')
            message:  Message text
        """
        try:
            client  = _client()
            user_id = _resolve_user(client, username)
            if not user_id:
                return f"User '{username}' not found on Slack."

            # Open DM channel
            resp       = client.conversations_open(users=[user_id])
            channel_id = resp["channel"]["id"]
            client.chat_postMessage(channel=channel_id, text=message)
            return f"DM sent to @{username}, sir."
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Failed to send Slack DM: {e}"

    @mcp.tool()
    def get_slack_unreads() -> str:
        """
        Check for unread Slack messages across all channels.
        Use when the user asks 'Any Slack messages?' or 'Check my Slack'.
        Returns channels with unread count > 0.
        """
        try:
            client = _client()
            resp   = client.conversations_list(types="public_channel,private_channel", limit=100)
            unreads = []
            for ch in resp.get("channels", []):
                if ch.get("unread_count", 0) > 0:
                    unreads.append(
                        f"#{ch['name']}: {ch['unread_count']} unread"
                    )
            if not unreads:
                return "No unread Slack messages, sir."
            return "Unread Slack messages:\n" + "\n".join(unreads)
        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Slack error: {e}"
