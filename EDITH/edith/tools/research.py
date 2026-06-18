"""
E.D.I.T.H. Web Research Tools
deep_research(topic)  — multi-source research report
search_and_summarise  — search + read + synthesise
scrape_page           — Firecrawl or BeautifulSoup extraction
fact_check            — cross-reference a claim across sources
"""
from __future__ import annotations
import os
import asyncio
import re
import httpx
from typing import Optional
from ..llm import call_llm, call_fast


# ── Search ────────────────────────────────────────────────────────────────────

async def _serper_search(query: str, num: int = 8) -> list[dict]:
    key = os.getenv("SERPER_API_KEY", "")
    if not key:
        return await _ddg_search(query, num)
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": key, "Content-Type": "application/json"},
                json={"q": query, "num": num},
            )
            if r.status_code == 200:
                results = r.json().get("organic", [])
                return [{"title": x.get("title",""), "url": x.get("link",""),
                         "snippet": x.get("snippet","")} for x in results]
    except Exception:
        pass
    return await _ddg_search(query, num)


async def _ddg_search(query: str, num: int = 5) -> list[dict]:
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True,
                                     headers={"User-Agent":"EDITH-AI/1.0"}) as client:
            r = await client.get("https://api.duckduckgo.com/",
                                 params={"q":query,"format":"json","no_html":"1"})
            if r.status_code == 200:
                data = r.json()
                results = []
                abstract = data.get("Abstract","")
                if abstract:
                    results.append({"title": data.get("Heading",""), "url": data.get("AbstractURL",""), "snippet": abstract})
                for t in data.get("RelatedTopics",[])[:num]:
                    text = t.get("Text","")
                    url  = (t.get("FirstURL") or "")
                    if text and url:
                        results.append({"title": text[:60], "url": url, "snippet": text})
                return results[:num]
    except Exception:
        pass
    return []


async def _scrape_url(url: str, max_chars: int = 3000) -> str:
    """Firecrawl primary, BeautifulSoup fallback."""
    firecrawl_key = os.getenv("FIRECRAWL_API_KEY", "")

    if firecrawl_key:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.post(
                    "https://api.firecrawl.dev/v1/scrape",
                    headers={"Authorization": f"Bearer {firecrawl_key}",
                             "Content-Type": "application/json"},
                    json={"url": url, "formats": ["markdown"]},
                )
                if r.status_code == 200:
                    md = r.json().get("data",{}).get("markdown","")
                    if md:
                        return md[:max_chars]
        except Exception:
            pass

    # BeautifulSoup fallback
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True,
                                     headers={"User-Agent":"Mozilla/5.0"}) as client:
            r = await client.get(url)
            r.raise_for_status()
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script","style","nav","footer","header","aside","form"]):
            tag.decompose()
        body = soup.find("article") or soup.find("main") or soup.body or soup
        lines = [l.strip() for l in body.get_text("\n").splitlines()
                 if l.strip() and len(l.strip()) > 25]
        deduped, prev = [], None
        for l in lines:
            if l != prev:
                deduped.append(l)
                prev = l
        text = "\n".join(deduped)
        return (text[:max_chars] + "...") if len(text) > max_chars else text
    except Exception as e:
        return f"[Could not scrape: {e}]"


def register(mcp):

    @mcp.tool()
    async def deep_research(topic: str, depth: str = "standard") -> str:
        """
        Conduct multi-source deep research on any topic and return a structured report.
        Use when the user asks to research, investigate, or learn about something thoroughly.

        Args:
            topic: The subject to research
            depth: 'quick' (3 sources) | 'standard' (6 sources) | 'deep' (10 sources)
        """
        num_sources = {"quick": 3, "standard": 6, "deep": 10}.get(depth, 6)

        # Step 1: Search
        results = await _serper_search(topic, num=num_sources * 2)
        if not results:
            return f"No sources found for '{topic}', sir."

        # Step 2: Scrape top N concurrently
        tasks = [_scrape_url(r["url"]) for r in results[:num_sources] if r.get("url")]
        scraped = await asyncio.gather(*tasks)

        # Step 3: Build context
        source_blocks = []
        for i, (result, content) in enumerate(zip(results[:num_sources], scraped)):
            if content and "[Could not scrape" not in content:
                source_blocks.append(
                    f"SOURCE {i+1}: {result['title']}\nURL: {result['url']}\n{content[:800]}"
                )

        if not source_blocks:
            # Fall back to snippets only
            source_blocks = [f"SOURCE {i+1}: {r['title']}\n{r['snippet']}"
                             for i, r in enumerate(results[:num_sources])]

        context = "\n\n---\n\n".join(source_blocks)

        # Step 4: LLM synthesis
        system = (
            "You are E.D.I.T.H., a precision research intelligence system. "
            "Synthesise the provided sources into a structured, factual report. "
            "Format: ## Summary (3 sentences) | ## Key Findings (bullet points) | "
            "## Sources consulted | ## Confidence level and caveats. "
            "Be precise. Cite sources by number. No padding."
        )
        prompt = f"Research topic: {topic}\n\nSources:\n{context}\n\nGenerate report:"

        report = call_llm(system, prompt, temperature=0.2, max_tokens=900)
        return report or f"Research gathered {len(source_blocks)} sources but synthesis failed. Raw data available on request."

    @mcp.tool()
    async def search_and_summarise(query: str) -> str:
        """
        Search the web and return a concise summary of findings.
        Use for quick questions requiring current information.

        Args:
            query: Search query
        """
        results = await _serper_search(query, num=5)
        if not results:
            return f"No results found for '{query}'."

        snippets = "\n".join(
            f"[{r['title']}] {r['snippet']}" for r in results if r.get("snippet")
        )

        system = (
            "You are E.D.I.T.H. Summarise these search results into 2-3 sharp sentences. "
            "State the most important fact first. No markdown. Spoken-word friendly."
        )
        result = call_fast(system, f"Query: {query}\n\nResults:\n{snippets}", max_tokens=150)
        return result or snippets[:500]

    @mcp.tool()
    async def scrape_page(url: str) -> str:
        """
        Scrape and extract clean readable text from any public URL.
        Use when the user wants to read a specific webpage or article.

        Args:
            url: Full URL to scrape (must start with http:// or https://)
        """
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        content = await _scrape_url(url, max_chars=4000)
        return content

    @mcp.tool()
    async def fact_check(claim: str) -> str:
        """
        Cross-reference a claim across multiple sources and assess its accuracy.
        Use when the user wants to verify something or check if information is correct.

        Args:
            claim: The statement or claim to fact-check
        """
        # Search for the claim and its negation / context
        results_for  = await _serper_search(claim, num=4)
        results_context = await _serper_search(f"{claim} true false debunked", num=3)

        all_results = results_for + results_context
        snippets = "\n".join(
            f"[{r['title']}] {r['snippet']}" for r in all_results if r.get("snippet")
        )

        system = (
            "You are E.D.I.T.H., a fact-verification system. "
            "Analyse these sources and give a verdict: TRUE / FALSE / PARTIALLY TRUE / UNVERIFIABLE. "
            "State: Verdict, Evidence for, Evidence against, Confidence (0-100%), Recommendation. "
            "Be concise and precise."
        )
        prompt = f"Claim to fact-check: '{claim}'\n\nSources:\n{snippets}\n\nVerdict:"
        return call_llm(system, prompt, temperature=0.1, max_tokens=400) or "Fact-check inconclusive."

    @mcp.tool()
    async def summarise_document(text: str) -> str:
        """
        Summarise a long document or text passage.
        Use when the user pastes an article, report, or document for analysis.

        Args:
            text: The document content to summarise
        """
        if len(text) > 8000:
            text = text[:8000] + "...[truncated]"

        system = (
            "You are E.D.I.T.H. Summarise this document concisely. "
            "Format: 1) One-sentence TL;DR 2) Key points (max 5) 3) Action items if any. "
            "No padding. Factual only."
        )
        return call_llm(system, f"Document:\n{text}", temperature=0.2, max_tokens=500) or "Could not summarise document."
