"""
E.D.I.T.H. OSINT Tools
whois_lookup, ip_lookup, dns_lookup, shodan_search, domain_intel
"""
from __future__ import annotations
import os
import socket
import asyncio
import httpx
from typing import Optional


async def _http_get(url: str, params: dict | None = None,
                    headers: dict | None = None) -> dict | str | None:
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
            r = await client.get(url, params=params, headers=headers or {})
            if r.status_code == 200:
                ct = r.headers.get("content-type", "")
                return r.json() if "json" in ct else r.text
    except Exception:
        pass
    return None


# ── Standalone async functions (callable directly by domain_intel) ────────────

async def _whois(domain: str) -> str:
    domain = domain.strip().lstrip("https://").lstrip("http://").split("/")[0]

    data = await _http_get(f"https://api.whois.vu/?q={domain}&clean")
    if data and isinstance(data, dict):
        rows = [f"{k}: {v}" for k, v in data.items()
                if v and k.lower() not in ("raw",)]
        if rows:
            return f"WHOIS — {domain}:\n" + "\n".join(rows[:20])

    data = await _http_get(f"https://rdap.org/domain/{domain}")
    if data and isinstance(data, dict):
        name        = data.get("ldhName", domain)
        status      = ", ".join(data.get("status", []))
        nameservers = ", ".join(ns.get("ldhName", "")
                                for ns in data.get("nameservers", []))
        events = {e["eventAction"]: e["eventDate"]
                  for e in data.get("events", []) if "eventDate" in e}
        return (
            f"WHOIS — {name}\n"
            f"Status: {status}\n"
            f"Registered: {events.get('registration', 'unknown')}\n"
            f"Updated: {events.get('last changed', 'unknown')}\n"
            f"Nameservers: {nameservers}"
        )
    return f"WHOIS lookup for '{domain}' returned no data."


async def _ip(ip: str) -> str:
    ip = ip.strip()
    data = await _http_get(f"https://ipapi.co/{ip}/json/")
    if data and isinstance(data, dict) and "error" not in data:
        return (
            f"IP: {data.get('ip', ip)}\n"
            f"Location: {data.get('city','')}, {data.get('region','')}, "
            f"{data.get('country_name','')}\n"
            f"ISP: {data.get('org','')}\n"
            f"ASN: {data.get('asn','')}\n"
            f"Timezone: {data.get('timezone','')}"
        )
    data = await _http_get(
        f"http://ip-api.com/json/{ip}",
        params={"fields": "status,country,regionName,city,isp,org,as,timezone"}
    )
    if data and isinstance(data, dict) and data.get("status") == "success":
        return (
            f"IP: {ip}\n"
            f"Location: {data.get('city','')}, {data.get('regionName','')}, "
            f"{data.get('country','')}\n"
            f"ISP: {data.get('isp','')}\n"
            f"ASN: {data.get('as','')}\n"
            f"Timezone: {data.get('timezone','')}"
        )
    return f"Could not retrieve IP intel for '{ip}'."


async def _dns(domain: str, rtype: str = "A") -> str:
    domain = domain.strip().lstrip("https://").lstrip("http://").split("/")[0]
    rtype  = rtype.upper().strip()
    data   = await _http_get(
        "https://dns.google/resolve",
        params={"name": domain, "type": rtype},
        headers={"Accept": "application/dns-json"},
    )
    if data and isinstance(data, dict):
        answers = data.get("Answer", [])
        if not answers:
            return f"No {rtype} records found for {domain}."
        lines = [
            f"{a.get('name','')} → {a.get('data','')} (TTL {a.get('TTL','')})"
            for a in answers
        ]
        return f"DNS {rtype} — {domain}:\n" + "\n".join(lines)

    if rtype == "A":
        try:
            ips = list({r[4][0] for r in socket.getaddrinfo(domain, None, socket.AF_INET)})
            return f"A records for {domain}: {', '.join(ips)}"
        except Exception as e:
            return f"DNS lookup failed: {e}"
    return f"DNS lookup for {domain} ({rtype}) failed."


# ── MCP tool registration ─────────────────────────────────────────────────────

def register(mcp):

    @mcp.tool()
    async def whois_lookup(domain: str) -> str:
        """
        WHOIS lookup on a domain — owner, registrar, registration date.
        Use when investigating who owns a domain.

        Args:
            domain: Domain name e.g. 'example.com'
        """
        return await _whois(domain)

    @mcp.tool()
    async def ip_lookup(ip: str) -> str:
        """
        Geolocation, ISP, and ASN for an IP address.
        Use to investigate where a server is located or who owns an IP range.

        Args:
            ip: IPv4 or IPv6 address e.g. '8.8.8.8'
        """
        return await _ip(ip)

    @mcp.tool()
    async def dns_lookup(domain: str, record_type: str = "A") -> str:
        """
        DNS records for a domain via Google DNS-over-HTTPS.
        Use to investigate a domain's DNS configuration.

        Args:
            domain:      Domain name e.g. 'example.com'
            record_type: A | AAAA | MX | TXT | NS | CNAME (default A)
        """
        return await _dns(domain, record_type)

    @mcp.tool()
    async def shodan_search(query: str) -> str:
        """
        Search Shodan for internet-exposed devices, servers, and services.
        Requires SHODAN_API_KEY in .env.

        Args:
            query: Shodan search query e.g. 'apache country:IN port:8080'
        """
        api_key = os.getenv("SHODAN_API_KEY", "")
        if not api_key:
            return (
                "Shodan requires a SHODAN_API_KEY in .env, sir. "
                "Get a free account at: https://shodan.io"
            )
        data = await _http_get(
            "https://api.shodan.io/shodan/host/search",
            params={"key": api_key, "query": query, "minify": "true"},
        )
        if not data or not isinstance(data, dict):
            return "Shodan search failed or returned no results."
        total   = data.get("total", 0)
        matches = data.get("matches", [])
        if not matches:
            return f"No Shodan results for: '{query}'"
        lines = [f"Total matches: {total}\n"]
        for m in matches[:8]:
            ip      = m.get("ip_str", "")
            port    = m.get("port", "")
            org     = m.get("org", "")
            country = m.get("location", {}).get("country_name", "")
            banner  = (m.get("data", "")[:100].replace("\n", " "))
            lines.append(f"{ip}:{port} [{org}] [{country}] — {banner}")
        return "\n".join(lines)

    @mcp.tool()
    async def domain_intel(domain: str) -> str:
        """
        Full domain intelligence: WHOIS + DNS A records + IP geolocation in one call.
        Use for comprehensive domain investigation.

        Args:
            domain: Domain to investigate e.g. 'example.com'
        """
        domain = domain.strip().lstrip("https://").lstrip("http://").split("/")[0]

        # Run WHOIS and DNS concurrently
        whois_result, dns_result = await asyncio.gather(
            _whois(domain),
            _dns(domain, "A"),
        )

        # IP lookup from resolved A record
        ip_result = ""
        try:
            resolved_ip = socket.gethostbyname(domain)
            ip_result = await _ip(resolved_ip)
        except Exception:
            pass

        sections = [f"=== DOMAIN INTEL: {domain} ==="]
        if whois_result:
            sections.append(f"\n[WHOIS]\n{whois_result}")
        if dns_result:
            sections.append(f"\n[DNS]\n{dns_result}")
        if ip_result:
            sections.append(f"\n[HOST GEOLOCATION]\n{ip_result}")

        return "\n".join(sections)
