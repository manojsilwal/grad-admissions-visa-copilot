"""FastAPI entrypoint with tenant isolation middleware, REST snapshot API, and /mcp endpoint."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.config import Settings, get_settings
from app.db import GradVisaStore
from app.mcp_server import router as mcp_router
from app.models import StateImportRequest

BASE_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_HTML = BASE_DIR / "web" / "dashboard.html"


def verify_bearer_token(token: str, settings: Settings) -> str | None:
    """Pluggable OAuth/OIDC bearer token verification hook.

    Production integration:
      1. Install optional auth deps: `pip install '.[auth]'`
      2. Fetch & cache signing keys from `settings.oidc_jwks_url`
      3. Verify signature, `exp`, `iss == settings.oidc_issuer`, and `aud == settings.oidc_audience`
      4. Return the stable tenant identifier claim (`sub` or `oid`)

    Local testing hook:
      Set `DEV_BEARER_TOKENS="alice-token:alice,bob-token:bob"` in `.env`.
    """
    if settings.dev_bearer_tokens:
        mapping: dict[str, str] = {}
        for pair in settings.dev_bearer_tokens.split(","):
            if ":" in pair:
                tok, uid = pair.split(":", 1)
                mapping[tok.strip()] = uid.strip()
        if token in mapping:
            return mapping[token]

    # Hook for OIDC JWT verification (see docs/OAUTH_AND_GEMINI_CONNECT.md).
    if settings.oidc_jwks_url:
        try:
            import jwt  # type: ignore[import-not-found]
            from jwt import PyJWKClient  # type: ignore[import-not-found]

            jwks_client = PyJWKClient(settings.oidc_jwks_url)
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256", "ES256"],
                audience=settings.oidc_audience or None,
                issuer=settings.oidc_issuer or None,
            )
            sub = claims.get("sub") or claims.get("oid")
            return str(sub) if sub else None
        except Exception:
            return None

    return None


def create_app(database_url: str | None = None, settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(title=cfg.app_name, version=cfg.app_version)
    app.state.settings = cfg
    app.state.store = GradVisaStore(database_url or cfg.database_url)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def tenant_isolation_middleware(request: Request, call_next: Any):
        path = request.url.path
        public_paths = {"/health", "/", "/dashboard", "/openapi.json", "/docs", "/redoc"}
        if request.method == "OPTIONS" or path in public_paths:
            request.state.user_id = cfg.dev_user_id
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")
        bearer_token = ""
        if auth_header.lower().startswith("bearer "):
            bearer_token = auth_header[7:].strip()

        user_id: str | None = None
        if bearer_token:
            user_id = verify_bearer_token(bearer_token, cfg)
            if not user_id:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid or expired bearer token."},
                    headers={"WWW-Authenticate": "Bearer"},
                )
        elif cfg.auth_mode in {"dev", "hybrid"}:
            if cfg.allow_dev_user_header:
                user_id = request.headers.get("x-dev-user-id") or cfg.dev_user_id
            else:
                user_id = cfg.dev_user_id
        else:
            return JSONResponse(
                status_code=401,
                content={"detail": "Authorization Bearer token required."},
                headers={"WWW-Authenticate": "Bearer"},
            )

        request.state.user_id = user_id
        return await call_next(request)

    app.include_router(mcp_router)

    def _get_store(request: Request) -> GradVisaStore:
        return request.app.state.store

    @app.get("/health", tags=["system"])
    async def health(request: Request) -> dict[str, Any]:
        store = _get_store(request)
        return {
            "status": "ok",
            "app": cfg.app_name,
            "version": cfg.app_version,
            "backend": store.backend,
            "auth_mode": cfg.auth_mode,
        }

    @app.get("/api/dashboard", tags=["state"])
    async def api_dashboard(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return store.get_dashboard_overview(request.state.user_id)

    @app.get("/api/state/export", tags=["state"])
    async def api_state_export(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return store.export_state(request.state.user_id)

    @app.post("/api/state/import", tags=["state"])
    async def api_state_import(
        request: Request,
        body: StateImportRequest,
        replace: bool = Query(default=False),
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        effective_replace = bool(replace or body.replace)
        try:
            return store.import_state(
                request.state.user_id,
                body.snapshot,
                replace=effective_replace,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/", include_in_schema=False)
    @app.get("/dashboard", include_in_schema=False)
    async def dashboard_page() -> FileResponse:
        if not DASHBOARD_HTML.exists():
            raise HTTPException(status_code=404, detail="Dashboard template missing.")
        return FileResponse(DASHBOARD_HTML)

    return app


app = create_app()
