"""Built-in OAuth 2.1 Authorization Server + RFC 9728 / RFC 8414 / RFC 7591 / RFC 7009 support."""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import logging
import re
import secrets
import threading
import time
import urllib.parse
import uuid
from collections import defaultdict, deque
from typing import Any

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from app.config import Settings
from app.db import GradVisaStore

logger = logging.getLogger("grad_visa_mcp.oauth")

SUPPORTED_SCOPES = ["mcp:read", "mcp:write"]
DEFAULT_SCOPE = "mcp:read mcp:write"
AUTH_CODE_TTL_SECONDS = 300
CSRF_COOKIE_NAME = "gv_oauth_csrf"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def resolve_public_base_url(request: Request, settings: Settings) -> str:
    """Resolve the canonical public HTTPS origin (honoring reverse-proxy headers)."""
    if settings.public_base_url:
        return settings.public_base_url.rstrip("/")
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip() or request.url.scheme
    host = request.headers.get("x-forwarded-host", "").split(",")[0].strip() or request.headers.get("host", "")
    if host:
        return f"{proto}://{host}".rstrip("/")
    return str(request.base_url).rstrip("/")


def _b64url_uint(value: int) -> str:
    length = (value.bit_length() + 7) // 8
    raw = value.to_bytes(length, byteorder="big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _pkce_s256(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def hash_password(password: str) -> str:
    """Hash a password with scrypt + 16-byte random salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${base64.b64encode(salt).decode('ascii')}${base64.b64encode(dk).decode('ascii')}"


def verify_password(password: str, stored: str) -> bool:
    """Verify a password against a stored scrypt hash in constant time."""
    try:
        scheme, n_s, r_s, p_s, salt_b64, dk_b64 = stored.split("$", 5)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def validate_redirect_uri(uri: str) -> bool:
    """Allow strict HTTPS redirect URIs or http://localhost / http://127.0.0.1 for local dev."""
    if not isinstance(uri, str) or not uri or len(uri) > 1024:
        return False
    if any(ch.isspace() for ch in uri) or "*" in uri:
        return False
    parsed = urllib.parse.urlparse(uri)
    if parsed.fragment:
        return False
    if parsed.scheme == "https" and parsed.hostname:
        return True
    if parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
        return True
    return False


def _filter_scopes(requested: str | None) -> str:
    if not requested:
        return DEFAULT_SCOPE
    chosen = [s for s in requested.split() if s in SUPPORTED_SCOPES]
    return " ".join(dict.fromkeys(chosen)) if chosen else DEFAULT_SCOPE


class SlidingWindowRateLimiter:
    """Thread-safe per-IP sliding-window rate limiter for OAuth endpoints."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class OAuthKeyManager:
    """Manages RS256 signing keypair for JWT access tokens and JWKS publication."""

    def __init__(self, settings: Settings) -> None:
        self.key_id = settings.oauth_signing_key_id or "grad-visa-key-1"
        if settings.oauth_signing_private_key_pem:
            self._private_key = serialization.load_pem_private_key(
                settings.oauth_signing_private_key_pem.encode("utf-8"),
                password=None,
            )
            self.ephemeral = False
        else:
            if settings.auth_mode == "oauth":
                logger.warning(
                    "OAUTH_SIGNING_PRIVATE_KEY_PEM is not set in AUTH_MODE=oauth; "
                    "generated ephemeral RSA key (tokens will not survive container restarts)."
                )
            self._private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            self.ephemeral = True

        self._public_key = self._private_key.public_key()
        self._private_pem = self._private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        self._public_pem = self._public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

    def jwks_document(self) -> dict[str, Any]:
        nums = self._public_key.public_numbers()
        return {
            "keys": [
                {
                    "kty": "RSA",
                    "use": "sig",
                    "alg": "RS256",
                    "kid": self.key_id,
                    "n": _b64url_uint(nums.n),
                    "e": _b64url_uint(nums.e),
                }
            ]
        }

    def sign_access_token(
        self,
        *,
        user_id: str,
        client_id: str,
        scope: str,
        issuer: str,
        audience: str,
        ttl_seconds: int,
    ) -> tuple[str, str, int]:
        now = int(time.time())
        exp = now + ttl_seconds
        jti = uuid.uuid4().hex
        payload = {
            "iss": issuer,
            "sub": user_id,
            "aud": audience,
            "client_id": client_id,
            "scope": scope,
            "iat": now,
            "exp": exp,
            "jti": jti,
        }
        token = jwt.encode(
            payload,
            self._private_pem,
            algorithm="RS256",
            headers={"kid": self.key_id},
        )
        return token, jti, exp

    def verify_local_access_token(
        self,
        token: str,
        *,
        expected_issuer: str,
        expected_audiences: list[str],
    ) -> dict[str, Any] | None:
        try:
            claims = jwt.decode(
                token,
                self._public_pem,
                algorithms=["RS256"],
                issuer=expected_issuer,
                audience=expected_audiences,
                options={"require": ["exp", "iss", "sub"]},
            )
            return dict(claims)
        except Exception:
            return None

    def decode_unverified_expiry(self, token: str) -> tuple[str | None, int | None]:
        """Extract jti and exp after verifying signature (ignoring expiration)."""
        try:
            claims = jwt.decode(
                token,
                self._public_pem,
                algorithms=["RS256"],
                options={"verify_aud": False, "verify_iss": False, "verify_exp": False},
            )
            return claims.get("jti"), int(claims.get("exp", int(time.time()) + 3600))
        except Exception:
            return None, None


def _oauth_error_redirect(redirect_uri: str, error: str, description: str, state: str = "") -> RedirectResponse:
    params: dict[str, str] = {"error": error, "error_description": description}
    if state:
        params["state"] = state
    sep = "&" if "?" in redirect_uri else "?"
    return RedirectResponse(url=f"{redirect_uri}{sep}{urllib.parse.urlencode(params)}", status_code=302)


def _render_authorize_page(
    *,
    client_name: str,
    client_id: str,
    redirect_uri: str,
    scope: str,
    state: str,
    code_challenge: str,
    code_challenge_method: str,
    resource: str,
    csrf_token: str,
    allow_signup: bool,
    error_message: str = "",
    initial_mode: str = "signin",
) -> str:
    esc = html.escape
    err_html = f'<div class="error" role="alert" aria-live="assertive">{esc(error_message)}</div>' if error_message else ""
    scope_items = "".join(
        f"<li><strong>{esc(s)}</strong> — "
        + (
            "Read your universities, drafts, documents, replies, tasks, and visa prep history"
            if s == "mcp:read"
            else "Create and update records, save mock visa answers, and mark drafts approved (never sends emails silently)"
        )
        + "</li>"
        for s in scope.split()
    )
    signup_option = (
        '<button type="button" id="tabSignup" class="tab" role="tab" aria-selected="false" onclick="setMode(\'signup\')">Create Account</button>'
        if allow_signup
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Authorize — Grad &amp; Visa Copilot</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 24px 16px;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      background: #f6f7fb; color: #151833; line-height: 1.5;
    }}
    button:focus-visible, a:focus-visible, input:focus-visible {{ outline: 2px solid #4646d8; outline-offset: 2px; }}
    .card {{
      max-width: 460px; margin: 24px auto; background: #fff;
      border: 1px solid #dce0ef; border-radius: 16px; padding: 28px 24px;
      box-shadow: 0 1px 2px rgba(21, 24, 51, 0.04);
    }}
    h1 {{ font-size: 1.3rem; font-weight: 700; letter-spacing: -0.02em; margin: 0 0 6px; }}
    .sub {{ color: #51577a; font-size: 0.9rem; margin: 0 0 16px; }}
    .error {{
      background: #ffe3e2; color: #9c1c1a; border: 1px solid #f7c0be;
      border-radius: 10px; padding: 10px 12px; font-size: 0.86rem; margin-bottom: 14px;
    }}
    .tabs {{ display: flex; gap: 6px; margin-bottom: 14px; background: #eef0f7; padding: 4px; border-radius: 10px; }}
    .tab {{
      flex: 1; min-height: 40px; padding: 8px 10px; border: 0; border-radius: 8px;
      background: transparent; color: #51577a; font-size: 0.86rem; cursor: pointer; font-weight: 600;
    }}
    .tab.active {{ background: #4646d8; color: #fff; }}
    label {{ display: block; font-size: 0.84rem; font-weight: 600; color: #151833; margin: 12px 0 4px; }}
    input[type="email"], input[type="password"], input[type="text"] {{
      width: 100%; min-height: 44px; padding: 10px 12px; border: 1px solid #cbd2e6; border-radius: 10px; font-size: 0.92rem; color: #151833; background: #fff;
    }}
    .scopes {{
      background: #f6f7fb; border: 1px solid #dce0ef; border-radius: 10px;
      padding: 12px 14px; margin: 16px 0; font-size: 0.84rem; color: #151833;
    }}
    .scopes ul {{ margin: 6px 0 0 18px; padding: 0; }}
    .actions {{ display: flex; gap: 10px; margin-top: 16px; }}
    button.primary {{
      flex: 1; min-height: 44px; background: #4646d8; color: #fff; border: none;
      border-radius: 10px; padding: 10px 14px; font-size: 0.92rem; font-weight: 600; cursor: pointer;
    }}
    button.secondary {{
      min-height: 44px; background: #fff; color: #151833; border: 1px solid #cbd2e6;
      border-radius: 10px; padding: 10px 16px; font-size: 0.92rem; font-weight: 600; cursor: pointer;
    }}
    .note {{ font-size: 0.8rem; color: #51577a; margin-top: 16px; line-height: 1.5; }}
    .note code {{ font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.78rem; background: #eef0f7; padding: 2px 6px; border-radius: 6px; overflow-wrap: anywhere; word-break: break-word; display: inline-block; max-width: 100%; }}
    .note a {{ color: #4646d8; font-weight: 600; text-decoration: none; padding: 4px 2px; display: inline-block; }}
    .note a:hover {{ text-decoration: underline; }}
    .hidden {{ display: none; }}
  </style>
</head>
<body>
  <main class="card">
    <h1>Grad &amp; Visa Copilot</h1>
    <p class="sub"><strong>{esc(client_name)}</strong> is requesting access to your isolated application workspace.</p>
    {err_html}
    <div class="tabs" role="tablist" aria-label="Account mode">
      <button type="button" id="tabSignin" class="tab" role="tab" aria-selected="true" onclick="setMode('signin')">Sign In</button>
      {signup_option}
    </div>
    <form method="post" action="/oauth/authorize">
      <input type="hidden" name="csrf_token" value="{esc(csrf_token)}" />
      <input type="hidden" name="mode" id="modeField" value="{esc(initial_mode)}" />
      <input type="hidden" name="client_id" value="{esc(client_id)}" />
      <input type="hidden" name="redirect_uri" value="{esc(redirect_uri)}" />
      <input type="hidden" name="scope" value="{esc(scope)}" />
      <input type="hidden" name="state" value="{esc(state)}" />
      <input type="hidden" name="code_challenge" value="{esc(code_challenge)}" />
      <input type="hidden" name="code_challenge_method" value="{esc(code_challenge_method)}" />
      <input type="hidden" name="resource" value="{esc(resource)}" />

      <div id="nameGroup" class="{'hidden' if initial_mode != 'signup' else ''}">
        <label for="display_name">Display Name (optional)</label>
        <input type="text" id="display_name" name="display_name" placeholder="e.g. Alex" autocomplete="name" />
      </div>

      <label for="email">Email</label>
      <input type="email" id="email" name="email" required autocomplete="email" />

      <label for="password">Password <span id="pwHint" class="{'hidden' if initial_mode != 'signup' else ''}">(min 10 characters)</span></label>
      <input type="password" id="password" name="password" required autocomplete="current-password" />

      <div class="scopes">
        <strong>Requested permissions:</strong>
        <ul>{scope_items}</ul>
      </div>

      <div class="actions">
        <button type="submit" name="decision" value="approve" id="approveBtn" class="primary">Sign In &amp; Authorize</button>
        <button type="submit" name="decision" value="deny" class="secondary" formnovalidate>Deny</button>
      </div>
    </form>
    <p class="note">
      Redirect: <code>{esc(urllib.parse.urlparse(redirect_uri).netloc or redirect_uri)}</code><br />
      Do not enter passport numbers or bank account numbers in notes. Organizational aid only — not legal or immigration advice.
      See <a href="/privacy" target="_blank" rel="noopener noreferrer">Privacy Policy</a> &amp; <a href="/terms" target="_blank" rel="noopener noreferrer">Terms</a>.
    </p>
  </main>
  <script>
    function setMode(mode) {{
      document.getElementById('modeField').value = mode;
      const isSignup = mode === 'signup';
      const tabSi = document.getElementById('tabSignin');
      tabSi.classList.toggle('active', !isSignup);
      tabSi.setAttribute('aria-selected', String(!isSignup));
      const tabSu = document.getElementById('tabSignup');
      if (tabSu) {{
        tabSu.classList.toggle('active', isSignup);
        tabSu.setAttribute('aria-selected', String(isSignup));
      }}
      const approveBtn = document.getElementById('approveBtn');
      if (approveBtn) approveBtn.textContent = isSignup ? 'Create Account & Authorize' : 'Sign In & Authorize';
      document.getElementById('nameGroup').classList.toggle('hidden', !isSignup);
      document.getElementById('pwHint').classList.toggle('hidden', !isSignup);
      document.getElementById('password').setAttribute('autocomplete', isSignup ? 'new-password' : 'current-password');
    }}
    setMode('{esc(initial_mode)}');
  </script>
</body>
</html>"""


def _no_store_json(content: dict[str, Any], status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        content=content,
        status_code=status_code,
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )


def _extract_basic_auth(auth_header: str) -> tuple[str, str] | None:
    if not auth_header.lower().startswith("basic "):
        return None
    try:
        decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
        if ":" not in decoded:
            return None
        cid, csec = decoded.split(":", 1)
        return urllib.parse.unquote(cid), urllib.parse.unquote(csec)
    except Exception:
        return None


def _parse_token_request(raw_body: bytes, content_type: str) -> dict[str, str]:
    import json

    if "application/json" in content_type.lower():
        data = json.loads(raw_body.decode("utf-8") or "{}")
        return {str(k): str(v) for k, v in data.items() if v is not None}
    parsed = urllib.parse.parse_qs(raw_body.decode("utf-8"), keep_blank_values=True)
    return {k: v[0] for k, v in parsed.items() if v}


oauth_router = APIRouter(tags=["oauth"])
_rate_limiter = SlidingWindowRateLimiter()


def reset_rate_limiter() -> None:
    """Clear in-memory rate-limit counters (useful in test suites)."""
    _rate_limiter._buckets.clear()


@oauth_router.get("/.well-known/oauth-protected-resource")
@oauth_router.get("/.well-known/oauth-protected-resource/mcp")
async def oauth_protected_resource_metadata(request: Request) -> JSONResponse:
    settings: Settings = request.app.state.settings
    base = resolve_public_base_url(request, settings)
    return JSONResponse(
        {
            "resource": f"{base}/mcp",
            "authorization_servers": [base],
            "scopes_supported": SUPPORTED_SCOPES,
            "bearer_methods_supported": ["header"],
            "resource_documentation": f"{base}/privacy",
        }
    )


@oauth_router.get("/.well-known/oauth-authorization-server")
@oauth_router.get("/.well-known/openid-configuration")
async def oauth_authorization_server_metadata(request: Request) -> JSONResponse:
    settings: Settings = request.app.state.settings
    base = resolve_public_base_url(request, settings)
    return JSONResponse(
        {
            "issuer": base,
            "authorization_endpoint": f"{base}/oauth/authorize",
            "token_endpoint": f"{base}/oauth/token",
            "registration_endpoint": f"{base}/oauth/register",
            "revocation_endpoint": f"{base}/oauth/revoke",
            "jwks_uri": f"{base}/oauth/jwks",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
            "revocation_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
            "registration_endpoint_auth_methods_supported": ["none"],
            "scopes_supported": SUPPORTED_SCOPES,
            "service_documentation": f"{base}/terms",
        }
    )


@oauth_router.get("/oauth/jwks")
async def oauth_jwks(request: Request) -> JSONResponse:
    keys: OAuthKeyManager = request.app.state.oauth_keys
    return JSONResponse(keys.jwks_document())


@oauth_router.post("/oauth/register")
async def oauth_register(request: Request) -> JSONResponse:
    """RFC 7591 Dynamic Client Registration for MCP clients (Gemini, Claude, etc.)."""
    if not _rate_limiter.allow(f"reg:{_client_ip(request)}", limit=20, window_seconds=60):
        return _no_store_json(
            {"error": "rate_limit_exceeded", "error_description": "Too many client registrations."},
            status_code=429,
        )

    store: GradVisaStore = request.app.state.store
    try:
        body = await request.json()
    except Exception:
        return _no_store_json(
            {"error": "invalid_client_metadata", "error_description": "Invalid JSON payload."},
            status_code=400,
        )

    if not isinstance(body, dict):
        return _no_store_json(
            {"error": "invalid_client_metadata", "error_description": "Expected JSON object."},
            status_code=400,
        )

    redirect_uris = body.get("redirect_uris")
    if not isinstance(redirect_uris, list) or not redirect_uris:
        return _no_store_json(
            {"error": "invalid_redirect_uri", "error_description": "At least one redirect_uri is required."},
            status_code=400,
        )
    if not all(validate_redirect_uri(u) for u in redirect_uris):
        return _no_store_json(
            {
                "error": "invalid_redirect_uri",
                "error_description": "Redirect URIs must use HTTPS (or http://localhost for local dev) without wildcards or fragments.",
            },
            status_code=400,
        )

    client_name = str(body.get("client_name") or "MCP Client")[:120]
    auth_method = str(body.get("token_endpoint_auth_method") or "none")
    if auth_method not in {"none", "client_secret_post", "client_secret_basic"}:
        auth_method = "none"

    grant_types = body.get("grant_types") or ["authorization_code", "refresh_token"]
    if not isinstance(grant_types, list):
        grant_types = ["authorization_code", "refresh_token"]
    grant_types = [g for g in grant_types if g in {"authorization_code", "refresh_token"}] or ["authorization_code"]

    response_types = ["code"]
    scope = _filter_scopes(body.get("scope"))

    client_id = f"gvc_{secrets.token_urlsafe(18)}"
    client_secret = ""
    client_secret_hash = ""
    if auth_method != "none":
        client_secret = f"gvs_{secrets.token_urlsafe(32)}"
        client_secret_hash = _sha256_hex(client_secret)

    store.register_oauth_client(
        client_id=client_id,
        client_secret_hash=client_secret_hash,
        client_name=client_name,
        redirect_uris=redirect_uris,
        grant_types=grant_types,
        response_types=response_types,
        token_endpoint_auth_method=auth_method,
        scope=scope,
    )

    resp: dict[str, Any] = {
        "client_id": client_id,
        "client_id_issued_at": int(time.time()),
        "client_name": client_name,
        "redirect_uris": redirect_uris,
        "grant_types": grant_types,
        "response_types": response_types,
        "token_endpoint_auth_method": auth_method,
        "scope": scope,
    }
    if client_secret:
        resp["client_secret"] = client_secret
        resp["client_secret_expires_at"] = 0

    return _no_store_json(resp, status_code=201)


@oauth_router.get("/oauth/authorize")
async def oauth_authorize_get(request: Request):
    settings: Settings = request.app.state.settings
    store: GradVisaStore = request.app.state.store
    q = request.query_params

    client_id = q.get("client_id", "").strip()
    redirect_uri = q.get("redirect_uri", "").strip()
    response_type = q.get("response_type", "").strip()
    scope = _filter_scopes(q.get("scope"))
    state = q.get("state", "")
    code_challenge = q.get("code_challenge", "").strip()
    code_challenge_method = q.get("code_challenge_method", "").strip()
    resource = q.get("resource", "").strip()

    client = store.get_oauth_client(client_id)
    if not client:
        return JSONResponse({"error": "invalid_client", "error_description": "Unknown client_id."}, status_code=400)
    if redirect_uri not in client["redirect_uris"]:
        return JSONResponse(
            {"error": "invalid_redirect_uri", "error_description": "redirect_uri does not match registered client."},
            status_code=400,
        )
    if response_type != "code":
        return _oauth_error_redirect(redirect_uri, "unsupported_response_type", "Only response_type=code is supported.", state)
    if not code_challenge or code_challenge_method != "S256":
        return _oauth_error_redirect(
            redirect_uri,
            "invalid_request",
            "PKCE with code_challenge_method=S256 is required.",
            state,
        )

    csrf_token = secrets.token_urlsafe(24)
    html_body = _render_authorize_page(
        client_name=client["client_name"],
        client_id=client_id,
        redirect_uri=redirect_uri,
        scope=scope,
        state=state,
        code_challenge=code_challenge,
        code_challenge_method=code_challenge_method,
        resource=resource,
        csrf_token=csrf_token,
        allow_signup=settings.oauth_allow_signup,
    )
    resp = HTMLResponse(content=html_body, headers={"Cache-Control": "no-store"})
    is_https = resolve_public_base_url(request, settings).startswith("https://")
    resp.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=900,
        path="/oauth/authorize",
    )
    return resp


@oauth_router.post("/oauth/authorize")
async def oauth_authorize_post(request: Request):
    if not _rate_limiter.allow(f"auth:{_client_ip(request)}", limit=30, window_seconds=60):
        return JSONResponse(
            {"error": "rate_limit_exceeded", "error_description": "Too many authorization attempts."},
            status_code=429,
        )

    settings: Settings = request.app.state.settings
    store: GradVisaStore = request.app.state.store
    form = await request.form()

    csrf_form = str(form.get("csrf_token") or "")
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
    client_id = str(form.get("client_id") or "").strip()
    redirect_uri = str(form.get("redirect_uri") or "").strip()
    scope = _filter_scopes(str(form.get("scope") or ""))
    state = str(form.get("state") or "")
    code_challenge = str(form.get("code_challenge") or "").strip()
    code_challenge_method = str(form.get("code_challenge_method") or "").strip()
    resource = str(form.get("resource") or "").strip()
    mode = str(form.get("mode") or "signin").strip()
    decision = str(form.get("decision") or "deny").strip()
    email = str(form.get("email") or "").strip().lower()
    password = str(form.get("password") or "")
    display_name = str(form.get("display_name") or "").strip()

    client = store.get_oauth_client(client_id)
    if not client or redirect_uri not in client["redirect_uris"]:
        return JSONResponse({"error": "invalid_request", "error_description": "Invalid client or redirect_uri."}, status_code=400)
    if not code_challenge or code_challenge_method != "S256":
        return _oauth_error_redirect(redirect_uri, "invalid_request", "PKCE S256 is required.", state)

    if not csrf_form or not csrf_cookie or not hmac.compare_digest(csrf_form, csrf_cookie):
        return JSONResponse({"error": "invalid_request", "error_description": "CSRF validation failed."}, status_code=403)

    if decision != "approve":
        resp = _oauth_error_redirect(redirect_uri, "access_denied", "User denied access.", state)
        resp.delete_cookie(CSRF_COOKIE_NAME, path="/oauth/authorize")
        return resp

    def _rerender(msg: str) -> HTMLResponse:
        body = _render_authorize_page(
            client_name=client["client_name"],
            client_id=client_id,
            redirect_uri=redirect_uri,
            scope=scope,
            state=state,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
            resource=resource,
            csrf_token=csrf_cookie,
            allow_signup=settings.oauth_allow_signup,
            error_message=msg,
            initial_mode=mode if mode in {"signin", "signup"} else "signin",
        )
        return HTMLResponse(content=body, status_code=400, headers={"Cache-Control": "no-store"})

    if not _EMAIL_RE.match(email):
        return _rerender("Please enter a valid email address.")

    if mode == "signup":
        if not settings.oauth_allow_signup:
            return _rerender("New account sign-ups are currently disabled.")
        if len(password) < 10:
            return _rerender("Password must be at least 10 characters long.")
        try:
            user = store.create_oauth_user(
                email=email,
                password_hash=hash_password(password),
                display_name=display_name,
            )
            if settings.auto_seed_quickstart:
                store.seed_quickstart_defaults(user["id"], force=False)
        except ValueError as exc:
            return _rerender(str(exc))
    else:
        user = store.get_oauth_user_by_email(email)
        if not user or not verify_password(password, user["password_hash"]):
            return _rerender("Invalid email or password.")

    raw_code = f"gvc_code_{secrets.token_urlsafe(32)}"
    base = resolve_public_base_url(request, settings)
    effective_resource = resource or f"{base}/mcp"
    store.create_auth_code(
        code_hash=_sha256_hex(raw_code),
        client_id=client_id,
        user_id=user["id"],
        redirect_uri=redirect_uri,
        scope=scope,
        code_challenge=code_challenge,
        code_challenge_method=code_challenge_method,
        resource=effective_resource,
        expires_at=int(time.time()) + AUTH_CODE_TTL_SECONDS,
    )

    params = {"code": raw_code}
    if state:
        params["state"] = state
    sep = "&" if "?" in redirect_uri else "?"
    resp = RedirectResponse(url=f"{redirect_uri}{sep}{urllib.parse.urlencode(params)}", status_code=302)
    resp.delete_cookie(CSRF_COOKIE_NAME, path="/oauth/authorize")
    return resp


@oauth_router.post("/oauth/token")
async def oauth_token(request: Request) -> JSONResponse:
    if not _rate_limiter.allow(f"tok:{_client_ip(request)}", limit=40, window_seconds=60):
        return _no_store_json(
            {"error": "rate_limit_exceeded", "error_description": "Too many token requests."},
            status_code=429,
        )

    settings: Settings = request.app.state.settings
    store: GradVisaStore = request.app.state.store
    keys: OAuthKeyManager = request.app.state.oauth_keys

    try:
        raw_body = await request.body()
        params = _parse_token_request(raw_body, request.headers.get("content-type", ""))
    except Exception:
        return _no_store_json({"error": "invalid_request", "error_description": "Malformed token request."}, status_code=400)

    basic = _extract_basic_auth(request.headers.get("authorization", ""))
    client_id = (basic[0] if basic else params.get("client_id", "")).strip()
    client_secret = (basic[1] if basic else params.get("client_secret", "")).strip()
    grant_type = params.get("grant_type", "").strip()

    client = store.get_oauth_client(client_id)
    if not client:
        return _no_store_json({"error": "invalid_client", "error_description": "Unknown client_id."}, status_code=401)

    if client["token_endpoint_auth_method"] != "none":
        if not client_secret or not hmac.compare_digest(_sha256_hex(client_secret), client["client_secret_hash"]):
            return _no_store_json({"error": "invalid_client", "error_description": "Invalid client credentials."}, status_code=401)

    base = resolve_public_base_url(request, settings)
    now = int(time.time())

    if grant_type == "authorization_code":
        code = params.get("code", "").strip()
        redirect_uri = params.get("redirect_uri", "").strip()
        code_verifier = params.get("code_verifier", "").strip()
        if not code or not code_verifier:
            return _no_store_json(
                {"error": "invalid_request", "error_description": "code and code_verifier are required."},
                status_code=400,
            )

        rec = store.consume_auth_code(_sha256_hex(code))
        if not rec:
            return _no_store_json(
                {"error": "invalid_grant", "error_description": "Authorization code is invalid, expired, or already used."},
                status_code=400,
            )
        if rec["client_id"] != client_id:
            return _no_store_json(
                {"error": "invalid_grant", "error_description": "client_id mismatch."},
                status_code=400,
            )
        if redirect_uri and redirect_uri != rec["redirect_uri"]:
            return _no_store_json(
                {"error": "invalid_grant", "error_description": "redirect_uri mismatch."},
                status_code=400,
            )

        try:
            computed = _pkce_s256(code_verifier)
        except Exception:
            return _no_store_json({"error": "invalid_grant", "error_description": "Invalid code_verifier encoding."}, status_code=400)
        if not hmac.compare_digest(computed, rec["code_challenge"]):
            return _no_store_json(
                {"error": "invalid_grant", "error_description": "PKCE code_verifier check failed."},
                status_code=400,
            )

        audience = rec["resource"] or f"{base}/mcp"
        access_token, _jti, _exp = keys.sign_access_token(
            user_id=rec["user_id"],
            client_id=client_id,
            scope=rec["scope"],
            issuer=base,
            audience=audience,
            ttl_seconds=settings.oauth_access_token_ttl_seconds,
        )
        raw_refresh = f"gvr_{secrets.token_urlsafe(36)}"
        store.create_refresh_token(
            token_hash=_sha256_hex(raw_refresh),
            family_id=f"fam_{uuid.uuid4().hex[:16]}",
            client_id=client_id,
            user_id=rec["user_id"],
            scope=rec["scope"],
            resource=audience,
            expires_at=now + settings.oauth_refresh_token_ttl_seconds,
        )
        return _no_store_json(
            {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": settings.oauth_access_token_ttl_seconds,
                "refresh_token": raw_refresh,
                "scope": rec["scope"],
            }
        )

    if grant_type == "refresh_token":
        old_refresh = params.get("refresh_token", "").strip()
        if not old_refresh:
            return _no_store_json({"error": "invalid_request", "error_description": "refresh_token is required."}, status_code=400)
        new_refresh = f"gvr_{secrets.token_urlsafe(36)}"
        rotated = store.rotate_refresh_token(
            old_token_hash=_sha256_hex(old_refresh),
            new_token_hash=_sha256_hex(new_refresh),
            new_expires_at=now + settings.oauth_refresh_token_ttl_seconds,
        )
        if not rotated or rotated["client_id"] != client_id:
            return _no_store_json(
                {"error": "invalid_grant", "error_description": "Refresh token is invalid, expired, or revoked."},
                status_code=400,
            )

        audience = rotated["resource"] or f"{base}/mcp"
        access_token, _jti, _exp = keys.sign_access_token(
            user_id=rotated["user_id"],
            client_id=client_id,
            scope=rotated["scope"],
            issuer=base,
            audience=audience,
            ttl_seconds=settings.oauth_access_token_ttl_seconds,
        )
        return _no_store_json(
            {
                "access_token": access_token,
                "token_type": "Bearer",
                "expires_in": settings.oauth_access_token_ttl_seconds,
                "refresh_token": new_refresh,
                "scope": rotated["scope"],
            }
        )

    return _no_store_json(
        {"error": "unsupported_grant_type", "error_description": "Supported: authorization_code, refresh_token."},
        status_code=400,
    )


@oauth_router.post("/oauth/revoke")
async def oauth_revoke(request: Request) -> JSONResponse:
    """RFC 7009 token revocation endpoint (always returns 200 for valid syntax)."""
    store: GradVisaStore = request.app.state.store
    keys: OAuthKeyManager = request.app.state.oauth_keys
    try:
        raw_body = await request.body()
        params = _parse_token_request(raw_body, request.headers.get("content-type", ""))
    except Exception:
        return _no_store_json({"error": "invalid_request"}, status_code=400)

    token = params.get("token", "").strip()
    if token:
        if not store.revoke_refresh_token(_sha256_hex(token)):
            jti, exp = keys.decode_unverified_expiry(token)
            if jti and exp:
                store.revoke_jti(jti, exp)
    return _no_store_json({"status": "ok"})
