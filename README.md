# Grad & Visa Remote MCP Server

A standalone, multi-user **Streamable HTTP MCP Server** built with FastAPI, SQLite (drop-in PostgreSQL via `DATABASE_URL`), and strict per-user tenant isolation. Designed for managing U.S. graduate school admissions and F-1 visa preparation from Gemini Connectors (`+ Custom`) or any MCP-compatible client.

## Features

- **Remote Streamable HTTP MCP Endpoint (`/mcp`):** JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`, `ping`, notifications) with optional SSE response mode.
- **Per-User Tenant Isolation:** Every table is scoped by `user_id`, resolved from the OAuth bearer token (or `DEV_USER_ID` in local `dev` mode). Cross-tenant reads, edits, approvals, and snapshot ID overwrites are blocked.
- **Persistent Multi-User Store (`app/db.py`):** SQLite by default, PostgreSQL drop-in via `DATABASE_URL`, with automatic timestamped `activity_history` logging on every mutation.
- **15 MCP Tools (`app/tools.py`):**
  - Overview: `dashboard_get_overview`
  - Universities: `university_list`, `university_upsert`
  - Email Drafts (Human-in-the-loop gated): `draft_create`, `draft_edit`, `draft_approve` (marks approved/ready **without** silently sending email; editing resets approval)
  - Documents: `document_list`, `document_update`
  - Incoming Replies: `reply_log`, `reply_list`
  - Future Tasks: `task_list`, `task_upsert`
  - Audit Log: `history_list`
  - F-1 Visa Mock Prep: `visa_mock_question`, `visa_answer_save`
- **State Snapshots & Static Dashboard:** `/api/state/export`, `/api/state/import`, and `web/dashboard.html` served at `/`.
- **Portable Agent Skill:** Clean, data-free copy of `skill/SKILL.md` ready to import into Gemini or other agent apps.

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
python3 -m unittest discover -s tests -v
```

## Create & Push to GitHub (`manojsilwal/grad-admissions-visa-copilot`)

Option A — GitHub CLI (one command):

```bash
git init -b main
git add .
git commit -m "Initial scaffold: Grad & Visa Remote MCP Server"
gh repo create manojsilwal/grad-admissions-visa-copilot --public --source=. --push
```

Option B — Standard `git push` (after creating an empty repo on GitHub):

```bash
git init -b main
git add .
git commit -m "Initial scaffold: Grad & Visa Remote MCP Server"
git remote add origin https://github.com/manojsilwal/grad-admissions-visa-copilot.git
git push -u origin main
```

## Deploy

### Azure Container Apps

```bash
az group create --name rg-grad-visa-mcp --location eastus
az containerapp up \
  --name grad-visa-mcp \
  --resource-group rg-grad-visa-mcp \
  --location eastus \
  --source . \
  --ingress external \
  --target-port 8080 \
  --env-vars \
    AUTH_MODE=oauth \
    DATABASE_URL="<YOUR_POSTGRES_URL>" \
    OIDC_ISSUER="<YOUR_OIDC_ISSUER>" \
    OIDC_AUDIENCE="<YOUR_OIDC_AUDIENCE>" \
    OIDC_JWKS_URL="<YOUR_OIDC_JWKS_URL>"
```

### Google Cloud Run

```bash
gcloud run deploy grad-visa-mcp \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "AUTH_MODE=oauth,DATABASE_URL=<YOUR_POSTGRES_URL>,OIDC_ISSUER=<YOUR_OIDC_ISSUER>,OIDC_AUDIENCE=<YOUR_OIDC_AUDIENCE>,OIDC_JWKS_URL=<YOUR_OIDC_JWKS_URL>"
```

See [docs/OAUTH_AND_GEMINI_CONNECT.md](docs/OAUTH_AND_GEMINI_CONNECT.md) for OAuth setup and registering `/mcp` inside Gemini Connectors (`+ Custom`).
