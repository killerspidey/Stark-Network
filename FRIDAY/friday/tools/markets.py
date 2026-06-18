"""
F.R.I.D.A.Y. Market Data Tool
get_market_data() → live prices for major indices + crypto.
get_stock_price(symbol) → price for any ticker.

Uses yfinance — no API key, no rate limit for reasonable use.
"""

from __future__ import annotations
import asyncio
from typing import Optional


async def _yf_fetch(symbols: list[str]) -> list[dict]:
    """Run yfinance in thread pool (it's sync)."""
    def _sync_fetch():
        try:
            import yfinance as yf
            results = []
            for sym in symbols:
                try:
                    t    = yf.Ticker(sym)
                    fi   = t.fast_info
                    price = getattr(fi, "last_price",     None)
                    prev  = getattr(fi, "previous_close", None)
                    # Short name — try fast_info first, then info
                    name  = sym
                    try:
                        name = t.info.get("shortName") or t.info.get("longName") or sym
                    except Exception:
                        pass
                    if price and prev:
                        change     = price - prev
                        change_pct = (change / prev) * 100
                        results.append({
                            "symbol":     sym,
                            "name":       name,
                            "price":      round(price, 2),
                            "change":     round(change, 2),
                            "change_pct": round(change_pct, 2),
                            "up":         change >= 0,
                        })
                except Exception:
                    pass
            return results
        except ImportError:
            return []

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _sync_fetch)


def register(mcp):

    @mcp.tool()
    async def get_market_data() -> str:
        """
        Get live prices and daily change for major indices and crypto.
        Use this when the user asks about markets, stocks broadly, or how things are doing financially.
        Covers: S&P 500, Dow Jones, Nasdaq, Bitcoin, Ethereum, Gold.
        """
        symbols = ["^GSPC", "^DJI", "^IXIC", "BTC-USD", "ETH-USD", "GC=F"]
        data    = await _yf_fetch(symbols)

        if not data:
            return (
                "I can't pull live market data right now, boss. "
                "Markets may be closed, or yfinance isn't installed. "
                "Run: pip install yfinance"
            )

        lines = []
        for d in data:
            arrow = "▲" if d["up"] else "▼"
            sign  = "+" if d["up"] else ""
            lines.append(
                f"{d['name']} ({d['symbol']}): "
                f"${d['price']:,.2f}  {arrow} {sign}{d['change_pct']:.2f}%"
            )

        return "MARKET SNAPSHOT:\n" + "\n".join(lines)

    @mcp.tool()
    async def get_stock_price(symbol: str) -> str:
        """
        Get the current price and daily change for a specific stock or crypto symbol.
        Use this when the user asks about a specific company or asset.

        Examples:
            get_stock_price("AAPL")     → Apple
            get_stock_price("NVDA")     → Nvidia
            get_stock_price("BTC-USD")  → Bitcoin
            get_stock_price("TSLA")     → Tesla
        """
        sym = symbol.strip().upper()
        data = await _yf_fetch([sym])

        if not data:
            return f"I couldn't retrieve a price for '{sym}', boss. Check the symbol and try again."

        d     = data[0]
        arrow = "▲" if d["up"] else "▼"
        sign  = "+" if d["up"] else ""
        return (
            f"{d['name']} ({d['symbol']}): "
            f"${d['price']:,.2f}  {arrow} {sign}{d['change']:.2f} ({sign}{d['change_pct']:.2f}%)"
        )
