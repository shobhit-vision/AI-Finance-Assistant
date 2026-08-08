"""Shared LLM client factory. Routing/classification uses the fast model;
synthesis/financial reasoning uses the strong model (section 34 of spec).
"""
from __future__ import annotations

from functools import lru_cache

from langchain_groq import ChatGroq

from app.config import settings


@lru_cache
def get_fast_llm() -> ChatGroq:
    return ChatGroq(api_key=settings.groq_api_key, model=settings.groq_fast_model, temperature=0)


@lru_cache
def get_strong_llm() -> ChatGroq:
    return ChatGroq(api_key=settings.groq_api_key, model=settings.groq_strong_model, temperature=0.2)
