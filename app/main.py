"""FastAPI entry point for SmogShield with pooled HTTP client and security headers."""

from __future__ import annotations

from contextlib import asynccontextmanager
import os
from pathlib import Path
from typing import Optional, Tuple
import httpx
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.aqi_service import aqi_to_pm25_estimate, fetch_live_aqi
from app.engine import (
    build_community_actions,
    build_daily_routine,
    build_iaq_hacks,
    build_sustainable_alternatives,
    compute_impact_summary,
)
from app.genai_client import answer_family_question, generate_plan_summary
from app.models import ChatRequest, ChatResponse, FamilyProfile, PlanResponse

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


def _load_local_env() -> None:
    """Load key=value pairs from .env if present, without overwriting existing env vars."""
    env_path = BASE_DIR / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Manage a shared pooled HTTP client across the application lifecycle."""
    limits = httpx.Limits(max_connections=20, max_keepalive_connections=10)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(6.0, connect=2.5),
        limits=limits,
    ) as client:
        application.state.http_client = client
        yield


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline browser security headers and static cache policies."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; "
            "img-src 'self' data:; "
            "connect-src 'self';"
        )
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "public, max-age=3600"
        return response


app = FastAPI(
    title="SmogShield",
    description="GenAI-powered winter smog & urban air pollution assistant for families and communities.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _get_http_client(request: Request) -> Optional[httpx.AsyncClient]:
    return getattr(request.app.state, "http_client", None)


async def _resolve_air_quality(
    profile: FamilyProfile, client: Optional[httpx.AsyncClient]
) -> Tuple[str, int, float, str]:
    """Resolve (city_name, aqi, pm25, aqi_source) from user override or live AQI service."""
    if profile.aqi is not None:
        pm25 = profile.pm25 if profile.pm25 is not None else aqi_to_pm25_estimate(profile.aqi)
        return profile.city, profile.aqi, pm25, "User-provided AQI"

    reading = await fetch_live_aqi(profile.city, client=client)
    pm25 = profile.pm25 if profile.pm25 is not None else reading.pm25
    return reading.city, reading.aqi, pm25, reading.source


@app.get("/", include_in_schema=False)
async def serve_index():
    """Serve the accessible single-page web UI."""
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "SmogShield"}


@app.get("/api/aqi")
async def get_aqi(
    request: Request,
    city: str = Query(..., min_length=2, max_length=80),
):
    """Fetch live or fallback AQI and PM2.5 for a given city."""
    reading = await fetch_live_aqi(city, client=_get_http_client(request))
    return {
        "city": reading.city,
        "aqi": reading.aqi,
        "pm25": reading.pm25,
        "source": reading.source,
    }


@app.post("/api/plan", response_model=PlanResponse)
async def generate_plan(request: Request, profile: FamilyProfile):
    """Generate a personalized low-emission routine, IAQ hacks, and impact analysis."""
    http_client = _get_http_client(request)
    city_name, aqi, pm25, aqi_source = await _resolve_air_quality(profile, http_client)

    daily_routine = build_daily_routine(profile, aqi)
    iaq_hacks = build_iaq_hacks(profile, aqi)
    sustainable_alternatives = build_sustainable_alternatives(profile)
    community_actions = build_community_actions(profile, aqi)
    impact = compute_impact_summary(
        profile=profile,
        aqi=aqi,
        pm25=pm25,
        iaq_hacks=iaq_hacks,
        alternatives=sustainable_alternatives,
    )
    ai_summary, ai_mode = await generate_plan_summary(profile, impact, client=http_client)

    return PlanResponse(
        city=city_name,
        aqi_source=aqi_source,
        ai_mode=ai_mode,
        ai_summary=ai_summary,
        impact=impact,
        daily_routine=daily_routine,
        iaq_hacks=iaq_hacks,
        sustainable_alternatives=sustainable_alternatives,
        community_actions=community_actions,
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_assistant(request: Request, payload: ChatRequest):
    """Answer contextual follow-up questions about smog, routines, and air quality."""
    http_client = _get_http_client(request)
    _, aqi, pm25, _ = await _resolve_air_quality(payload.profile, http_client)

    answer, ai_mode, takeaways = await answer_family_question(
        question=payload.question,
        profile=payload.profile,
        aqi=aqi,
        pm25=pm25,
        client=http_client,
    )
    return ChatResponse(
        answer=answer,
        ai_mode=ai_mode,
        key_takeaways=takeaways,
        aqi_context=aqi,
    )
