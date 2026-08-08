"""Central application configuration.

Single source of truth for all environment-driven settings. No other module
should call os.environ directly — import `settings` from here instead.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    groq_api_key: str = ""
    groq_fast_model: str = "llama-3.1-8b-instant"
    groq_strong_model: str = "llama-3.3-70b-versatile"

    # Telegram
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = "change-me"

    # Research
    tavily_api_key: str = ""

    # SEC EDGAR
    sec_user_agent: str = ""

    # Database
    database_url: str = "sqlite:///./data/financial_assistant.db"

    # Scheduler
    scheduler_timezone: str = "Asia/Kolkata"

    # Productivity integrations (optional — absence must degrade gracefully)
    google_client_id: str = ""
    google_client_secret: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    @field_validator("smtp_port", mode="before")
    @classmethod
    def _empty_smtp_port_to_default(cls, v):
        # Empty string in .env.example must not crash startup — treat as unset.
        if v == "" or v is None:
            return 587
        return v

    # App
    env: str = "development"
    log_level: str = "INFO"

    # Agent loop control
    max_agent_steps: int = 8
    max_tool_calls_per_turn: int = 4
    tool_timeout_seconds: int = 20

    @property
    def tavily_enabled(self) -> bool:
        return bool(self.tavily_api_key)

    @property
    def groq_enabled(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def gmail_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.smtp_host and self.smtp_user)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
