"""
V.E.R.O.N.I.C.A. AI Drafting Tools
draft_message, triage_inbox, suggest_reply,
summarise_thread, follow_up_reminder, scan_follow_ups
"""
from __future__ import annotations
import os
from typing import Optional
from ..llm import call_llm, call_llm_fast

TONE_INSTRUCTIONS = {
    "professional": "Formal, polished, confident. No contractions. Suitable for clients or executives.",
    "friendly":     "Warm and approachable. Light contractions OK. Like a trusted colleague.",
    "brief":        "3 sentences maximum. Get to the point. No fluff.",
    "apologetic":   "Sincere, takes responsibility clearly, proposes a concrete fix.",
    "assertive":    "Direct and firm. States position clearly. Not aggressive, not soft.",
    "casual":       "Relaxed tone. Contractions everywhere. Like a message to a friend.",
    "follow-up":    "Polite nudge. Acknowledges no response. Short — 2-3 sentences.",
    "decline":      "Gracious refusal. Brief explanation. Leaves door open if appropriate.",
}


def register(mcp):

    @mcp.tool()
    def draft_message(
        purpose:   str,
        context:   str = "",
        tone:      str = "professional",
        channel:   str = "email",
        recipient: str = "",
    ) -> str:
        """
        Draft a message using AI with tone control.
        Use when the user asks to write, draft, or compose anything.

        Args:
            purpose:   What the message must accomplish
            context:   Background info (project status, relationship, etc.)
            tone:      professional | friendly | brief | apologetic | assertive | casual | follow-up | decline
            channel:   email | slack | telegram
            recipient: Name or role of recipient
        """
        tone_instruction = TONE_INSTRUCTIONS.get(tone.lower(), TONE_INSTRUCTIONS["professional"])
        channel_guidance = {
            "email":    "Write a full email with a subject line and body. Label them: Subject: / Body:",
            "slack":    "Write a Slack message. 1-3 sentences. No greeting.",
            "telegram": "Write a Telegram message. Concise. 1-3 sentences.",
        }.get(channel.lower(), "Write a message.")

        recipient_str = f" to {recipient}" if recipient else ""
        context_str   = f"\n\nContext: {context}" if context else ""

        prompt = (
            f"Draft a {channel} message{recipient_str}.\n"
            f"Purpose: {purpose}{context_str}\n\n"
            f"Tone: {tone_instruction}\n"
            f"Format: {channel_guidance}\n\n"
            "Write the draft now. Output ONLY the draft — no explanation, no preamble."
        )
        system = (
            "You are V.E.R.O.N.I.C.A., a precision communications assistant. "
            "Write sharp, effective messages. Every word earns its place. "
            "Match the requested tone exactly. Output only the draft."
        )
        return call_llm(system, prompt, temperature=0.6, max_tokens=400) or \
               "Draft generation failed. Check your GROQ_API_KEY."

    @mcp.tool()
    def triage_inbox(emails_text: str) -> str:
        """
        Analyse emails and prioritise by urgency.
        Pass the output of read_inbox directly into this.

        Args:
            emails_text: Raw text from read_inbox or read_outlook_inbox
        """
        system = (
            "You are V.E.R.O.N.I.C.A. Triage this inbox for Tony Stark. "
            "Three categories only: ACTION REQUIRED, READ WHEN POSSIBLE, CAN IGNORE. "
            "One line per email. Explain urgency in 5 words or less. "
            "No markdown, no bullets. Plain text."
        )
        prompt = (
            f"Triage this inbox:\n\n{emails_text}\n\n"
            "Format:\nACTION REQUIRED:\n- [subject] — [reason]\n\n"
            "READ WHEN POSSIBLE:\n- [subject] — [reason]\n\n"
            "CAN IGNORE:\n- [subject]"
        )
        return call_llm(system, prompt, temperature=0.2, max_tokens=500) or \
               "Triage failed. Check your GROQ_API_KEY."

    @mcp.tool()
    def suggest_reply(
        email_text: str,
        intent:     str = "",
        tone:       str = "professional",
    ) -> str:
        """
        Suggest a reply to an email based on its content.
        Feed the output of read_email into this.

        Args:
            email_text: Full email text from read_email
            intent:     What you want to say (optional — VERONICA infers if blank)
            tone:       professional | friendly | brief | apologetic | assertive | decline
        """
        tone_instruction = TONE_INSTRUCTIONS.get(tone.lower(), TONE_INSTRUCTIONS["professional"])
        intent_str = f"Your intent: {intent}" if intent else \
                     "Infer the most appropriate response from context."
        system = (
            f"You are V.E.R.O.N.I.C.A. Draft an email reply. "
            f"Tone: {tone_instruction} "
            "Output ONLY the reply body — no subject, no explanation."
        )
        return call_llm(system, f"Original email:\n{email_text}\n\n{intent_str}\n\nReply:",
                        temperature=0.5, max_tokens=350) or \
               "Reply suggestion failed."

    @mcp.tool()
    def summarise_thread(thread_text: str) -> str:
        """
        Summarise a long email thread into 2-3 sentences.
        Use when the user asks what a conversation is about.

        Args:
            thread_text: Full email thread text
        """
        system = (
            "You are V.E.R.O.N.I.C.A. Summarise this email thread. "
            "3 sentences max: what it's about, where things stand, what needs action. "
            "Plain text. No markdown."
        )
        return call_llm_fast(system, f"Thread:\n{thread_text}", max_tokens=150) or \
               "Could not summarise thread."

    @mcp.tool()
    def follow_up_reminder(
        recipient:    str,
        subject:      str,
        days_ago:     int = 3,
        original_ask: str = "",
    ) -> str:
        """
        Draft a polite follow-up for an unanswered email.

        Args:
            recipient:    Name or email of person to follow up with
            subject:      Subject of the original email
            days_ago:     How many days since original (default 3)
            original_ask: What you originally asked for (optional)
        """
        context = f"You sent an email to {recipient} about '{subject}' {days_ago} days ago with no reply."
        if original_ask:
            context += f" Original ask: {original_ask}."

        tone_instruction = TONE_INSTRUCTIONS["follow-up"]
        system = (
            f"You are V.E.R.O.N.I.C.A. Draft a follow-up email. "
            f"Tone: {tone_instruction} "
            "Output ONLY: Subject: ... / Body: ..."
        )
        prompt = f"Context: {context}\nDraft a follow-up:"
        return call_llm(system, prompt, temperature=0.5, max_tokens=250) or \
               "Follow-up draft failed."

    @mcp.tool()
    def scan_follow_ups(sent_emails_text: str) -> str:
        """
        Scan a list of sent emails and identify which ones need follow-up.
        Pass the output of search_email('in:sent') into this.

        Args:
            sent_emails_text: Text output from search_email on sent folder
        """
        system = (
            "You are V.E.R.O.N.I.C.A. Analyse these sent emails. "
            "Identify which ones have likely received no reply and need following up. "
            "Output: a numbered list of emails that need follow-up, "
            "with the recipient, subject, and why it needs a nudge. "
            "If none need follow-up, say so clearly."
        )
        prompt = f"Sent emails to analyse:\n\n{sent_emails_text}\n\nWhich need follow-up?"
        return call_llm(system, prompt, temperature=0.2, max_tokens=400) or \
               "Could not analyse sent emails."
