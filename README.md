# Grad & Visa Remote MCP Server

A globally accessible, multi-user **Streamable HTTP MCP Server** with an **interactive in-chat MCP App UI** (`ui://grad-visa/command-center.html`, MIME `text/html;profile=mcp-app`), **4 grouped batch tools** (eliminating repetitive approval popups), **Fall 2027 Quickstart Defaults**, **built-in OAuth 2.1 (PKCE `S256` + RFC 9728 + RFC 8414 + RFC 7591 DCR + RS256 JWKS)**, and strict per-user tenant isolation.

## Live Public Deployment (Azure for Students)

- **Dashboard:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/
- **Remote MCP URL:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/mcp`
- **Privacy Policy:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/privacy
- **Terms of Service:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/terms
- **OAuth Resource Metadata (RFC 9728):** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/.well-known/oauth-protected-resource

See [docs/OAUTH_AND_GEMINI_CONNECT.md](docs/OAUTH_AND_GEMINI_CONNECT.md) for connecting from Gemini Connectors (`+ Custom`).

## 4 Grouped MCP Tools (Fewer Popups + Interactive UI)

All 4 tools point to `_meta.ui.resourceUri = "ui://grad-visa/command-center.html"` and return concise text summaries plus full `structuredContent.workspace` for instant inline rendering across 8 interactive tabs (**Overview**, **Universities**, **Email Drafts**, **Documents**, **Replies**, **Tasks**, **F-1 Visa Prep**, **History**):

1. **`open_copilot_dashboard`** *(read-only, `aux_pane` + `global` entrypoints)* — opens the interactive Command Center hydrated in a single call.
2. **`manage_applications`** *(batched)* — saves the Initial Setup profile (completed bachelor's degree, target U.S. Master's course, course type, and direct university-rep vs professor RA/TA/GA route with automatic eligibility guidance), optionally seeds/re-tailors quickstart defaults, adds/updates universities, updates split Admissions/Visa documents, and updates future tasks in **one single call**.
3. **`manage_communications`** *(batched)* — creates drafts, edits drafts (resetting approval), approves drafts via the human-in-the-loop gate (`sent: false`; never sends email externally), and logs incoming replies in **one single call**.
4. **`practice_visa_interview`** *(batched)* — saves F-1 visa mock interview answers (with readiness score 1–5) and/or draws the next timed 30–45s practice question.

## Initial Setup & Route Eligibility Onboarding

On first launch (`onboarding_required: true`), both the MCP tools (`open_copilot_dashboard` → `onboarding_questions`) and the UIs (`web/mcp_app.html` & `web/dashboard.html`) ask for:
- **Completed bachelor's degree** (plus optional major, GPA, and research/work experience)
- **Target U.S. Master's course & intake term** (e.g., `MS Data Science`, `MS Computer Science`, `MBA` — `Fall 2027`)
- **Course type:** thesis/research track, coursework/professional track, or open/unsure
- **Application route:** directly via university representative/portal, through professors for eligible **RA/TA/GA** assistantship roles, hybrid (both), or auto-recommend based on eligibility & course type

Saving the profile computes the recommended route, lists eligible assistantship roles, and tailors quickstart schools, drafts, tasks, and F-1 visa Q&A templates accordingly.

## Fall 2027 Quickstart Defaults

New accounts automatically receive zero-PII starter data when `AUTO_SEED_QUICKSTART=true` (and existing accounts can click **Load Quickstart** anytime):
- **9 Fall 2027 target schools** (flagging Purdue & UGA Dec 1, 2026 priority funding cutoffs and Jan 15, 2027 milestones)
- **3 starter email drafts** (faculty cold email, recommender LOR outreach, admissions funding inquiry — all `status="draft"`)
- **13 split documents** (6 Admissions packet + 7 F-1 Visa packet)
- **5 prioritized future tasks**
- **1 sample incoming reply triage entry**
- **2 starter F-1 visa mock Q&As** (`program_fit` & `funding`)

## Build & Run Locally

```bash
# Optional: rebuild single-file MCP App UI bundle
cd frontend && npm install && npm run build && cd ..

# Run server
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload --port 8080
```

## Run Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Azure Container Apps Architecture (Student Instance)

- **Resource Group:** `rg-gradvisa-student-northcentralus` (`northcentralus`)
- **Container Apps Environment:** `gradvisa-env` (Consumption, scale-to-zero enabled)
- **Container App:** `grad-visa-mcp` (`v0.4.0`, HTTPS-only external ingress, port `8080`, `AUTO_SEED_QUICKSTART=true`)
- **Registry:** `ttstudentacr1d00.azurecr.io/grad-visa-mcp:v3` (`AcrPull` via `grad-visa-mcp-id`)
- **Database:** Dedicated `grad_visa_mcp` database on `tradetalk-student-pg-1d00.postgres.database.azure.com` owned exclusively by Entra Managed Identity `grad-visa-mcp-id`
- **Secrets:** RSA-2048 signing key stored only in Azure Container App secret `oauth-signing-key`
