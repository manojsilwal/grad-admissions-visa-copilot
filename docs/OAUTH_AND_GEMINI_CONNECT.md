# OAuth Setup & Connecting to Gemini Connectors (`+ Custom`)

This server exposes a remote **Streamable HTTP MCP** endpoint at `/mcp` with per-user tenant isolation. Every database table is partitioned by `user_id`, resolved inside `tenant_isolation_middleware` in `app/main.py`.

## 1. Local Development Modes

| `AUTH_MODE` | Behavior | Best For |
| --- | --- | --- |
| `dev` | Uses `DEV_USER_ID` (default `dev-user`). Optional `X-Dev-User-Id` header only if `ALLOW_DEV_USER_HEADER=true`. | Local single-user testing |
| `hybrid` | Validates `Authorization: Bearer <token>` if sent; otherwise falls back to `DEV_USER_ID`. | Staging |
| `oauth` | Strictly requires a valid `Authorization: Bearer <token>`. Unauthenticated calls receive HTTP `401`. | Production / multi-user |

For quick local multi-user testing without an external IdP, set:

```bash
AUTH_MODE=oauth
DEV_BEARER_TOKENS="alice-local-token:user-alice,bob-local-token:user-bob"
```

Do **not** set `DEV_BEARER_TOKENS` in production.

## 2. Production OAuth / OIDC Setup

Install the optional JWT dependency:

```bash
pip install ".[auth]"
```

Set these environment variables in Azure Container Apps, Cloud Run, or your host:

```bash
AUTH_MODE=oauth
OIDC_ISSUER=https://login.microsoftonline.com/<TENANT_ID>/v2.0
OIDC_AUDIENCE=api://<APP_CLIENT_ID>
OIDC_JWKS_URL=https://login.microsoftonline.com/<TENANT_ID>/discovery/v2.0/keys
```

Alternative providers work with the exact same `PyJWKClient` hook in `app/main.py`:

- **Google Identity:** `OIDC_ISSUER=https://accounts.google.com`, `OIDC_JWKS_URL=https://www.googleapis.com/oauth2/v3/certs`
- **Auth0:** `OIDC_ISSUER=https://<DOMAIN>/`, `OIDC_JWKS_URL=https://<DOMAIN>/.well-known/jwks.json`
- **Clerk / Keycloak / Supabase:** Point `OIDC_ISSUER` and `OIDC_JWKS_URL` to your tenant's JWKS endpoint.

## 3. Connecting in Gemini (`+ Custom` Remote MCP)

1. Deploy this server over HTTPS (for example, `https://grad-visa-mcp.example.com`).
2. Verify `/health` returns `{"status": "ok"}`.
3. In Gemini, open **Settings / Apps / Connectors -> `+ Custom`**.
4. Enter:
   - **Name:** `Grad & Visa Copilot`
   - **Remote MCP URL:** `https://grad-visa-mcp.example.com/mcp`
   - **Authentication:** OAuth (using your registered client ID/secret and scopes) or Bearer token if supported.
5. Gemini will call `initialize` and `tools/list` and discover all 15 tools:
   - `dashboard_get_overview`
   - `university_list`, `university_upsert`
   - `draft_create`, `draft_edit`, `draft_approve`
   - `document_list`, `document_update`
   - `reply_log`, `reply_list`
   - `task_list`, `task_upsert`
   - `history_list`
   - `visa_mock_question`, `visa_answer_save`

## 4. Security Checklist

- Keep `ALLOW_DEV_USER_HEADER=false` in production.
- Never store passport numbers, bank account numbers, or raw credentials in `notes` or `file_ref`.
- Use managed PostgreSQL (`DATABASE_URL=postgresql://...`) for durable multi-user storage across container restarts.
- Restrict `CORS_ORIGINS` to your dashboard and trusted origins instead of `*`.
- Enforce human review: `draft_approve` intentionally never sends outbound emails silently.
