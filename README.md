# Grad & Visa Remote MCP Server

A globally accessible, multi-user **Streamable HTTP MCP Server** built with FastAPI, PostgreSQL (Azure Entra Managed Identity or standard URL) / SQLite fallback, **built-in OAuth 2.1 (PKCE `S256` + RFC 9728 + RFC 8414 + RFC 7591 DCR + RS256 JWKS)**, and strict per-user tenant isolation. Designed for managing U.S. graduate school admissions and F-1 visa preparation from Gemini Connectors (`+ Custom`), Claude, or any MCP-compatible client.

## Live Public Deployment (Azure for Students)

- **Dashboard:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/
- **Remote MCP URL:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/mcp`
- **Privacy Policy:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/privacy
- **Terms of Service:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/terms
- **OAuth Resource Metadata (RFC 9728):** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/.well-known/oauth-protected-resource

See [docs/OAUTH_AND_GEMINI_CONNECT.md](docs/OAUTH_AND_GEMINI_CONNECT.md) for connecting from Gemini Connectors (`+ Custom`).

## Features

- **Remote Streamable HTTP MCP Endpoint (`/mcp`):** JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`, `ping`, notifications) with optional SSE response mode.
- **Global Multi-User OAuth 2.1 Compliance (`app/oauth.py`):**
  - RFC 9728 Protected Resource Metadata (`/.well-known/oauth-protected-resource` & `/mcp` variant) + `WWW-Authenticate` `401` challenge.
  - RFC 8414 / OIDC Discovery (`/.well-known/oauth-authorization-server` & `/.well-known/openid-configuration`).
  - RFC 7591 Dynamic Client Registration (`/oauth/register`) enforcing strict HTTPS/localhost redirect URIs.
  - Mandatory PKCE `S256`, CSRF-protected Sign In / Sign Up (`scrypt`), explicit consent, RS256 JWTs (`/oauth/jwks`), rotating refresh tokens with family replay protection, and RFC 7009 revocation (`/oauth/revoke`).
  - Pre-seeded public Gemini client (`gemini-connector-default`) for `https://vertexaisearch.cloud.google.com/oauth-redirect`.
- **Privacy & Security Compliance (`app/compliance.py` & `app/main.py`):**
  - Public `/privacy` and `/terms` pages.
  - Per-user data export (`GET /api/state/export`), workspace erasure (`DELETE /api/account/data`), and full account deletion (`DELETE /api/account`).
  - Security headers (`HSTS`, `nosniff`, `DENY`, `no-referrer`, `no-store`), spec-compliant CORS, and per-IP OAuth rate limiting.
- **Strict Per-User Tenant Isolation (`app/db.py`):** Every table is scoped by authenticated `user_id` with automatic timestamped `activity_history` logging on every mutation. Supports SQLite, PostgreSQL URLs, and passwordless Azure Database for PostgreSQL via Entra Managed Identity (`POSTGRES_AZURE_IAM_AUTH=true`).
- **15 MCP Tools (`app/tools.py`):**
  - Overview: `dashboard_get_overview`
  - Universities: `university_list`, `university_upsert`
  - Email Drafts (Human-in-the-loop gated): `draft_create`, `draft_edit`, `draft_approve` (marks approved/ready **without** silently sending email; editing resets approval)
  - Documents: `document_list`, `document_update`
  - Incoming Replies: `reply_log`, `reply_list`
  - Future Tasks: `task_list`, `task_upsert`
  - Audit Log: `history_list`
  - F-1 Visa Mock Prep: `visa_mock_question`, `visa_answer_save`
- **Interactive Dashboard & Portable Skill:** `web/dashboard.html` served at `/` (with browser PKCE sign-in, copyable MCP URL, JSON backup/restore, and data deletion) plus clean `skill/SKILL.md`.

## Quickstart (Local)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload --port 8080
```

- Health check: `http://localhost:8080/health`
- Dashboard UI: `http://localhost:8080/`
- MCP endpoint: `http://localhost:8080/mcp`

## Run Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Azure Container Apps Architecture (Student Instance)

- **Resource Group:** `rg-gradvisa-student-northcentralus` (`northcentralus`)
- **Container Apps Environment:** `gradvisa-env` (Consumption, scale-to-zero enabled)
- **Container App:** `grad-visa-mcp` (HTTPS-only external ingress, port `8080`, `0.25 vCPU`, `0.5 GiB RAM`, `min-replicas 0`, `max-replicas 3`)
- **Registry:** `ttstudentacr1d00.azurecr.io/grad-visa-mcp:v1` (`AcrPull` via `grad-visa-mcp-id`)
- **Database:** Dedicated `grad_visa_mcp` database on `tradetalk-student-pg-1d00.postgres.database.azure.com` owned exclusively by Entra Managed Identity `grad-visa-mcp-id` (zero access to other databases; password auth disabled)
- **Secrets:** RSA-2048 signing key stored only in Azure Container App secret `oauth-signing-key`
