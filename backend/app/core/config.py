"""Application configuration loaded from environment variables with safe defaults."""

import os
from dataclasses import dataclass, field


def _parse_bool(value: str | None, default: bool = False) -> bool:
    """Convert an environment string to a boolean."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None) -> list[str]:
    """Parse a comma-separated list of CORS origins."""
    if not value:
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    return [origin.strip() for origin in value.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    """Central settings for the MuleTrace India backend."""

    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "MuleTrace India"))
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "0.1.0"))
    debug: bool = field(default_factory=lambda: _parse_bool(os.getenv("DEBUG"), default=True))
    api_v1_prefix: str = field(default_factory=lambda: os.getenv("API_V1_PREFIX", "/api/v1"))
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./muletrace.db")
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_origins(os.getenv("CORS_ORIGINS"))
    )
    use_mock_ml: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("USE_MOCK_ML"), default=False)
    )


settings = Settings()

