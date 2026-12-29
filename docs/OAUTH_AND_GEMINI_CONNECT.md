# OAuth 2.1 Setup, Compliance & Connecting to Gemini Connectors (`+ Custom`)

This server exposes a globally reachable, multi-user **Streamable HTTP MCP** endpoint at `/mcp` implementing the **MCP Authorization Specification (OAuth 2.1 + PKCE `S256` + RFC 9728 + RFC 8414 + RFC 7591 DCR + RFC 7009 Revocation)**.

## Live Public Endpoint (Azure for Students — North Central US)

- **Dashboard:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/`
- **Remote MCP Endpoint:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/mcp`
- **RFC 9728 Protected Resource Metadata:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/.well-known/oauth-protected-resource`
- **RFC 8414 Authorization Server Metadata:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/.well-known/oauth-authorization-server`
- **Privacy Policy:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/privacy`
- **Terms of Service:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/terms`

## 1. How Anyone Connects in Gemini (`+ Custom` Remote MCP)

1. Open **Gemini -> Settings / Apps / Connectors -> `+ Custom`**.
2. Enter:
   - **Name:** `Grad & Visa Copilot`
   - **Remote MCP URL:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/mcp`
   - **Authentication:** OAuth (auto-discovered via `/.well-known/oauth-protected-resource` & `/.well-known/oauth-authorization-server`).
     - If your client asks for a pre-registered public client ID instead of Dynamic Client Registration (`/oauth/register`):
       - **Client ID:** `gemini-connector-default`
       - **Client Secret:** *(leave blank — public PKCE `S256` client)*
       - **Redirect URI:** `https://vertexaisearch.cloud.google.com/oauth-redirect`
       - **Scopes:** `mcp:read mcp:write`
3. When prompted, click **Create Account** (with your email & a 10+ character password) or **Sign In**, review the requested scopes, and click **Authorize & Connect**.
4. Gemini discovers the **5 grouped interactive MCP tools** (all backed by the inline MCP App UI `ui://grad-visa/command-center.html`, MIME `text/html;profile=mcp-app`):
   - `open_copilot_dashboard` *(read-only, returns onboarding questions on first launch & opens the 9-tab Command Center UI)*
   - `manage_applications` *(batched: Graduate & Undergraduate initial setup profile, 8-key Undergrad Document Readiness checklist, intake season, Common App/direct vs RA/TA/GA route advisor, tailored quickstart defaults, universities, documents, tasks)*
   - `manage_communications` *(batched: draft create/edit/approve with `sent: false`, incoming replies)*
   - `practice_visa_interview` *(batched: draw timed 30–45s F-1 visa question & save readiness-scored answers)*
   - `discover_universities_and_faculty` *(read-only, open-world: live date-aware Fall/Winter/Spring/Summer intake calendar, U.S. university scanner via OpenAlex → Hipolabs → curated fallback, and real OpenAlex professor/lab scanner with zero fabricated emails)*

> **Tip:** If you connected an earlier server version, toggle the connector off/on or reconnect in Gemini Connectors so Gemini refreshes the cached 5-tool list and `ui://` resource metadata.

## 2. OAuth 2.1 Compliance Endpoints

| Endpoint | Standard | Purpose |
| --- | --- | --- |
| `GET /.well-known/oauth-protected-resource` | RFC 9728 | Declares `/mcp` resource & trusted authorization server |
| `GET /.well-known/oauth-protected-resource/mcp` | RFC 9728 | Path-specific protected resource metadata |
| `GET /.well-known/oauth-authorization-server` | RFC 8414 | Publishes OAuth endpoints, `S256` PKCE & scopes |
| `GET /.well-known/openid-configuration` | OIDC Discovery | Discovery alias for broader client compatibility |
| `GET /oauth/jwks` | RFC 7517 | RS256 public signing key set |
| `POST /oauth/register` | RFC 7591 | Dynamic Client Registration (HTTPS / localhost redirect URIs only) |
| `GET/POST /oauth/authorize` | OAuth 2.1 + PKCE | Sign in / sign up + CSRF-protected consent (`S256` required) |
| `POST /oauth/token` | OAuth 2.1 + RFC 8707 | `authorization_code` + `refresh_token` rotation with replay protection |
| `POST /oauth/revoke` | RFC 7009 | Revokes refresh token families or access token `jti` |

Unauthenticated requests to `/mcp` return `401 Unauthorized` with:
```http
WWW-Authenticate: Bearer realm="grad-visa-mcp", resource_metadata="<BASE_URL>/.well-known/oauth-protected-resource", scope="mcp:read mcp:write"
```

## 3. Authentication Modes (Local vs. Production)

| `AUTH_MODE` | Behavior | Best For |
| --- | --- | --- |
| `dev` | Uses `DEV_USER_ID` (default `dev-user`). Optional `X-Dev-User-Id` header only if `ALLOW_DEV_USER_HEADER=true`. | Local single-user testing |
| `hybrid` | Validates `Authorization: Bearer <token>` if sent; otherwise falls back to `DEV_USER_ID`. | Staging |
| `oauth` | Strictly requires a valid `Authorization: Bearer <token>` (built-in OAuth 2.1 JWT or external OIDC JWKS). | Production / public multi-user |

## 4. Security & Privacy Compliance Checklist

- **Passwordless Database Auth:** Azure Database for PostgreSQL (`grad_visa_mcp`) uses Microsoft Entra Managed Identity (`POSTGRES_AZURE_IAM_AUTH=true`) with least-privilege database ownership isolated from other apps.
- **Persistent Signing Key:** RSA-2048 private key is stored exclusively in Azure Container App Secrets (`oauth-signing-key`), never committed to git.
- **Password Security:** Salted `scrypt` hashing (`n=16384, r=8, p=1`), minimum 10-character passwords, constant-time comparisons.
- **Security Headers & CORS:** HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on `/api/*` and `/oauth/token`, and `allow_credentials=false` whenever `CORS_ORIGINS="*"`.
- **Rate Limiting:** Sliding-window per-IP limits on `/oauth/register`, `POST /oauth/authorize`, and `/oauth/token`.
- **Human-in-the-Loop Safety:** `draft_approve` marks drafts ready without ever sending external emails silently.
- **GDPR / CCPA Data Rights:**
  - Export anytime: `GET /api/state/export` (or dashboard **Download JSON**).
  - Erase workspace data: `DELETE /api/account/data` (or dashboard **Delete My Data**).
  - Erase account & tokens: `DELETE /api/account`.
- **Sensitive Identifiers:** Never store passport numbers, bank account numbers, or raw credentials in notes, drafts, or `file_ref`.
