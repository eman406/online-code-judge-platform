import secrets
import warnings
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
_INSECURE_SECRET_MARKERS = {
    "development-only-change-this-secret",
    "replace_with_a_secure_random_secret",
    "replace_with_a_long_random_secret_at_least_32_chars",
    "changeme",
    "secret",
}


class Settings(BaseSettings):
    APP_NAME: str = "Online Code Judge Platform"
    ENVIRONMENT: str = "development"
    DATABASE_URL: str
    SECRET_KEY: str | None = Field(default=None, repr=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    EMAIL_VERIFICATION_EXPIRE_HOURS: int = 24
    PASSWORD_RESET_EXPIRE_MINUTES: int = 30
    REQUIRE_VERIFIED_EMAIL_ON_LOGIN: bool = False
    FRONTEND_URL: str = "http://localhost:5173"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    # Queue & Caching
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    SUBMISSION_QUEUE_NAME: str = "codejudge:submissions"

    # Email / Mailpit
    EMAIL_ENABLED: bool = True
    SMTP_HOST: str = "127.0.0.1"
    SMTP_PORT: int = 1025
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = Field(default=None, repr=False)
    SMTP_USE_TLS: bool = False
    SMTP_FROM_EMAIL: str = "noreply@codejudge.example.com"
    SMTP_FROM_NAME: str = "Online Code Judge Platform"

    # Code Execution
    EXECUTION_PROVIDER: str = "judge0"
    JUDGE0_URL: str = "http://127.0.0.1:2358"
    JUDGE0_API_KEY: str | None = Field(default=None, repr=False)
    EXECUTION_HTTP_TIMEOUT_SECONDS: float = 30.0
    MAX_SUBMISSION_CODE_BYTES: int = 65536

    # Optional AI Evaluation
    AI_ENABLED: bool = True
    AI_PROVIDER: str = "fallback"
    AI_API_BASE_URL: str = "https://api.openai.com/v1"
    AI_API_KEY: str | None = Field(default=None, repr=False)
    AI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: float = 15.0

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("ENVIRONMENT", mode="before")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if any(origin == "*" for origin in self.CORS_ORIGINS):
            raise ValueError(
                "Wildcard '*' is not allowed in CORS_ORIGINS when credentials are enabled"
            )

        is_production = self.ENVIRONMENT in {"production", "prod", "staging"}
        key = self.SECRET_KEY.strip() if isinstance(self.SECRET_KEY, str) else ""

        if not key:
            if is_production:
                raise ValueError(
                    "SECRET_KEY must be explicitly configured in production/staging"
                )
            warnings.warn(
                "SECRET_KEY is not set; generated an ephemeral key for this process. "
                "Set SECRET_KEY in .env for persistent sessions.",
                UserWarning,
                stacklevel=2,
            )
            self.SECRET_KEY = secrets.token_urlsafe(32)
            return self

        if key.lower() in _INSECURE_SECRET_MARKERS or len(key) < 32:
            if is_production:
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters and not a placeholder in production/staging"
                )
            warnings.warn(
                "Configured SECRET_KEY is weak or uses a placeholder value. "
                "Replace it with a random 32+ character secret.",
                UserWarning,
                stacklevel=2,
            )

        self.SECRET_KEY = key
        return self


settings = Settings()