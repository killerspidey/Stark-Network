"""
V.E.R.O.N.I.C.A. — Outlook / Microsoft Graph OAuth Setup
Run once: python -m veronica.oauth.outlook_setup

Generates outlook_token.json for all subsequent Outlook operations.
"""
from __future__ import annotations
import os
import sys
import json
import time
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode

_ROOT = Path(__file__).parent.parent.parent

SCOPES = [
    "offline_access",
    "Mail.Read",
    "Mail.Send",
    "Mail.ReadWrite",
    "User.Read",
]

REDIRECT_URI  = "http://localhost:8765/callback"
AUTH_BASE     = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"
TOKEN_URL     = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"

_auth_code: str | None = None


class _CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _auth_code
        qs = parse_qs(urlparse(self.path).query)
        if "code" in qs:
            _auth_code = qs["code"][0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<h2>VERONICA authenticated. You can close this tab.</h2>")
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"<h2>Authentication failed.</h2>")

    def log_message(self, *_):
        pass


def run_outlook_oauth(
    client_id:    str = "",
    client_secret: str = "",
    tenant:       str = "common",
    token_file:   str = "outlook_token.json",
):
    from dotenv import load_dotenv
    load_dotenv(_ROOT / ".env")

    client_id     = client_id     or os.getenv("OUTLOOK_CLIENT_ID",    "")
    client_secret = client_secret or os.getenv("OUTLOOK_CLIENT_SECRET", "")
    tenant        = tenant        or os.getenv("OUTLOOK_TENANT_ID",     "common")

    print("""
  ╔══════════════════════════════════════════════════════╗
  ║    V.E.R.O.N.I.C.A.  ·  Outlook OAuth Setup         ║
  ╚══════════════════════════════════════════════════════╝
""")

    if not client_id:
        print("""
  ❌  OUTLOOK_CLIENT_ID not set.

  Steps:
    1. Go to: https://portal.azure.com → App registrations → New
    2. Name: VERONICA  |  Supported account types: Personal
    3. Redirect URI: Web → http://localhost:8765/callback
    4. API Permissions → Add → Microsoft Graph:
       Mail.Read, Mail.Send, Mail.ReadWrite, User.Read, offline_access
    5. Grant admin consent
    6. Certificates & secrets → New client secret → copy value
    7. Add to .env: OUTLOOK_CLIENT_ID and OUTLOOK_CLIENT_SECRET
""")
        sys.exit(1)

    try:
        import requests
    except ImportError:
        print("  ❌  Install requests: pip install requests")
        sys.exit(1)

    # Build auth URL
    auth_url = AUTH_BASE.format(tenant=tenant) + "?" + urlencode({
        "client_id":     client_id,
        "response_type": "code",
        "redirect_uri":  REDIRECT_URI,
        "scope":         " ".join(SCOPES),
        "response_mode": "query",
    })

    print(f"  Opening browser for Microsoft login…\n  {auth_url}\n")
    webbrowser.open(auth_url)

    # Local callback server
    server = HTTPServer(("localhost", 8765), _CallbackHandler)
    server.timeout = 120
    global _auth_code
    _auth_code = None
    while _auth_code is None:
        server.handle_request()

    # Exchange code for token
    resp = requests.post(
        TOKEN_URL.format(tenant=tenant),
        data={
            "client_id":     client_id,
            "client_secret": client_secret,
            "code":          _auth_code,
            "redirect_uri":  REDIRECT_URI,
            "grant_type":    "authorization_code",
            "scope":         " ".join(SCOPES),
        },
    )
    resp.raise_for_status()
    token_data = resp.json()
    token_data["obtained_at"] = time.time()

    token_path = Path(token_file)
    with open(token_path, "w") as f:
        json.dump(token_data, f, indent=2)

    print(f"""
  ✅  Outlook OAuth complete!
      Token saved to: {token_path.resolve()}
""")
    return token_data


if __name__ == "__main__":
    run_outlook_oauth()
