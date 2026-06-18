"""
V.E.R.O.N.I.C.A. Gmail Tools
read_inbox, read_email, send_email, reply_email, archive_email,
mark_read, search_email, get_unread_count

Requires one-time OAuth: python -m veronica.oauth.gmail_setup
"""
from __future__ import annotations
import os
import base64
import pickle
import re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).parent.parent.parent

# Gmail API scopes
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]


def _get_service():
    """Return an authenticated Gmail API service object."""
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        import pickle
    except ImportError:
        raise RuntimeError(
            "Gmail packages not installed. Run:\n"
            "pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client"
        )

    token_path = Path(os.getenv("GMAIL_TOKEN_FILE", "token.json"))
    if not token_path.exists():
        raise RuntimeError(
            f"Gmail token not found at {token_path}.\n"
            "Run: python -m veronica.oauth.gmail_setup"
        )

    with open(token_path, "rb") as f:
        creds = pickle.load(f)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(token_path, "wb") as f:
            pickle.dump(creds, f)

    return build("gmail", "v1", credentials=creds)


def _decode_body(payload: dict) -> str:
    """Decode email body from Gmail API payload."""
    body = ""
    if "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain":
                data = part["body"].get("data", "")
                if data:
                    body = base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
                    break
        if not body:
            for part in payload["parts"]:
                if part.get("mimeType") == "text/html":
                    data = part["body"].get("data", "")
                    if data:
                        html = base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
                        body = re.sub(r"<[^>]+>", " ", html)
                        body = re.sub(r"\s+", " ", body).strip()
                        break
    else:
        data = payload.get("body", {}).get("data", "")
        if data:
            body = base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
    return body.strip()


def _parse_headers(headers: list) -> dict:
    """Convert Gmail header list to a dict."""
    return {h["name"].lower(): h["value"] for h in headers}


def _format_email(msg: dict, include_body: bool = False) -> dict:
    """Convert raw Gmail message to clean dict."""
    payload  = msg.get("payload", {})
    headers  = _parse_headers(payload.get("headers", []))
    snippet  = msg.get("snippet", "")
    labels   = msg.get("labelIds", [])

    result = {
        "id":      msg["id"],
        "from":    headers.get("from",    "Unknown"),
        "to":      headers.get("to",      ""),
        "subject": headers.get("subject", "(no subject)"),
        "date":    headers.get("date",    ""),
        "snippet": snippet[:200],
        "unread":  "UNREAD" in labels,
        "starred": "STARRED" in labels,
    }
    if include_body:
        result["body"] = _decode_body(payload)[:3000]
    return result


def register(mcp):

    @mcp.tool()
    def get_unread_count() -> str:
        """
        Get the number of unread emails in the Gmail inbox.
        Use this for a quick status check: 'How many unread emails do I have?'
        """
        try:
            svc    = _get_service()
            result = svc.users().messages().list(
                userId="me", labelIds=["INBOX", "UNREAD"], maxResults=1
            ).execute()
            count = result.get("resultSizeEstimate", 0)
            if count == 0:
                return "Your inbox is clear, sir. No unread emails."
            return f"You have approximately {count} unread email{'s' if count != 1 else ''}, sir."
        except Exception as e:
            return f"Couldn't check inbox: {e}"

    @mcp.tool()
    def read_inbox(max_results: int = 10, unread_only: bool = True) -> str:
        """
        Read recent emails from Gmail inbox.
        Returns sender, subject, date, and snippet for each email.
        Use when the user asks 'What's in my inbox?', 'Any important emails?', 'Check my mail'.

        Args:
            max_results: Number of emails to fetch (default 10, max 25)
            unread_only: If True, only return unread emails
        """
        try:
            svc    = _get_service()
            labels = ["INBOX", "UNREAD"] if unread_only else ["INBOX"]
            result = svc.users().messages().list(
                userId="me",
                labelIds=labels,
                maxResults=min(max_results, 25),
            ).execute()

            messages = result.get("messages", [])
            if not messages:
                status = "unread " if unread_only else ""
                return f"No {status}emails in your inbox, sir."

            lines = []
            for m in messages:
                full = svc.users().messages().get(
                    userId="me", id=m["id"], format="metadata",
                    metadataHeaders=["From", "Subject", "Date"]
                ).execute()
                em = _format_email(full)
                unread_mark = "● " if em["unread"] else "  "
                lines.append(
                    f"{unread_mark}From: {em['from']}\n"
                    f"  Subject: {em['subject']}\n"
                    f"  {em['date']}\n"
                    f"  {em['snippet']}\n"
                    f"  [ID: {em['id']}]"
                )

            header = f"{'Unread emails' if unread_only else 'Inbox'} ({len(messages)}):\n\n"
            return header + "\n\n".join(lines)

        except RuntimeError as e:
            return str(e)
        except Exception as e:
            return f"Gmail error: {e}"

    @mcp.tool()
    def read_email(email_id: str) -> str:
        """
        Read the full content of a specific email by its ID.
        Use this after read_inbox when the user wants to read a specific email.
        Get the email_id from read_inbox results.

        Args:
            email_id: The Gmail message ID (from read_inbox output)
        """
        try:
            svc  = _get_service()
            full = svc.users().messages().get(
                userId="me", id=email_id, format="full"
            ).execute()
            em = _format_email(full, include_body=True)

            return (
                f"From: {em['from']}\n"
                f"To: {em['to']}\n"
                f"Subject: {em['subject']}\n"
                f"Date: {em['date']}\n\n"
                f"{em.get('body', em['snippet'])}"
            )
        except Exception as e:
            return f"Could not read email {email_id}: {e}"

    @mcp.tool()
    def send_email(to: str, subject: str, body: str) -> str:
        """
        Send an email via Gmail.
        Use this when the user asks to send an email or after drafting a message.

        Args:
            to:      Recipient email address
            subject: Email subject line
            body:    Email body text (plain text)
        """
        try:
            svc = _get_service()
            msg = MIMEText(body)
            msg["to"]      = to
            msg["subject"] = subject

            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            svc.users().messages().send(
                userId="me",
                body={"raw": raw},
            ).execute()
            return f"Email sent to {to}, sir."
        except Exception as e:
            return f"Failed to send email: {e}"

    @mcp.tool()
    def reply_email(email_id: str, body: str) -> str:
        """
        Reply to an existing email by its ID.
        Automatically threads the reply correctly.

        Args:
            email_id: Gmail message ID to reply to
            body:     Reply body text
        """
        try:
            svc  = _get_service()
            orig = svc.users().messages().get(
                userId="me", id=email_id, format="metadata",
                metadataHeaders=["From", "Subject", "Message-ID", "References", "To"]
            ).execute()

            headers    = _parse_headers(orig["payload"].get("headers", []))
            thread_id  = orig["threadId"]
            reply_to   = headers.get("from", "")
            orig_subject = headers.get("subject", "")
            subject    = orig_subject if orig_subject.startswith("Re:") else f"Re: {orig_subject}"
            message_id = headers.get("message-id", "")
            references = headers.get("references", "")

            msg = MIMEMultipart()
            msg["to"]          = reply_to
            msg["subject"]     = subject
            msg["In-Reply-To"] = message_id
            msg["References"]  = f"{references} {message_id}".strip()
            msg.attach(MIMEText(body, "plain"))

            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            svc.users().messages().send(
                userId="me",
                body={"raw": raw, "threadId": thread_id},
            ).execute()
            return f"Reply sent to {reply_to}, sir."
        except Exception as e:
            return f"Failed to send reply: {e}"

    @mcp.tool()
    def archive_email(email_id: str) -> str:
        """
        Archive an email (removes from inbox, keeps in All Mail).
        Use when the user says 'archive that', 'get rid of it', 'done with that'.

        Args:
            email_id: Gmail message ID to archive
        """
        try:
            svc = _get_service()
            svc.users().messages().modify(
                userId="me",
                id=email_id,
                body={"removeLabelIds": ["INBOX"]},
            ).execute()
            return "Email archived, sir."
        except Exception as e:
            return f"Could not archive email: {e}"

    @mcp.tool()
    def mark_email_read(email_id: str) -> str:
        """
        Mark an email as read.

        Args:
            email_id: Gmail message ID to mark as read
        """
        try:
            svc = _get_service()
            svc.users().messages().modify(
                userId="me",
                id=email_id,
                body={"removeLabelIds": ["UNREAD"]},
            ).execute()
            return "Marked as read."
        except Exception as e:
            return f"Could not mark as read: {e}"

    @mcp.tool()
    def search_email(query: str, max_results: int = 10) -> str:
        """
        Search Gmail using Gmail search syntax.
        Use when the user wants to find specific emails.

        Examples:
            search_email("from:boss@company.com")
            search_email("subject:invoice after:2024/01/01")
            search_email("has:attachment is:unread")
            search_email("meeting is:starred")

        Args:
            query:       Gmail search query string
            max_results: Max emails to return (default 10)
        """
        try:
            svc    = _get_service()
            result = svc.users().messages().list(
                userId="me", q=query, maxResults=min(max_results, 25)
            ).execute()

            messages = result.get("messages", [])
            if not messages:
                return f"No emails found for: '{query}'"

            lines = []
            for m in messages[:max_results]:
                full = svc.users().messages().get(
                    userId="me", id=m["id"], format="metadata",
                    metadataHeaders=["From", "Subject", "Date"]
                ).execute()
                em = _format_email(full)
                lines.append(
                    f"From: {em['from']}\n"
                    f"  Subject: {em['subject']}\n"
                    f"  {em['date']}\n"
                    f"  [ID: {em['id']}]"
                )

            return f"Found {len(messages)} results for '{query}':\n\n" + "\n\n".join(lines)
        except Exception as e:
            return f"Search failed: {e}"
