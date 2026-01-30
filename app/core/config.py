from __future__ import annotations

from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = Field(default="Notification & Webhook Service", alias="APP_NAME")
    app_env: str = Field(default="dev", alias="APP_ENV")  # dev | staging | prod
    debug: bool = Field(default=False, alias="DEBUG")

    # Security
    api_key: str = Field(default="change_me", alias="API_KEY")

    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_json: bool = Field(default=False, alias="LOG_JSON")

    # Webhook sending defaults
    request_timeout_seconds: int = Field(default=5, alias="REQUEST_TIMEOUT_SECONDS")
    max_retries: int = Field(default=5, alias="MAX_RETRIES")
    backoff_minutes_raw: str = Field(default="1,5,15,60,180", alias="BACKOFF_MINUTES")

    # Database
    database_url: str = Field(..., alias="DATABASE_URL")

    # Redis / Rate limit (optional)
    redis_url: str | None = Field(default=None, alias="REDIS_URL")
    rate_limit_enabled: bool = Field(default=False, alias="RATE_LIMIT_ENABLED")
    rate_limit_per_minute: int = Field(default=60, alias="RATE_LIMIT_PER_MINUTE")


    @property
    def backoff_minutes(self) -> List[int]:
        # "1,5,15" -> [1,5,15]
        parts = [p.strip() for p in self.backoff_minutes_raw.split(",") if p.strip()]
        return [int(p) for p in parts]


settings = Settings()
