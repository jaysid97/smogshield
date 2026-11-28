"""Air quality lookup service using WAQI / Open-Meteo with TTL caching and winter fallbacks."""

from __future__ import annotations

from dataclasses import dataclass
import os
import time
from typing import Dict, Optional, Tuple
import httpx


@dataclass(frozen=True)
class AQIReading:
    """Normalized air quality reading for a city."""

    city: str
    aqi: int
    pm25: float
    source: str


_CACHE_TTL_SECONDS = 600.0
_CACHE_MAX_ENTRIES = 128
_AQI_CACHE: Dict[str, Tuple[float, AQIReading]] = {}

# Representative winter smog baselines (used only when live lookup is unavailable or offline)
WINTER_BASELINES: dict[str, tuple[int, float]] = {
    "delhi": (342, 195.0),
    "new delhi": (342, 195.0),
    "gurugram": (318, 178.0),
    "noida": (330, 186.0),
    "lahore": (355, 205.0),
    "beijing": (168, 88.0),
    "salt lake city": (132, 48.0),
    "london": (68, 20.0),
    "krakow": (154, 62.0),
    "mumbai": (164, 79.0),
    "kolkata": (215, 118.0),
    "patna": (285, 152.0),
}


def clear_aqi_cache() -> None:
    """Clear the in-memory AQI cache (primarily for testing)."""
    _AQI_CACHE.clear()


def _get_cached_reading(key: str) -> Optional[AQIReading]:
    entry = _AQI_CACHE.get(key)
    if entry is None:
        return None
    expires_at, reading = entry
    if time.monotonic() >= expires_at:
        _AQI_CACHE.pop(key, None)
        return None
    return reading


def _set_cached_reading(key: str, reading: AQIReading) -> None:
    if len(_AQI_CACHE) >= _CACHE_MAX_ENTRIES:
        oldest_key = next(iter(_AQI_CACHE))
        _AQI_CACHE.pop(oldest_key, None)
    _AQI_CACHE[key] = (time.monotonic() + _CACHE_TTL_SECONDS, reading)


def aqi_to_pm25_estimate(aqi: int) -> float:
    """Approximate US EPA PM2.5 (ug/m3) from US AQI."""
    if aqi <= 50:
        return round(aqi * 12.0 / 50.0, 1)
    if aqi <= 100:
        return round(12.1 + (aqi - 51) * (35.4 - 12.1) / 49.0, 1)
    if aqi <= 150:
        return round(35.5 + (aqi - 101) * (55.4 - 35.5) / 49.0, 1)
    if aqi <= 200:
        return round(55.5 + (aqi - 151) * (150.4 - 55.5) / 49.0, 1)
    if aqi <= 300:
        return round(150.5 + (aqi - 201) * (250.4 - 150.5) / 99.0, 1)
    return round(250.5 + (aqi - 301) * (500.4 - 250.5) / 199.0, 1)


async def _fetch_waqi(
    client: httpx.AsyncClient, city: str, waqi_token: str
) -> Optional[AQIReading]:
    """Query WAQI ground-station feed when an API token is configured."""
    try:
        resp = await client.get(
            f"https://api.waqi.info/feed/{city}/",
            params={"token": waqi_token},
        )
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("status") != "ok":
            return None
        data = payload.get("data") or {}
        aqi_val = data.get("aqi")
        if not isinstance(aqi_val, (int, float)):
            return None
        pm25_val = ((data.get("iaqi") or {}).get("pm25") or {}).get("v")
        station_name = (data.get("city") or {}).get("name") or city
        pm25_num = (
            round(float(pm25_val), 1)
            if isinstance(pm25_val, (int, float))
            else aqi_to_pm25_estimate(int(aqi_val))
        )
        return AQIReading(
            city=station_name,
            aqi=int(round(float(aqi_val))),
            pm25=pm25_num,
            source="Live WAQI Ground Station API",
        )
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        return None


async def _fetch_open_meteo(
    client: httpx.AsyncClient, city: str
) -> Optional[AQIReading]:
    """Query Open-Meteo Geocoding + Air Quality API (keyless)."""
    try:
        geo_resp = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1, "language": "en", "format": "json"},
        )
        geo_resp.raise_for_status()
        results = geo_resp.json().get("results") or []
        if not results:
            return None
        loc = results[0]
        aq_resp = await client.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            params={
                "latitude": loc["latitude"],
                "longitude": loc["longitude"],
                "current": "us_aqi,pm2_5",
            },
        )
        aq_resp.raise_for_status()
        current = aq_resp.json().get("current") or {}
        aqi_val = current.get("us_aqi")
        pm25_val = current.get("pm2_5")
        if aqi_val is None or pm25_val is None:
            return None
        return AQIReading(
            city=loc.get("name", city),
            aqi=int(round(float(aqi_val))),
            pm25=round(float(pm25_val), 1),
            source="Live Open-Meteo Air Quality API",
        )
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        return None


def _offline_fallback(city: str, normalized: str) -> AQIReading:
    for key, (base_aqi, base_pm25) in WINTER_BASELINES.items():
        if key in normalized:
            return AQIReading(
                city=city,
                aqi=base_aqi,
                pm25=base_pm25,
                source="Regional winter smog baseline (offline fallback)",
            )
    return AQIReading(
        city=city,
        aqi=185,
        pm25=102.0,
        source="Urban winter inversion default estimate (offline fallback)",
    )


async def fetch_live_aqi(
    city: str, client: Optional[httpx.AsyncClient] = None
) -> AQIReading:
    """Fetch live US AQI and PM2.5 with TTL caching, shared HTTP client, and offline fallback."""
    cleaned_city = city.strip()
    normalized = cleaned_city.lower()

    cached = _get_cached_reading(normalized)
    if cached is not None:
        return cached

    waqi_token = os.getenv("WAQI_API_KEY", "").strip()

    async def _query(active_client: httpx.AsyncClient) -> Optional[AQIReading]:
        if waqi_token:
            reading = await _fetch_waqi(active_client, cleaned_city, waqi_token)
            if reading is not None:
                return reading
        return await _fetch_open_meteo(active_client, cleaned_city)

    if client is not None:
        reading = await _query(client)
    else:
        async with httpx.AsyncClient(timeout=httpx.Timeout(4.0, connect=2.5)) as temp_client:
            reading = await _query(temp_client)

    final_reading = reading if reading is not None else _offline_fallback(cleaned_city, normalized)
    _set_cached_reading(normalized, final_reading)
    return final_reading
