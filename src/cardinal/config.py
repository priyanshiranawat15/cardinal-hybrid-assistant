from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=True)

    ASSISTANT_TIMEZONE: str = "America/Los_Angeles"
    ASSISTANT_LOCATION: str = "Los Angeles, CA"
    ASSISTANT_LATITUDE: float = 34.0522
    ASSISTANT_LONGITUDE: float = -118.2437
    ASSISTANT_PUBLIC_NAME: str = "Cardinal"
    ASSISTANT_API_KEY: str = "development-only-change-me-32-chars"

    NVIDIA_API_KEY: str = ""
    NVIDIA_MODEL_ID: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    OLLAMA_MODEL: str = "gemma4:e2b-it-qat"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_SOCKS_PROXY: str | None = None
    FORCE_CLOUD_RATE_LIMIT: bool = False

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ALLOWED_USER_IDS: Annotated[list[int], NoDecode] = Field(default_factory=list)
    CARDINAL_TELEGRAM_ENABLED: bool = False

    IMAP_HOST: str = ""
    IMAP_PORT: int = 993
    SMTP_HOST: str = ""
    SMTP_PORT: int = 465
    EMAIL_USERNAME: str = ""
    EMAIL_PASSWORD: str = ""
    GMAIL_OAUTH_CLIENT_ID: str = ""
    GMAIL_OAUTH_CLIENT_SECRET: str = ""
    GMAIL_OAUTH_REFRESH_TOKEN: str = ""
    GMAIL_OAUTH_TOKEN_URI: str = "https://oauth2.googleapis.com/token"
    EMAIL_ALLOWED_RECIPIENTS: Annotated[list[str], NoDecode] = Field(default_factory=list)
    CALENDAR_ICS_URL: str = ""
    BRAVE_SEARCH_API_KEY: str = ""

    STATE_DIR: Path = Path("state")
    PERSIST_MOUNT: Path = Path("/mnt/agent-state")
    HERMES_HOME: Path = Path("state/hermes")
    TAILSCALE_AUTHKEY: str = ""
    TAILSCALE_HOSTNAME: str = "cardinal-cloud-agent"

    @field_validator("TELEGRAM_ALLOWED_USER_IDS", mode="before")
    @classmethod
    def parse_int_list(cls, value: object) -> object:
        if isinstance(value, str):
            return [int(x.strip()) for x in value.split(",") if x.strip()]
        return value

    @field_validator("EMAIL_ALLOWED_RECIPIENTS", mode="before")
    @classmethod
    def parse_str_list(cls, value: object) -> object:
        if isinstance(value, str):
            return [x.strip().lower() for x in value.split(",") if x.strip()]
        return value

    def prepare_dirs(self) -> None:
        self.STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.HERMES_HOME.mkdir(parents=True, exist_ok=True, mode=0o700)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.prepare_dirs()
    return settings
