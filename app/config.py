"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    return int(value.strip())


def _parse_csv(value: str | None, default: list[str] | None = None) -> list[str]:
    if not value:
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_pem(value: str | None) -> str:
    if not value:
        return ""
    return value.strip().replace("\\n", "\n")


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "Grad & Visa Remote MCP Server"))
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "0.8.2"))
    public_base_url: str = field(
        default_factory=lambda: os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    )

    # Database: SQLite by default, PostgreSQL URL, or Azure Entra Managed Identity
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./data/grad_visa_mcp.db")
    )
    postgres_azure_iam_auth: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("POSTGRES_AZURE_IAM_AUTH"), default=False)
    )
    postgres_host: str = field(default_factory=lambda: os.getenv("POSTGRES_HOST", "").strip())
    postgres_port: int = field(default_factory=lambda: _parse_int(os.getenv("POSTGRES_PORT"), 5432))
    postgres_db: str = field(default_factory=lambda: os.getenv("POSTGRES_DB", "").strip())
    postgres_user: str = field(default_factory=lambda: os.getenv("POSTGRES_USER", "").strip())
    postgres_sslmode: str = field(
        default_factory=lambda: os.getenv("POSTGRES_SSLMODE", "require").strip()
    )
    azure_client_id: str = field(default_factory=lambda: os.getenv("AZURE_CLIENT_ID", "").strip())

    # Tenant Authentication Mode: dev | hybrid | oauth
    auth_mode: str = field(default_factory=lambda: os.getenv("AUTH_MODE", "dev").strip().lower())
    dev_user_id: str = field(default_factory=lambda: os.getenv("DEV_USER_ID", "dev-user").strip())
    allow_dev_user_header: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("ALLOW_DEV_USER_HEADER"), default=False)
    )
    dev_bearer_tokens: str = field(default_factory=lambda: os.getenv("DEV_BEARER_TOKENS", "").strip())

    # Built-in OAuth 2.1 Authorization Server (PKCE S256 + RFC 7591 DCR + RS256 JWKS)
    oauth_signing_private_key_pem: str = field(
        default_factory=lambda: _parse_pem(os.getenv("OAUTH_SIGNING_PRIVATE_KEY_PEM"))
    )
    oauth_signing_key_id: str = field(
        default_factory=lambda: os.getenv("OAUTH_SIGNING_KEY_ID", "grad-visa-key-1").strip()
    )
    oauth_access_token_ttl_seconds: int = field(
        default_factory=lambda: _parse_int(os.getenv("OAUTH_ACCESS_TOKEN_TTL_SECONDS"), 3600)
    )
    oauth_refresh_token_ttl_seconds: int = field(
        default_factory=lambda: _parse_int(os.getenv("OAUTH_REFRESH_TOKEN_TTL_SECONDS"), 2592000)
    )
    oauth_allow_signup: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("OAUTH_ALLOW_SIGNUP"), default=True)
    )
    auto_seed_quickstart: bool = field(
        default_factory=lambda: _parse_bool(os.getenv("AUTO_SEED_QUICKSTART"), default=False)
    )

    # Optional external OAuth / OIDC JWT Validation
    oidc_issuer: str = field(default_factory=lambda: os.getenv("OIDC_ISSUER", "").strip())
    oidc_audience: str = field(default_factory=lambda: os.getenv("OIDC_AUDIENCE", "").strip())
    oidc_jwks_url: str = field(default_factory=lambda: os.getenv("OIDC_JWKS_URL", "").strip())

    # Optional external discovery & web search API keys
    openalex_api_key: str = field(default_factory=lambda: os.getenv("OPENALEX_API_KEY", "").strip())
    tavily_api_key: str = field(default_factory=lambda: os.getenv("TAVILY_API_KEY", "").strip())
    deepseek_api_key: str = field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY", "").strip())
    deepseek_base_url: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")
    )
    deepseek_model: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip()
    )

    # CORS (comma-separated origins; allow_credentials is automatically False when "*" is present)
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_csv(os.getenv("CORS_ORIGINS"), default=["*"])
    )


def get_settings() -> Settings:
    """Return a fresh Settings instance from current environment variables."""
    return Settings()
