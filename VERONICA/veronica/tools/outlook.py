"""
V.E.R.O.N.I.C.A. Outlook Tools
read_outlook_inbox, send_outlook_email, reply_outlook_email, search_outlook

Uses Microsoft Graph API via simple requests (no heavy SDK needed).
Token auto-refreshes via refresh_token.
"""
from __future__ import annotations
import os
import json
import time
import requests
from pathlib import Path
from typing import Optional

_ROOT        = Path(__file__).parent.parent.parent
GRAPH_BASE   = "https://graph.microsoft.com/v1.0"
TOKEN_URL    = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"


def _load_token() -> dict | None:
    token_file = os.getenv("OUTLOOK_TOKEN_FILE", "outlook_token.json")
    path = Path(token_file)
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def _save_token(data: dict):
    path = Path(os.getenv("OUTLOOK_TOKEN_FILE", "outlook_token.json"))
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def _get_access_token() -> str:
    token = _load_token()
    if not token:
        raise RuntimeError(
            "Outlook not authenticated.\n"
            "Run: python -m veronica.oauth.outlook_setup"
        )

    # Check if expired (with 5 min buffer)
    obtained  = token.get("obtained_at", 0)
    expires_in = token.get("expires_in", 3600)
    if time.time() > obtained + expires_in - 300:
        # Refresh
        client_id     = os.getenv("OUTLOOK_CLIENT_ID",     "")
        client_secret = os.getenv("OUTLOOK_CLIENT_SECRET", "")
        tenant        = os.getenv("OUTLOOK_TENANT_ID",     "common")

        resp = requests.post(
            TOKEN_URL.format(tenant=tenant),
            data={
                "client_id":     client_id,
                "client_secret": client_secret,
                "refresh_token": token["refresh_token"],
                "grant_type":    "refresh_token",
            },
        )
        resp.raise_for_status()
        new_token = resp.json()
        new_token["obtained_at"] = time.time()
        # Preserve refresh_token if not returned
        if "refresh_token" not in new_token:
            new_token["refresh_token"] = token["refresh_token"]
        _save_token(new_token)
        return new_token["access_token"]

    return token["access_token"]


def _graph(method: str, path: str, **kwargs) -> dict:
    access_token = _get_access_token()
    resp = requests.request(
        method,
        f"{GRAPH_BASE}{path}",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type":  "application/json",
        },
        **kwargs,
    )
    resp.raise_for_status()
    if resp.content:
        return resp.json()
    return {}


def _fmt_msg(m: dict, include_body: bool = False) -> dict:
    result = {
        "id":      m.get("id", ""),
        "from":    (m.get("from") or {}).get("emailAddress", {}).get("address", "Unknown"),
        "subject": m.get("subject", "(no subject)"),
        "date":    m.get("receivedDateTime", ""),
        "snippet": m.get("bodyPreview", "")[:200],
        "unread":  not m.get("isRead", True),
    }
    if include_body:
        result["body"] = m.get("body", {}).get("content", "")[:3000]
    return result


def register(mcp):

    @mcp.tool()
    def read_outlook_inbox(max_results: int = 10, unread_only: bool = True) -> str:
        """
        Read recent emails from Outlook/Office 365 inbox.
        Use when the user asks to check Outlook or work email.

        Args:
            max_results: Number of emails to fetch (default 10)
            unread_only: Only show unread emails if True
        """
        try:
            params: dict = {
                "$top":    min(max_results, 25),
                "$select": "id,subject,from,receivedDateTime,bodyPreview,isRead",
                "$orderby": "receivedDateTime desc",
            }
            if unread_only:
                params["$filter"] = "isRead eq false"

            data = _graph("GET", "/me/mailFolders/inbox/messages", params=params)
            messages = data.get("value", [])

            if not messages:
                return "No unread Outlook emails, sir." if unread_only else "Outlook inbox is empty, sir."

            lines = []
            for m in messages:
                em = _fmt_msg(m)
                mark = "● " if em["unread"] else "  "
                lines.append(
                    f"{mark}From: {em['from']}\n"
                    f"  Subject: {em['subject']}\n"
                    f"  {em['date'][:16]}\n"
                    f"  {em['snippet']}\n"
                    f"  [ID: {em['id'][:20]}...]"
                )
            return f"Outlook inbox ({len(messages)}):\n\n" + "\n\n".join(lines)

        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Outlook error: {e}"

    @mcp.tool()
    def send_outlook_email(to: str, subject: str, body: str) -> str:
        """
        Send an email via Outlook / Microsoft 365.
        Use when the user wants to send a work email.

        Args:
            to:      Recipient email
            subject: Subject line
            body:    Email body text
        """
        try:
            _graph("POST", "/me/sendMail", json={
                "message": {
                    "subject": subject,
                    "body": {"contentType": "Text", "content": body},
                    "toRecipients": [{"emailAddress": {"address": to}}],
                },
                "saveToSentItems": True,
            })
            return f"Outlook email sent to {to}, sir."
        except Exception as e:
            return f"Failed to send Outlook email: {e}"

    @mcp.tool()
    def reply_outlook_email(email_id: str, body: str) -> str:
        """
        Reply to an Outlook email by its ID.

        Args:
            email_id: Message ID from read_outlook_inbox
            body:     Reply text
        """
        try:
            _graph("POST", f"/me/messages/{email_id}/reply", json={
                "message": {},
                "comment": body,
            })
            return "Reply sent via Outlook, sir."
        except Exception as e:
            return f"Failed to reply: {e}"

    @mcp.tool()
    def search_outlook(query: str, max_results: int = 10) -> str:
        """
        Search Outlook emails using Microsoft Graph search.
        Use when the user wants to find specific Outlook emails.

        Args:
            query:       Search terms (subject, sender, keywords)
            max_results: Max results to return
        """
        try:
            data = _graph("GET", "/me/messages", params={
                "$search":  f'"{query}"',
                "$top":     min(max_results, 25),
                "$select":  "id,subject,from,receivedDateTime,bodyPreview,isRead",
            })
            messages = data.get("value", [])
            if not messages:
                return f"No Outlook emails found for '{query}'."

            lines = []
            for m in messages:
                em = _fmt_msg(m)
                lines.append(
                    f"From: {em['from']}\n"
                    f"  Subject: {em['subject']}\n"
                    f"  {em['date'][:16]}\n"
                    f"  [ID: {em['id'][:20]}...]"
                )
            return f"Outlook search '{query}' ({len(messages)} results):\n\n" + "\n\n".join(lines)
        except Exception as e:
            return f"Outlook search failed: {e}"
