"""Air quality lookup service using Open-Meteo (no API key required) with regional winter fallbacks."""

from __future__ import annotations

from dataclasses import dataclass
import os
import httpx


@dataclass(frozen=True)
class AQIReading:
    city: str
    aqi: int
    pm25: float
    source: str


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


async def fetch_live_aqi(city: str) -> AQIReading:
    """Fetch live US AQI and PM2.5 via WAQI (if configured) or Open-Meteo, with fallback."""
    normalized = city.strip().lower()
    timeout = httpx.Timeout(4.0, connect=2.5)
    waqi_token = os.getenv("WAQI_API_KEY", "").strip()

    if waqi_token:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                waqi_resp = await client.get(
                    f"https://api.waqi.info/feed/{city.strip()}/",
                    params={"token": waqi_token},
                )
                waqi_resp.raise_for_status()
                payload = waqi_resp.json()
                if payload.get("status") == "ok":
                    data = payload.get("data") or {}
                    aqi_val = data.get("aqi")
                    iaqi = data.get("iaqi") or {}
                    pm25_val = (iaqi.get("pm25") or {}).get("v")
                    if isinstance(aqi_val, (int, float)):
                        station_name = (data.get("city") or {}).get("name") or city.strip()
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
            pass

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            geo_resp = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": city, "count": 1, "language": "en", "format": "json"},
            )
            geo_resp.raise_for_status()
            geo_data = geo_resp.json()
            results = geo_data.get("results") or []
            if results:
                loc = results[0]
                lat = loc["latitude"]
                lon = loc["longitude"]
                resolved_name = loc.get("name", city)

                aq_resp = await client.get(
                    "https://air-quality-api.open-meteo.com/v1/air-quality",
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "current": "us_aqi,pm2_5",
                    },
                )
                aq_resp.raise_for_status()
                current = aq_resp.json().get("current") or {}
                aqi_val = current.get("us_aqi")
                pm25_val = current.get("pm2_5")
                if aqi_val is not None and pm25_val is not None:
                    return AQIReading(
                        city=resolved_name,
                        aqi=int(round(float(aqi_val))),
                        pm25=round(float(pm25_val), 1),
                        source="Live Open-Meteo Air Quality API",
                    )
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        pass

    for key, (base_aqi, base_pm25) in WINTER_BASELINES.items():
        if key in normalized:
            return AQIReading(
                city=city.strip(),
                aqi=base_aqi,
                pm25=base_pm25,
                source="Regional winter smog baseline (offline fallback)",
            )

    return AQIReading(
        city=city.strip(),
        aqi=185,
        pm25=102.0,
        source="Urban winter inversion default estimate (offline fallback)",
    )
