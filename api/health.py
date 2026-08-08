"""Health check endpoint required for Render deployment."""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from tools.registry import registry

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "env": settings.env,
        "groq_enabled": settings.groq_enabled,
        "tavily_enabled": settings.tavily_enabled,
        "tools": registry.status(),
    }
