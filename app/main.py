"""FastAPI entrypoint with OAuth 2.1, tenant isolation, compliance headers, and /mcp endpoint."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from app.compliance import compliance_router
from app.config import Settings, get_settings
from app.db import GradVisaStore
from app.files import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_BYTES,
    extract_text_from_bytes,
    get_extension,
    resolve_content_type,
    sanitize_filename,
)
from app.mcp_server import router as mcp_router
from app.models import DiscoverArgs, StateImportRequest, StudentProfileUpsert
from app.oauth import OAuthKeyManager, oauth_router, resolve_public_base_url
from app.tools import GROUPED_TOOL_NAMES, dispatch_tool

BASE_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_HTML = BASE_DIR / "web" / "dashboard.html"

PUBLIC_PATHS = {
    "/health",
    "/",
    "/dashboard",
    "/openapi.json",
    "/docs",
    "/redoc",
    "/privacy",
    "/terms",
    "/favicon.ico",
    "/.well-known/oauth-protected-resource",
    "/.well-known/oauth-protected-resource/mcp",
    "/.well-known/oauth-authorization-server",
    "/.well-known/openid-configuration",
    "/oauth/jwks",
    "/oauth/register",
    "/oauth/authorize",
    "/oauth/token",
    "/oauth/revoke",
}


def verify_bearer_token(
    token: str,
    settings: Settings,
    *,
    oauth_keys: OAuthKeyManager | None = None,
    store: GradVisaStore | None = None,
    base_url: str = "",
) -> str | None:
    """Verify Bearer token against local dev map, built-in OAuth 2.1 RS256 JWKS, or external OIDC."""
    # 1. Optional local dev token map (never set in production)
    if settings.dev_bearer_tokens:
        mapping: dict[str, str] = {}
        for pair in settings.dev_bearer_tokens.split(","):
            if ":" in pair:
                tok, uid = pair.split(":", 1)
                mapping[tok.strip()] = uid.strip()
        if token in mapping:
            return mapping[token]

    # 2. Built-in OAuth 2.1 Authorization Server RS256 JWT
    if oauth_keys is not None and base_url:
        claims = oauth_keys.verify_local_access_token(
            token,
            expected_issuer=base_url,
            expected_audiences=[f"{base_url}/mcp", base_url],
        )
        if claims:
            jti = claims.get("jti")
            if jti and store is not None and store.is_jti_revoked(str(jti)):
                return None
            sub = claims.get("sub")
            return str(sub) if sub else None

    # 3. Optional external OIDC JWKS verification
    if settings.oidc_jwks_url:
        try:
            import jwt
            from jwt import PyJWKClient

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


def _unauthorized_response(request: Request, base_url: str, detail: str) -> JSONResponse:
    www_auth = (
        f'Bearer realm="grad-visa-mcp", '
        f'resource_metadata="{base_url}/.well-known/oauth-protected-resource", '
        f'scope="mcp:read mcp:write"'
    )
    if request.url.path == "/mcp" and request.method == "POST":
        body: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32001, "message": "unauthorized", "data": detail},
        }
    else:
        body = {"detail": detail}
    return JSONResponse(status_code=401, content=body, headers={"WWW-Authenticate": www_auth})


def create_app(database_url: str | None = None, settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(title=cfg.app_name, version=cfg.app_version)
    app.state.settings = cfg
    app.state.oauth_keys = OAuthKeyManager(cfg)
    app.state.store = GradVisaStore(
        database_url or cfg.database_url,
        settings=None if database_url else cfg,
    )

    allow_wildcard = "*" in cfg.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=not allow_wildcard,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id", "WWW-Authenticate"],
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next: Any):
        response = await call_next(request)
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api/") or request.url.path == "/oauth/token":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.middleware("http")
    async def tenant_isolation_middleware(request: Request, call_next: Any):
        path = request.url.path
        if request.method == "OPTIONS" or path in PUBLIC_PATHS:
            request.state.user_id = cfg.dev_user_id
            return await call_next(request)

        base_url = resolve_public_base_url(request, cfg)
        auth_header = request.headers.get("authorization", "")
        bearer_token = ""
        if auth_header.lower().startswith("bearer "):
            bearer_token = auth_header[7:].strip()

        user_id: str | None = None
        if bearer_token:
            user_id = verify_bearer_token(
                bearer_token,
                cfg,
                oauth_keys=request.app.state.oauth_keys,
                store=request.app.state.store,
                base_url=base_url,
            )
            if not user_id:
                return _unauthorized_response(request, base_url, "Invalid or expired bearer token.")
        elif cfg.auth_mode in {"dev", "hybrid"}:
            if cfg.allow_dev_user_header:
                user_id = request.headers.get("x-dev-user-id") or cfg.dev_user_id
            else:
                user_id = cfg.dev_user_id
        else:
            return _unauthorized_response(request, base_url, "Authorization Bearer token required.")

        request.state.user_id = user_id
        return await call_next(request)

    app.include_router(oauth_router)
    app.include_router(compliance_router)
    app.include_router(mcp_router)

    def _get_store(request: Request) -> GradVisaStore:
        return request.app.state.store

    @app.get("/health", tags=["system"])
    async def health(request: Request) -> dict[str, Any]:
        store = _get_store(request)
        base_url = resolve_public_base_url(request, cfg)
        return {
            "status": "ok",
            "app": cfg.app_name,
            "version": cfg.app_version,
            "backend": store.backend,
            "auth_mode": cfg.auth_mode,
            "oauth_enabled": True,
            "public_base_url": base_url,
        }

    @app.get("/api/me", tags=["account"])
    async def api_me(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        user_id: str = request.state.user_id
        base_url = resolve_public_base_url(request, cfg)
        user = store.get_oauth_user_by_id(user_id)
        return {
            "user_id": user_id,
            "email": user["email"] if user else None,
            "display_name": user["display_name"] if user else None,
            "mcp_url": f"{base_url}/mcp",
        }

    @app.get("/api/dashboard", tags=["state"])
    async def api_dashboard(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return store.get_dashboard_overview(request.state.user_id)

    @app.post("/api/documents/sync-requirements", tags=["state"])
    async def api_sync_university_documents(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        """Idempotently generate missing subject- & university-specific document requirements."""
        res = store.sync_all_university_documents(request.state.user_id)
        return {
            "sync_result": res,
            "workspace": store.get_workspace_state(request.state.user_id),
        }

    @app.get("/api/files", tags=["files"])
    async def api_list_files(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return {"files": store.list_uploaded_files(request.state.user_id)}

    @app.post("/api/files", tags=["files"])
    async def api_upload_file(
        request: Request,
        file: UploadFile = File(...),
        document_id: str | None = Form(default=None),
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        clean_name = sanitize_filename(file.filename)
        ext = get_extension(clean_name)
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unsupported file type '{ext or 'none'}'. Allowed: "
                    + ", ".join(sorted(ALLOWED_EXTENSIONS))
                ),
            )
        raw = await file.read(MAX_FILE_BYTES + 1)
        if len(raw) == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(raw) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds 5 MB limit.")

        content_type = resolve_content_type(clean_name)
        extracted_text, extraction_note = extract_text_from_bytes(clean_name, content_type, raw)
        try:
            meta = store.save_uploaded_file(
                request.state.user_id,
                filename=clean_name,
                content_type=content_type,
                raw_bytes=raw,
                extracted_text=extracted_text,
                extraction_note=extraction_note,
                document_id=document_id,
            )
        except ValueError as exc:
            msg = str(exc)
            status = 413 if "quota" in msg.lower() or "limit" in msg.lower() else 400
            raise HTTPException(status_code=status, detail=msg) from exc

        return {
            "file": meta,
            "workspace": store.get_workspace_state(request.state.user_id),
        }

    @app.get("/api/files/{file_id}", tags=["files"])
    async def api_download_file(
        file_id: str,
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> Response:
        rec = store.get_uploaded_file(
            request.state.user_id,
            file_id,
            include_binary=True,
            include_text=False,
        )
        if not rec:
            raise HTTPException(status_code=404, detail="File not found.")
        safe_name = sanitize_filename(rec["filename"])
        return Response(
            content=rec["raw_bytes"],
            media_type=rec["content_type"],
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/files/{file_id}/text", tags=["files"])
    async def api_get_file_text(
        file_id: str,
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        rec = store.get_uploaded_file(
            request.state.user_id,
            file_id,
            include_binary=False,
            include_text=True,
        )
        if not rec:
            raise HTTPException(status_code=404, detail="File not found.")
        return rec

    @app.delete("/api/files/{file_id}", tags=["files"])
    async def api_delete_file(
        file_id: str,
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        deleted = store.delete_uploaded_file(request.state.user_id, file_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="File not found.")
        return {"deleted": True, "id": file_id}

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

    @app.delete("/api/account/data", tags=["account"])
    async def api_delete_data(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        deleted = store.delete_user_data(request.state.user_id)
        return {"status": "ok", "user_id": request.state.user_id, "deleted_counts": deleted}

    @app.delete("/api/account", tags=["account"])
    async def api_delete_account(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return store.delete_user_account(request.state.user_id)

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon() -> Response:
        return Response(status_code=204)

    @app.get("/api/profile", tags=["account"])
    async def api_get_profile(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        profile = store.get_student_profile(request.state.user_id)
        return {
            "onboarding_required": not bool(profile and profile.get("onboarding_completed")),
            "profile": profile,
        }

    @app.put("/api/profile", tags=["account"])
    async def api_upsert_profile(
        request: Request,
        body: StudentProfileUpsert,
        reseed_quickstart: bool = Query(default=False),
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        profile = store.upsert_student_profile(request.state.user_id, body)
        qs = (
            store.seed_quickstart_defaults(request.state.user_id, force=True)
            if reseed_quickstart
            else None
        )
        return {
            "onboarding_required": False,
            "profile": profile,
            "quickstart": qs,
            "overview": store.get_dashboard_overview(request.state.user_id),
        }

    @app.get("/api/seasons", tags=["discovery"])
    async def api_seasons(
        application_level: str = Query(default="graduate"),
    ) -> dict[str, Any]:
        norm_level = application_level.strip().lower()
        if norm_level not in {"undergraduate", "graduate", "internship"}:
            raise HTTPException(
                status_code=400,
                detail="application_level must be 'undergraduate', 'graduate', or 'internship'.",
            )
        from app.discovery import compute_upcoming_seasons

        return compute_upcoming_seasons(application_level=norm_level)

    @app.get("/api/visa-probability", tags=["visa"])
    async def api_visa_probability(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        from app.visa_probability import compute_visa_probability

        workspace = store.get_workspace_state(request.state.user_id)
        return compute_visa_probability(workspace)

    @app.post("/api/visa-probability/simulate", tags=["visa"])
    async def api_visa_probability_simulate(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        """What-if simulation without mutating the database."""
        from app.visa_probability import compute_visa_probability

        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Simulation overrides must be a JSON object.")
        workspace = store.get_workspace_state(request.state.user_id)
        return compute_visa_probability(workspace, overrides=body)

    @app.post("/api/discover", tags=["discovery"])
    async def api_discover(
        request: Request,
        body: DiscoverArgs,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return dispatch_tool(
            store,
            request.state.user_id,
            "discover_universities_and_faculty",
            body.model_dump(),
        )

    @app.post("/api/chat", tags=["chat"])
    async def api_chat(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        """Prompt-injection-hardened Copilot Chat with live search & tenant session context."""
        from app.chat import ChatRateLimitError, ChatRequest, run_copilot_chat

        try:
            raw = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON request body.")
        try:
            parsed = ChatRequest.model_validate(raw)
        except ValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail=exc.errors(include_url=False, include_context=False)[:3],
            ) from exc
        try:
            return run_copilot_chat(store, request.state.user_id, parsed)
        except ChatRateLimitError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc

    @app.post("/api/quickstart/seed", tags=["state"])
    async def api_quickstart_seed(
        request: Request,
        force: bool = Query(default=False),
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        return store.seed_quickstart_defaults(request.state.user_id, force=force)

    def _sync_info(workspace: dict[str, Any]) -> dict[str, Any]:
        """Compact change marker so the dashboard can detect edits made from Gemini (and vice versa)."""
        hist = workspace.get("tables", {}).get("activity_history", []) or []
        latest = max(hist, key=lambda h: h.get("created_at") or "", default=None)
        prof = workspace.get("student_profile") or {}
        source = "web"
        if latest:
            try:
                import json as _json

                source = _json.loads(latest.get("metadata_json") or "{}").get("source", "web")
            except Exception:
                source = "web"
        return {
            "version": f"{len(hist)}|{(latest or {}).get('id', '')}|{prof.get('updated_at', '')}",
            "last_change": (
                {
                    "summary": latest.get("summary"),
                    "entity_type": latest.get("entity_type"),
                    "created_at": latest.get("created_at"),
                    "source": source,
                }
                if latest
                else None
            ),
        }

    @app.get("/api/workspace", tags=["state"])
    async def api_workspace(
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        """Full tenant workspace + sync marker; shared by the web dashboard and Gemini (MCP)."""
        workspace = store.get_workspace_state(request.state.user_id)
        return {"workspace": workspace, "sync": _sync_info(workspace)}

    @app.post("/api/tool/{tool_name}", tags=["state"])
    async def api_run_tool(
        tool_name: str,
        request: Request,
        store: GradVisaStore = Depends(_get_store),
    ) -> dict[str, Any]:
        """Run one of the grouped MCP tools from the web UI (same code path Gemini uses)."""
        if tool_name not in GROUPED_TOOL_NAMES:
            raise HTTPException(status_code=404, detail=f"Unknown tool: {tool_name}")
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Tool arguments must be a JSON object.")
        try:
            return dispatch_tool(store, request.state.user_id, tool_name, body)
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.errors(include_url=False, include_context=False)[:3]) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Not found: {exc}") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/", include_in_schema=False)
    @app.get("/dashboard", include_in_schema=False)
    async def dashboard_page() -> FileResponse:
        if not DASHBOARD_HTML.exists():
            raise HTTPException(status_code=404, detail="Dashboard template missing.")
        return FileResponse(DASHBOARD_HTML, headers={"Cache-Control": "no-cache, must-revalidate"})

    return app


app = create_app()
