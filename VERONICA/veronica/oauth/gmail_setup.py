"""
V.E.R.O.N.I.C.A. — Gmail OAuth Setup
Run once: python -m veronica.oauth.gmail_setup

Generates token.json that VERONICA uses for all subsequent Gmail operations.
Scopes requested:
  - Read emails
  - Send emails
  - Modify labels (archive, mark read, star)
  - Read contacts (for display names)
"""
from __future__ import annotations
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).parent.parent.parent

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/contacts.readonly",
]


def run_gmail_oauth(
    credentials_file: str = "credentials.json",
    token_file: str = "token.json",
):
    print("""
  ╔══════════════════════════════════════════════════════╗
  ║     V.E.R.O.N.I.C.A.  ·  Gmail OAuth Setup          ║
  ╚══════════════════════════════════════════════════════╝
""")

    creds_path = Path(credentials_file)
    if not creds_path.exists():
        print(f"""
  ❌  credentials.json not found at: {creds_path.resolve()}

  Steps to get it:
    1. Go to: https://console.cloud.google.com
    2. Create / select a project
    3. APIs & Services → Enable APIs → Gmail API → Enable
    4. APIs & Services → Credentials
    5. Create Credentials → OAuth 2.0 Client ID → Desktop app
    6. Download JSON → rename to credentials.json
    7. Place it in: {_ROOT}
    8. Re-run this script
""")
        sys.exit(1)

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        import pickle
    except ImportError:
        print("""
  ❌  Missing packages. Install with:
      pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
""")
        sys.exit(1)

    creds = None
    token_path = Path(token_file)

    if token_path.exists():
        with open(token_path, "rb") as f:
            creds = pickle.load(f)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
            creds = flow.run_local_server(port=0)

        with open(token_path, "wb") as f:
            pickle.dump(creds, f)

    print(f"""
  ✅  Gmail OAuth complete!
      Token saved to: {token_path.resolve()}

  VERONICA can now read and send email as: {creds.token_uri}
  Run: python server.py to start the MCP server.
""")
    return creds


if __name__ == "__main__":
    run_gmail_oauth()
