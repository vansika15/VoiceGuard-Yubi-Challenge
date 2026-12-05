"""Application configuration using Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_prefix="VOICEGUARD_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VoiceGuard"
    app_version: str = "1.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Database: SQLite by default for immediate local execution; swap to postgresql+psycopg://... for production
    database_url: str = Field(
        default=f"sqlite:///{(PROJECT_ROOT / 'data' / 'voiceguard.db').as_posix()}"
    )

    # Policy configuration
    policy_config_path: str = Field(
        default=(BACKEND_ROOT / "config" / "policies.yaml").as_posix()
    )

    # PII engine settings
    enable_presidio: bool = True
    presidio_score_threshold: float = 0.45

    # Optional LLM Evaluator settings (application works fully without any API key)
    llm_enabled: bool = False
    llm_api_key: Optional[str] = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 12.0

    # Batch & scaling limits
    max_batch_size: int = 500
    max_turns_per_conversation: int = 500

    # CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
