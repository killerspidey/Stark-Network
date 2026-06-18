"""
J.A.R.V.I.S. Web Search Tool
DuckDuckGo primary + Brave optional fallback + Wikipedia last resort.
Architecture ported from jarvis-main's excellent web_search.py.
"""

from __future__ import annotations
import os
import re
import socket
import ipaddress
import time
from urllib.parse import urlparse, urljoin, quote_plus
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional, List, Tuple, Dict
from ..core.debug import debug_log

_FETCH_TIMEOUT = 4.0
_CASCADE_TIMEOUT = 8.0
_TOTAL_TIMEOUT = 20.0
_MAX_BYTES = 512 * 1024
_MAX_CHARS = 1500
_MAX_REDIRECTS = 3


def _is_public_url(url: str) -> bool:
    """SSRF protection: reject private/loopback/link-local addresses."""
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.hostname
    if not host:
        return False
    try:
        ip = ipaddress.ip_address(host)
        return not (ip.is_private or ip.is_loopback or ip.is_link_local
                    or ip.is_reserved or ip.is_multicast or ip.is_unspecified)
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception:
        return False
    for info in infos:
        try:
            addr = info[4][0]
            ip = ipaddress.ip_address(addr)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
        except Exception:
            return False
    return True


def _fetch_page(url: str, max_chars: int = _MAX_CHARS) -> Optional[str]:
    """Fetch and extract clean text from a URL."""
    if not _is_public_url(url):
        return None
    try:
        import requests
        from bs4 import BeautifulSoup

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        current = url
        resp = None
        for _ in range(_MAX_REDIRECTS + 1):
            resp = requests.get(current, headers=headers, timeout=_FETCH_TIMEOUT,
                                allow_redirects=False, stream=True)
            if resp.is_redirect or resp.is_permanent_redirect:
                nxt = resp.headers.get("Location", "")
                if not nxt:
                    break
                nxt = urljoin(current, nxt)
                if not _is_public_url(nxt):
                    return None
                current = nxt
                resp.close()
                continue
            break

        if resp is None:
            return None
        resp.raise_for_status()

        chunks, total = [], 0
        for chunk in resp.iter_content(8192):
            if chunk:
                chunks.append(chunk)
                total += len(chunk)
                if total >= _MAX_BYTES:
                    break

        soup = BeautifulSoup(b"".join(chunks), "html.parser")
        for el in soup(["script", "style", "meta", "link", "noscript", "nav", "footer", "header", "aside"]):
            el.decompose()

        text = soup.get_text(separator="\n", strip=True)
        lines = [l.strip() for l in text.split("\n") if l.strip() and len(l.strip()) > 3]
        deduped, prev = [], None
        for l in lines:
            if l != prev:
                deduped.append(l)
                prev = l

        content = "\n".join(deduped)
        return (content[:max_chars] + "...") if len(content) > max_chars else content
    except Exception as e:
        debug_log(f"Fetch failed {url}: {e}", "web")
        return None


def _query_tokens(text: str) -> set:
    return {t for t in re.findall(r"\w+", text.lower()) if len(t) >= 3}


def _score(content: str, qtokens: set) -> int:
    return len(qtokens & set(re.findall(r"\w+", content.lower())))


def _cascade_fetch(candidates: List[Tuple[str, str]], query: str = "") -> Optional[str]:
    """Parallel fetch of top candidates, return best-scored result."""
    if not candidates:
        return None
    qtokens = _query_tokens(query)
    results: Dict[int, Optional[str]] = {}

    with ThreadPoolExecutor(max_workers=min(3, len(candidates))) as pool:
        futures = {pool.submit(_fetch_page, url): i for i, (_, url) in enumerate(candidates[:3])}
        try:
            for fut in as_completed(futures, timeout=_CASCADE_TIMEOUT):
                rank = futures[fut]
                try:
                    results[rank] = fut.result()
                except Exception:
                    results[rank] = None
                top = results.get(0)
                if top and (not qtokens or _score(top, qtokens) > 0):
                    break
        except Exception:
            pass

    for rank in range(len(candidates[:3])):
        content = results.get(rank)
        if not content:
            continue
        if qtokens and _score(content, qtokens) == 0:
            continue
        return content
    return None


def _brave_search(query: str, api_key: str) -> List[Tuple[str, str]]:
    if not api_key:
        return []
    try:
        import requests
        r = requests.get(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": query, "count": 5},
            headers={"Accept": "application/json", "X-Subscription-Token": api_key},
            timeout=6,
        )
        if r.status_code != 200:
            return []
        data = r.json() or {}
        results = (data.get("web") or {}).get("results") or []
        return [(r.get("title", ""), r.get("url", "")) for r in results
                if r.get("url") and _is_public_url(r.get("url", ""))][:5]
    except Exception:
        return []


def _wikipedia_summary(query: str) -> Optional[Tuple[str, str, str]]:
    """Wikipedia last-resort lookup."""
    try:
        import requests
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        # Resolve title
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": query, "limit": 1, "format": "json"},
            headers=headers, timeout=4,
        )
        payload = r.json()
        titles = payload[1] if len(payload) > 1 else []
        if not titles or not isinstance(titles, list):
            return None
        title = titles[0]
        if not title:
            return None
        # Get summary
        from urllib.parse import quote
        r2 = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title, safe='')}",
            headers=headers, timeout=4,
        )
        if r2.status_code != 200:
            return None
        data = r2.json() or {}
        extract = (data.get("extract") or "").strip()
        if not extract:
            return None
        url = (data.get("content_urls") or {}).get("desktop", {}).get("page", "")
        return (title, url, extract)
    except Exception as e:
        debug_log(f"Wikipedia failed: {e}", "web")
        return None


def web_search(query: str, status_callback=None) -> str:
    """
    Main search function. Returns a text result for JARVIS to relay.
    status_callback(msg) is called with progress updates.
    """
    def status(msg):
        if status_callback:
            status_callback(msg)
        debug_log(msg, "web")

    status(f"🌐 Searching for '{query}'...")
    chain_start = time.monotonic()

    def budget():
        return max(0.0, _TOTAL_TIMEOUT - (time.monotonic() - chain_start))

    # ── DuckDuckGo ──────────────────────────────────────────────
    ddg_pairs: List[Tuple[str, str]] = []
    instant_answer = ""
    ddg_blocked = False

    try:
        import requests
        from bs4 import BeautifulSoup

        # Instant answers
        try:
            r = requests.get(
                "https://api.duckduckgo.com/",
                params={"q": query, "format": "json", "no_html": "1"},
                timeout=5,
            )
            data = r.json() or {}
            if data.get("Abstract"):
                instant_answer = data["Abstract"]
            elif data.get("Answer"):
                instant_answer = data["Answer"]
        except Exception:
            pass

        # Web results
        encoded = quote_plus(query)
        ddg_url = f"https://lite.duckduckgo.com/lite/?q={encoded}"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        r = requests.get(ddg_url, headers=headers, timeout=10)
        body = r.content or b""

        if r.status_code in (202, 400, 429) or b"anomaly-modal" in body or b"anomaly.js" in body:
            ddg_blocked = True
            status("⚠️ DuckDuckGo rate limited, trying fallback...")
        elif r.status_code == 200:
            soup = BeautifulSoup(body, "html.parser")
            count = 0
            for link in soup.find_all("a", href=True):
                if count >= 5:
                    break
                href = link.get("href", "")
                title = link.get_text().strip()
                actual = href
                if "duckduckgo.com/l/" in href and "uddg=" in href:
                    from urllib.parse import parse_qs
                    qs = parse_qs(urlparse(href).query)
                    if "uddg" in qs:
                        from urllib.parse import unquote
                        actual = unquote(qs["uddg"][0])
                if (href.startswith("http") or "duckduckgo.com/l/" in href) and len(title) > 10:
                    if not any(s in title.lower() for s in ["settings", "privacy", "about", "help"]):
                        if _is_public_url(actual):
                            ddg_pairs.append((title, actual))
                            count += 1
    except Exception as e:
        debug_log(f"DDG failed: {e}", "web")

    # ── If instant answer is good enough ────────────────────────
    if instant_answer:
        return f"Here's what I found: {instant_answer}"

    # ── Try to fetch content from DDG results ───────────────────
    fetched = None
    if ddg_pairs and not ddg_blocked and budget() > 0:
        status("📄 Reading top result...")
        fetched = _cascade_fetch(ddg_pairs, query)

    # ── Brave fallback ──────────────────────────────────────────
    brave_key = os.getenv("BRAVE_SEARCH_API_KEY", "")
    if not fetched and brave_key and budget() > 0:
        status("🦁 Trying Brave Search...")
        brave_pairs = _brave_search(query, brave_key)
        if brave_pairs:
            fetched = _cascade_fetch(brave_pairs, query)
            if fetched:
                ddg_pairs = brave_pairs

    # ── Wikipedia last resort ────────────────────────────────────
    if not fetched and budget() > 0:
        status("📚 Searching Wikipedia...")
        wiki = _wikipedia_summary(query)
        if wiki:
            title, url, extract = wiki
            return (
                f"According to Wikipedia, here's what I found about '{query}':\n\n"
                f"{extract}\n\nSource: {url}"
            )

    # ── Build result ─────────────────────────────────────────────
    if fetched:
        links = "\n".join(f"• {title}: {url}" for title, url in ddg_pairs[:3])
        return (
            f"Here's what I found about '{query}':\n\n"
            f"{fetched}\n\n"
            f"Sources:\n{links}"
        )

    if ddg_pairs:
        links = "\n".join(f"• {title}: {url}" for title, url in ddg_pairs[:5])
        return f"I found these results for '{query}', but couldn't read the pages:\n\n{links}"

    if ddg_blocked:
        return (
            f"Search for '{query}' was temporarily blocked. "
            "Please try again in a moment or search manually."
        )

    return f"I couldn't find any results for '{query}'. Try rephrasing the query."
