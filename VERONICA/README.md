# V.E.R.O.N.I.C.A.
### Versatile Electronic Relay for Operations, Networking, Intelligence, Communications and Automation

> *"V.E.R.O.N.I.C.A. online, boss. Ready to handle your comms."*

Tony Stark's communications agent. Reads, drafts, triages, and sends across Gmail, Outlook, Slack, and Telegram — with AI-powered tone-aware drafting and inbox triage. Reports to J.A.R.V.I.S. as a sub-agent.

---

## Features

| Capability | Details |
|---|---|
| **Gmail** | Read inbox, full email, send, reply, archive, mark read, search |
| **Outlook** | Read inbox, send, reply, search via Microsoft Graph API |
| **Slack** | Read channels, post messages, send DMs, check unreads |
| **Telegram** | Send messages, read recent updates |
| **AI Drafting** | Tone-aware drafter — 6 tones: professional, friendly, brief, apologetic, assertive, decline |
| **Inbox Triage** | AI categorises inbox: Action Required / Read When Possible / Can Ignore |
| **Reply Suggestion** | Reads an email, suggests an appropriate reply |
| **Thread Summary** | Condenses long email threads to 2-3 sentences |
| **Follow-Up** | Drafts polite nudges for unanswered emails |
| **Confirm Before Send** | Always reads draft back and asks for confirmation — never auto-sends |
| **MCP Server** | FastMCP over SSE on port 8001 — all tools callable by any agent on the bus |
| **Free LLM** | Groq free tier — llama-3.3-70b with llama-3.1-8b fallback on rate limit |

---

## Architecture

```
Voice / Text Input
        │
        ▼
 LLM (Gemini / GPT-4o) ◄──────► MCP Server (FastMCP / SSE :8001)
        │                              ├─ Gmail tools (8 tools)
        ▼                              ├─ Outlook tools (4 tools)
  Spoken response                      ├─ Slack tools (5 tools)
                                       ├─ Telegram tools (2 tools)
                                       └─ AI Drafting tools (6 tools)
                                              │
                                              ▼
                                       Groq API (drafting LLM)
```

V.E.R.O.N.I.C.A. runs as an MCP server. Connect any LLM agent (JARVIS, LiveKit voice agent, or direct API) to port 8001.

---

## Quick Start

### Prerequisites
- Python 3.10+
- A free [Groq API key](https://console.groq.com) — for AI drafting, triage, reply suggestion
- Gmail and/or Outlook credentials (one-time OAuth setup)
- Slack bot token (optional)
- Telegram bot token (optional)

### Install

```bash
cd VERONICA
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Fill in your keys — see Configuration section below
```

### One-Time Auth Setup

**Gmail (required for Gmail tools)**
```bash
# 1. Get credentials.json from Google Cloud Console
#    console.cloud.google.com → APIs & Services → Credentials → OAuth 2.0 → Desktop app
# 2. Place credentials.json in the VERONICA/ directory
# 3. Run the setup script — opens browser for one-time login
python -m veronica.oauth.gmail_setup
# Generates token.json — VERONICA uses this for all future Gmail operations
```

**Outlook (required for Outlook tools)**
```bash
# 1. Register an app at portal.azure.com → App registrations
#    Add permissions: Mail.Read, Mail.Send, Mail.ReadWrite, User.Read, offline_access
#    Set redirect URI: http://localhost:8765/callback
# 2. Add OUTLOOK_CLIENT_ID and OUTLOOK_CLIENT_SECRET to .env
# 3. Run the setup script — opens browser for one-time login
python -m veronica.oauth.outlook_setup
# Generates outlook_token.json — auto-refreshes on expiry
```

### Run

```bash
python server.py
# MCP server starts on http://127.0.0.1:8001/sse
```

---

## Usage

### Voice Commands (via JARVIS or LiveKit agent)

| Say | What happens |
|---|---|
| `"Check my email"` | Reads unread Gmail inbox, summarises top 2-3 |
| `"Any emails from Sarah?"` | Searches Gmail for emails from Sarah |
| `"Read that email"` | Reads full content of most recent / specified email |
| `"Reply: I'll have it ready by Friday"` | Drafts reply, reads it back, confirms before sending |
| `"Send an email to John about the meeting"` | Drafts email, reads back, sends on confirmation |
| `"Triage my inbox"` | AI categorises all unread emails by urgency |
| `"Archive that"` | Archives the email immediately |
| `"Check Slack"` | Reports unread Slack channels |
| `"What's in #general?"` | Reads recent messages from #general |
| `"DM Alex on Slack: running 10 minutes late"` | Drafts DM, confirms, sends |
| `"Send a Telegram to base"` | Sends Telegram message to configured chat |
| `"Draft a professional follow-up to the client"` | Tone-aware draft, reads back, confirms |
| `"Summarise this email thread"` | Condenses thread to 2-3 sentences |

### Hard Rule — Confirm Before Send

V.E.R.O.N.I.C.A. **always reads the draft back** before sending anything. You must say "yes", "send it", or "go ahead" to confirm. This applies to emails, Slack messages, and Telegram. Archive and mark-read operations execute immediately.

---

## Configuration (.env)

```env
# LLM — AI drafting, triage, reply suggestion (Groq free tier)
GROQ_API_KEY=gsk_your_key_here
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_FAST_MODEL=llama-3.1-8b-instant

# Gmail OAuth (token generated by: python -m veronica.oauth.gmail_setup)
GMAIL_CREDENTIALS_FILE=credentials.json
GMAIL_TOKEN_FILE=token.json

# Outlook / Microsoft Graph OAuth
OUTLOOK_CLIENT_ID=
OUTLOOK_CLIENT_SECRET=
OUTLOOK_TENANT_ID=common
OUTLOOK_TOKEN_FILE=outlook_token.json

# Slack
SLACK_BOT_TOKEN=xoxb-your-token
# Required Slack scopes: channels:read, chat:write, im:write,
#                        users:read, channels:history, im:history

# Telegram
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=

# MCP server (port 8001 — different from F.R.I.D.A.Y. on 8000)
MCP_HOST=127.0.0.1
MCP_PORT=8001

USER_NAME=Sir
DEBUG=false
```

---

## Project Structure

```
VERONICA/
├── server.py                       # Entry point — MCP server on :8001
├── requirements.txt
├── .env.example
├── agent_descriptor.json           # Agent bus registration for J.A.R.V.I.S.
├── assets/
│   └── veronica_logo.png
└── veronica/
    ├── __init__.py
    ├── config.py                   # Environment config
    ├── llm.py                      # Groq client — drafting + triage
    ├── oauth/
    │   ├── gmail_setup.py          # python -m veronica.oauth.gmail_setup
    │   └── outlook_setup.py        # python -m veronica.oauth.outlook_setup
    └── tools/
        ├── __init__.py             # register_all_tools(mcp)
        ├── gmail.py                # get_unread_count, read_inbox, read_email,
        │                           # send_email, reply_email, archive_email,
        │                           # mark_email_read, search_email
        ├── outlook.py              # read_outlook_inbox, send_outlook_email,
        │                           # reply_outlook_email, search_outlook
        ├── slack.py                # list_slack_channels, read_slack_messages,
        │                           # send_slack_message, send_slack_dm,
        │                           # get_slack_unreads
        ├── telegram.py             # send_telegram, get_telegram_messages
        └── drafting.py             # draft_message, triage_inbox, suggest_reply,
                                    # summarise_thread, follow_up_reminder,
                                    # check_follow_ups
```

---

## Tool Reference

### Gmail (8 tools)
| Tool | Description |
|---|---|
| `get_unread_count` | Count of unread Gmail messages |
| `read_inbox` | Recent inbox — unread or all, configurable limit |
| `read_email(id)` | Full email content by message ID |
| `send_email(to, subject, body)` | Send new email |
| `reply_email(id, body)` | Reply to existing thread by ID |
| `archive_email(id)` | Remove from inbox, keep in All Mail |
| `mark_email_read(id)` | Mark message as read |
| `search_email(query)` | Full Gmail search syntax (from:, subject:, has:attachment, etc.) |

### Outlook (4 tools)
| Tool | Description |
|---|---|
| `read_outlook_inbox` | Microsoft 365 / Outlook inbox |
| `send_outlook_email(to, subject, body)` | Send via Microsoft Graph |
| `reply_outlook_email(id, body)` | Reply to Outlook message |
| `search_outlook(query)` | Search Outlook messages |

### Slack (5 tools)
| Tool | Description |
|---|---|
| `list_slack_channels` | All accessible channels |
| `read_slack_messages(channel)` | Recent messages from a channel |
| `send_slack_message(channel, text)` | Post to a channel |
| `send_slack_dm(username, text)` | Direct message to a user |
| `get_slack_unreads` | Channels with unread message counts |

### Telegram (2 tools)
| Tool | Description |
|---|---|
| `send_telegram(message)` | Send to configured chat |
| `get_telegram_messages` | Recent bot updates |

### AI Drafting (6 tools)
| Tool | Description |
|---|---|
| `draft_message(purpose, context, tone, channel)` | Tone-aware message drafter |
| `triage_inbox(emails_text)` | AI priority categorisation of inbox |
| `suggest_reply(email_text, intent, tone)` | Reply suggestion for any email |
| `summarise_thread(thread_text)` | 2-3 sentence thread summary |
| `follow_up_reminder(recipient, subject, days_ago)` | Draft polite follow-up |
| `check_follow_ups` | Guidance on follow-up management |

**Supported tones for `draft_message`:** `professional` · `friendly` · `brief` · `apologetic` · `assertive` · `casual` · `follow-up` · `decline`

---

## Troubleshooting

**Gmail auth fails**
→ Make sure `credentials.json` is in the VERONICA root directory before running `python -m veronica.oauth.gmail_setup`. Re-run the setup if the token expires.

**Outlook token expires**
→ V.E.R.O.N.I.C.A. auto-refreshes the token using the stored `refresh_token`. If it fails, re-run `python -m veronica.oauth.outlook_setup`.

**Slack messages not sending**
→ Check your bot has the required scopes: `channels:read`, `chat:write`, `im:write`, `users:read`, `channels:history`. Reinstall the app to your workspace after adding scopes.

**AI drafting not working**
→ Check `GROQ_API_KEY` is set in `.env`. On rate limit, V.E.R.O.N.I.C.A. automatically falls back to `llama-3.1-8b-instant`.

**MCP server conflicts with F.R.I.D.A.Y.**
→ V.E.R.O.N.I.C.A. runs on port **8001**. F.R.I.D.A.Y. runs on port **8000**. Confirm `MCP_PORT=8001` in `.env`.

---

## Roadmap Status

| Phase | Status | What's built |
|---|---|---|
| Phase 1 — Integrations | ✅ Complete | Gmail, Outlook, Slack, Telegram |
| Phase 2 — AI Drafting | ✅ Complete | draft, triage, suggest_reply, summarise_thread, follow_up |

---

## Tech Stack

- **[FastMCP](https://github.com/jlowin/fastmcp)** — MCP server framework
- **Groq** — LLM for drafting and triage (free tier)
- **Google Gmail API** — via OAuth 2.0
- **Microsoft Graph API** — Outlook via OAuth 2.0
- **Slack SDK** (`slack-sdk`) — Slack integration
- **httpx** — Telegram Bot API (no extra SDK)
- **python-dotenv** — configuration

---

*Reports to J.A.R.V.I.S. via `agent_descriptor.json`. See the agent bus spec for integration details.*
