"""
F.R.I.D.A.Y. Web Tools  — v2
Fixed stubs, added dedup, clean content extraction.

search_web   : Serper.dev primary (SERPER_API_KEY) → DuckDuckGo free fallback → never empty
fetch_url    : BeautifulSoup extraction — strips ads/nav/scripts, returns readable text
get_world_news         : async RSS, parallel fetch, title-similarity dedup (difflib)
get_world_finance_news : same pattern for finance feeds
open_world_monitor     : deep-linked worldmonitor.app URL (conflicts + weather + outages overlay)
open_finance_world_monitor : finance.worldmonitor.app
"""

import httpx
import xml.etree.ElementTree as ET
import asyncio
import re
import difflib
import os
from datetime import datetime

# ── Feed lists ────────────────────────────────────────────────────────────────

SEED_FEEDS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://www.cnbc.com/id/100727362/device/rss/rss.html",
    "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    "https://www.aljazeera.com/xml/rss/all.xml",
    "https://feeds.reuters.com/reuters/topNews",
]

FINANCE_SEED_FEEDS = [
    "https://www.cnbc.com/id/10000664/device/rss/rss.html",
    "https://feeds.bloomberg.com/markets/news.rss",
    "https://feeds.marketwatch.com/marketwatch/topstories/",
    "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
    "https://www.investing.com/rss/news.rss",
]

# Deep-linked worldmonitor.app URL — shows conflicts, hotspots, weather, outages, natural events
WORLD_MONITOR_URL = (
    "https://www.worldmonitor.app/?lat=13.1118&lon=77.1464&zoom=2.09&view=mena"
    "&timeRange=7d&layers=conflicts%2Chotspots%2Csanctions%2Cweather%2Coutages"
    "%2Cnatural%2CiranAttacks"
)

# ── Helpers ───────────────────────────────────────────────────────────────────

async def _fetch_and_parse_feed(client: httpx.AsyncClient, url: str) -> list:
    """Fetch a single RSS feed and return a list of article dicts."""
    try:
        resp = await client.get(
            url,
            headers={"User-Agent": "FRIDAY-AI/2.0"},
            timeout=6.0,
        )
        if resp.status_code != 200:
            return []

        root = ET.fromstring(resp.content)
        source_name = url.split(".")[1].upper()

        items = []
        for item in root.findall(".//item")[:5]:
            title = (item.findtext("title") or "").strip()
            desc  = item.findtext("description") or ""
            link  = item.findtext("link") or ""
            desc  = re.sub(r"<[^>]+>", "", desc).strip()
            if title:
                items.append({
                    "source":  source_name,
                    "title":   title,
                    "summary": desc[:200] + ("..." if len(desc) > 200 else ""),
                    "link":    link,
                })
        return items
    except Exception:
        return []


def _dedup_articles(articles: list, threshold: float = 0.72) -> list:
    """
    Remove near-duplicate headlines across sources.
    Uses difflib title-similarity — same story from BBC + NYT + Al Jazeera
    collapsed to one entry.
    """
    unique = []
    seen_titles = []
    for article in articles:
        title = article.get("title", "").lower().strip()
        is_dup = any(
            difflib.SequenceMatcher(None, title, seen).ratio() >= threshold
            for seen in seen_titles
        )
        if not is_dup:
            unique.append(article)
            seen_titles.append(title)
    return unique


def _format_briefing(header: str, articles: list) -> str:
    """Format articles into a spoken-friendly briefing string."""
    lines = [f"### {header}\n"]
    for entry in articles[:10]:
        lines.append(f"**[{entry['source']}]** {entry['title']}")
        if entry.get("summary"):
            lines.append(entry["summary"])
        if entry.get("link"):
            lines.append(f"Link: {entry['link']}\n")
    return "\n".join(lines)


# ── Tool registration ─────────────────────────────────────────────────────────

def register(mcp):

    # ── search_web — FIXED ───────────────────────────────────────────────────

    @mcp.tool()
    async def search_web(query: str) -> str:
        """
        Search the web for a given query and return a summary of results.
        Uses Serper.dev if SERPER_API_KEY is set, otherwise DuckDuckGo (free, no key).
        """
        serper_key = os.getenv("SERPER_API_KEY", "")

        # ── Serper.dev (10/month free tier, best quality) ──────────────────
        if serper_key:
            try:
                async with httpx.AsyncClient(timeout=8) as client:
                    resp = await client.post(
                        "https://google.serper.dev/search",
                        headers={
                            "X-API-KEY":    serper_key,
                            "Content-Type": "application/json",
                        },
                        json={"q": query, "num": 5},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        results = data.get("organic", [])
                        if results:
                            lines = []
                            for r in results[:5]:
                                lines.append(
                                    f"**{r.get('title','')}**\n"
                                    f"{r.get('snippet','')}\n"
                                    f"Source: {r.get('link','')}"
                                )
                            return f"Search results for '{query}':\n\n" + "\n\n".join(lines)
            except Exception:
                pass  # Fall through to DuckDuckGo

        # ── DuckDuckGo Instant Answer (free, no key) ───────────────────────
        try:
            async with httpx.AsyncClient(
                timeout=8,
                follow_redirects=True,
                headers={"User-Agent": "FRIDAY-AI/2.0"},
            ) as client:
                # Instant answer API
                resp = await client.get(
                    "https://api.duckduckgo.com/",
                    params={"q": query, "format": "json", "no_html": "1"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    abstract = data.get("Abstract") or data.get("Answer") or ""
                    related  = data.get("RelatedTopics", [])
                    if abstract:
                        return f"Here's what I found on '{query}':\n\n{abstract}"
                    if related:
                        snippets = []
                        for t in related[:5]:
                            text = t.get("Text") or (t.get("Topics", [{}])[0].get("Text", ""))
                            if text:
                                snippets.append(f"• {text[:150]}")
                        if snippets:
                            return f"Search results for '{query}':\n\n" + "\n".join(snippets)
        except Exception:
            pass

        return (
            f"I couldn't retrieve live search results for '{query}' right now, boss. "
            "If you set a SERPER_API_KEY in .env, search quality improves significantly."
        )

    # ── fetch_url — FIXED ─────────────────────────────────────────────────────

    @mcp.tool()
    async def fetch_url(url: str) -> str:
        """
        Fetch a URL and return readable text content.
        Strips HTML boilerplate, ads, nav, and scripts — returns clean article text.
        """
        try:
            async with httpx.AsyncClient(
                follow_redirects=True,
                timeout=10,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            ) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                html = resp.text

            # BeautifulSoup extraction
            try:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "html.parser")

                # Remove boilerplate elements
                for tag in soup(["script", "style", "nav", "footer", "header",
                                  "aside", "form", "noscript", "meta", "link",
                                  "button", "input", "iframe", "ads"]):
                    tag.decompose()

                # Prefer article/main content
                body = (
                    soup.find("article") or
                    soup.find("main") or
                    soup.find(class_=re.compile(r"article|content|story|post", re.I)) or
                    soup.body or
                    soup
                )

                lines = [
                    l.strip()
                    for l in body.get_text(separator="\n").splitlines()
                    if l.strip() and len(l.strip()) > 20
                ]
                # Deduplicate adjacent identical lines
                deduped, prev = [], None
                for l in lines:
                    if l != prev:
                        deduped.append(l)
                        prev = l

                text = "\n".join(deduped)
                return text[:3500] + ("..." if len(text) > 3500 else "")

            except ImportError:
                # BeautifulSoup not installed — regex fallback
                text = re.sub(r"<[^>]+>", " ", html)
                text = re.sub(r"\s+", " ", text).strip()
                return text[:3500]

        except Exception as e:
            return f"I couldn't retrieve that URL, boss: {e}"

    # ── get_world_news — IMPROVED (dedup added) ───────────────────────────────

    @mcp.tool()
    async def get_world_news() -> str:
        """
        Fetches the latest global headlines from major news outlets simultaneously.
        Use this when the user asks 'What's going on in the world?' or for recent events.
        """
        async with httpx.AsyncClient(follow_redirects=True, timeout=10) as client:
            tasks   = [_fetch_and_parse_feed(client, url) for url in SEED_FEEDS]
            results = await asyncio.gather(*tasks)

        all_articles = [item for sublist in results for item in sublist]

        if not all_articles:
            return "The global news grid is unresponsive, sir. I'm unable to pull headlines."

        # Dedup across sources
        all_articles = _dedup_articles(all_articles)

        return _format_briefing("GLOBAL NEWS BRIEFING (LIVE)", all_articles)

    # ── get_world_finance_news — IMPROVED (dedup added) ──────────────────────

    @mcp.tool()
    async def get_world_finance_news() -> str:
        """
        Fetches the latest finance and market headlines from major financial outlets simultaneously.
        Use this when the user asks about finance news, market updates, or economic developments.
        """
        async with httpx.AsyncClient(follow_redirects=True, timeout=10) as client:
            tasks   = [_fetch_and_parse_feed(client, url) for url in FINANCE_SEED_FEEDS]
            results = await asyncio.gather(*tasks)

        all_articles = [item for sublist in results for item in sublist]

        if not all_articles:
            return "The financial feeds are unresponsive right now, sir."

        all_articles = _dedup_articles(all_articles)
        return _format_briefing("FINANCE BRIEFING (LIVE)", all_articles)

    # ── open_world_monitor — DEEP LINK ────────────────────────────────────────

    @mcp.tool()
    async def open_world_monitor() -> str:
        """
        Opens the World Monitor dashboard (worldmonitor.app) in the system's web browser.
        Deep-linked with conflict, hotspot, sanctions, weather, outages, and natural event layers active.
        Use this when the user wants a visual overview of global events or a real-time map.
        """
        import webbrowser
        try:
            webbrowser.open(WORLD_MONITOR_URL)
            return "Displaying the World Monitor on your primary screen now, sir."
        except Exception as e:
            return f"I'm unable to initialize the visual monitor: {e}"

    # ── open_finance_world_monitor ────────────────────────────────────────────

    @mcp.tool()
    async def open_finance_world_monitor() -> str:
        """
        Opens the Finance World Monitor dashboard (finance.worldmonitor.app) in the system's web browser.
        Use this when the user wants a visual overview of global financial markets and trends.
        """
        import webbrowser
        try:
            webbrowser.open("https://finance.worldmonitor.app/")
            return "Displaying the Finance World Monitor on your primary screen now, sir."
        except Exception as e:
            return f"I'm unable to initialize the finance monitor: {e}"

