"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str | None, default: list[str] | None = None) -> list[str]:
    if not value:
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "Grad & Visa Remote MCP Server"))
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "0.1.0"))
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./data/grad_visa_mcp.db")
    )
    auth_mode: str = field(default_factory=lambda: os.getenv("AUTH_MODE", "dev").strip().lower())
    dev_user_id: str = field(default_factory=lambda: os.getenv("DEV_USER_ID", "dev-user").strip())
    allow_dev_user_header: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("ALLOW_DEV_USER_HEADER"), default=False)
    )
    oidc_issuer: str = field(default_factory=lambda: os.getenv("OIDC_ISSUER", "").strip())
    oidc_audience: str = field(default_factory=lambda: os.getenv("OIDC_AUDIENCE", "").strip())
    oidc_jwks_url: str = field(default_factory=lambda: os.getenv("OIDC_JWKS_URL", "").strip())
    dev_bearer_tokens: str = field(default_factory=lambda: os.getenv("DEV_BEARER_TOKENS", "").strip())
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_csv(os.getenv("CORS_ORIGINS"), default=["*"])
    )


def get_settings() -> Settings:
    """Return a fresh Settings instance from current environment variables."""
    return Settings()
