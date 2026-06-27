"""Pydantic-Settings configuration for the Deep Research MCP server."""

import logging
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        env_file_encoding="utf-8",
    )

    # Server identity
    server_name: str = "Deep Research MCP Server"
    version: str = "0.1.0"

    # Logging
    log_level: int = Field(default=logging.INFO, alias="LOG_LEVEL")

    # Gemini models
    gemini_model: str = "gemini-3-flash-preview"
    youtube_transcription_model: str = "gemini-3-flash-preview"
    # Grounded-search calls require Google Search tool support; use a model
    # that has confirmed quota for that feature on the free tier.
    gemini_search_model: str = "gemini-2.5-flash"

    # API keys
    google_api_key: SecretStr = Field(alias="GOOGLE_API_KEY")
    opik_api_key: SecretStr | None = Field(default=None, alias="OPIK_API_KEY")
    opik_workspace: str | None = Field(default=None, alias="OPIK_WORKSPACE")
    opik_project_name: str = Field(default="research-agent", alias="OPIK_PROJECT_NAME")


@lru_cache
def get_settings() -> Settings:
    """Return the cached Settings singleton."""
    return Settings()
