from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables. See docs/CONFIGURATION.md."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./dev.db"
    static_dir: Path | None = None
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    allow_registration: bool = True
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: SecretStr | None = None
    session_hours: int = Field(default=12, ge=1, le=720)
    cookie_secure: bool = True
    cors_origins: str = ""
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    max_upload_bytes: int = Field(default=1_000_000, ge=1_000, le=10_000_000)
    max_tasks_per_user: int = Field(default=200, ge=1)
    max_evidence_per_task: int = Field(default=20, ge=1)
    max_verifications_per_task: int = Field(default=50, ge=1)
    login_attempts_per_15_minutes: int = Field(default=10, ge=1)
    writes_per_minute: int = Field(default=60, ge=1)

    url_checks_enabled: bool = True
    url_check_timeout_seconds: float = Field(default=8, gt=0, le=30)

    llm_provider: Literal["none", "openai_compatible"] = "none"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = ""
    llm_api_key: SecretStr | None = None
    llm_timeout_seconds: float = Field(default=45, gt=0, le=120)

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, value: str) -> str:
        """Hosting providers hand out postgres:// URLs. SQLAlchemy needs the driver name."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @model_validator(mode="after")
    def check_combinations(self) -> "Settings":
        if self.environment == "production":
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must stay on in production")
            if "*" in self.allowed_origins:
                raise ValueError("CORS_ORIGINS must list exact origins in production")
        if self.llm_provider != "none" and not self.llm_model:
            raise ValueError("LLM_MODEL is required when LLM_PROVIDER is set")
        return self

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def cookie_name(self) -> str:
        return "__Host-session" if self.cookie_secure else "session"


@lru_cache
def get_settings() -> Settings:
    return Settings()
