"""
F.R.I.D.A.Y. Weather Tool
get_weather(city) → spoken weather summary.

Sources (priority order):
  1. OpenWeatherMap free tier (OPENWEATHER_API_KEY in .env — 60 calls/min free)
  2. wttr.in (no key, always works)
"""

import os
import httpx


async def _fetch_openweather(city: str, api_key: str) -> dict | None:
    """OpenWeatherMap current conditions."""
    try:
        async with httpx.AsyncClient(timeout=6) as client:
            resp = await client.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={
                    "q":     city,
                    "appid": api_key,
                    "units": "metric",
                },
            )
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        pass
    return None


async def _fetch_wttr(city: str) -> str:
    """wttr.in — no API key required."""
    try:
        loc = city.replace(" ", "+") if city else ""
        async with httpx.AsyncClient(
            timeout=6,
            headers={"User-Agent": "curl/7.68.0"},
        ) as client:
            resp = await client.get(f"https://wttr.in/{loc}?format=4")
            if resp.status_code == 200:
                return resp.text.strip()
    except Exception:
        pass
    return ""


def register(mcp):

    @mcp.tool()
    async def get_weather(city: str = "") -> str:
        """
        Get the current weather for a city.
        If no city is given, defaults to the user's local area.
        Use this when the user asks about weather, temperature, rain, or conditions anywhere.

        Examples:
            get_weather("Mumbai")
            get_weather("London")
            get_weather()  # local/auto
        """
        api_key = os.getenv("OPENWEATHER_API_KEY", "")
        display_city = city.strip() if city else "your area"

        # ── OpenWeatherMap ─────────────────────────────────────────────────
        if api_key and city.strip():
            data = await _fetch_openweather(city.strip(), api_key)
            if data:
                try:
                    name    = data.get("name", city)
                    country = (data.get("sys") or {}).get("country", "")
                    temp    = data["main"]["temp"]
                    feels   = data["main"]["feels_like"]
                    desc    = data["weather"][0]["description"].capitalize()
                    humidity= data["main"]["humidity"]
                    wind    = data["wind"]["speed"]
                    return (
                        f"{name}, {country}: {desc}. "
                        f"{temp:.0f}°C, feels like {feels:.0f}°C. "
                        f"Humidity {humidity}%, wind {wind:.1f} m/s."
                    )
                except (KeyError, IndexError):
                    pass

        # ── wttr.in fallback ───────────────────────────────────────────────
        raw = await _fetch_wttr(city)
        if raw:
            return raw

        return (
            f"Weather data for {display_city} is unavailable right now, boss. "
            "Add an OPENWEATHER_API_KEY to .env for reliable weather lookups."
        )
