# Grad & Visa Remote MCP Server

A globally accessible, multi-user **Streamable HTTP MCP Server** with an **interactive in-chat MCP App UI** (`ui://grad-visa/command-center.html`, MIME `text/html;profile=mcp-app`), **5 grouped batch tools** (including live university, professor/lab, and seasonal intake scanning), **Undergraduate + Graduate onboarding with Undergrad Document Readiness**, **date-aware Fall / Winter / Spring / Summer intake calendars**, **built-in OAuth 2.1 (PKCE `S256` + RFC 9728 + RFC 8414 + RFC 7591 DCR + RS256 JWKS)**, and strict per-user tenant isolation.

## Live Public Deployment (Azure for Students)

- **Dashboard:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/
- **Remote MCP URL:** `https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/mcp`
- **Privacy Policy:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/privacy
- **Terms of Service:** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/terms
- **OAuth Resource Metadata (RFC 9728):** https://grad-visa-mcp.blacksmoke-0c9b14da.northcentralus.azurecontainerapps.io/.well-known/oauth-protected-resource

See [docs/OAUTH_AND_GEMINI_CONNECT.md](docs/OAUTH_AND_GEMINI_CONNECT.md) for connecting from Gemini Connectors (`+ Custom`).

## 5 Grouped MCP Tools (Fewer Popups + Interactive UI + Live Discovery)

All 5 tools point to `_meta.ui.resourceUri = "ui://grad-visa/command-center.html"` and return concise text summaries plus full `structuredContent.workspace` for instant inline rendering across 9 interactive tabs (**Overview**, **Discover (Live Scan)**, **Universities**, **Email Drafts**, **Documents**, **Replies**, **Tasks**, **F-1 Visa Prep**, **History**):

1. **`open_copilot_dashboard`** *(read-only, `aux_pane` + `global` entrypoints)* — opens the interactive Command Center hydrated in a single call.
2. **`manage_applications`** *(batched)* — saves the Initial Setup profile (**Graduate** or **Undergraduate**, prior education, target U.S. program, intake season, optional test scores, **Undergrad Document Readiness** 8-key checklist, and route selection), optionally seeds/re-tailors quickstart defaults, adds/updates universities, updates split Admissions/Visa documents, and updates future tasks in **one single call**.
3. **`manage_communications`** *(batched)* — creates drafts, edits drafts (resetting approval), approves drafts via the human-in-the-loop gate (`sent: false`; never sends email externally), and logs incoming replies in **one single call**.
4. **`practice_visa_interview`** *(batched)* — saves F-1 visa mock interview answers (with readiness score 1–5) and/or draws the next timed 30–45s practice question.
5. **`discover_universities_and_faculty`** *(read-only, open-world)* — scans date-aware upcoming **Fall / Winter / Spring / Summer** intakes (`open_now`, `closing_soon`, `upcoming`, `closed`), live U.S. universities (OpenAlex → Hipolabs → curated offline fallback), and real faculty/labs via OpenAlex (with ORCID/OpenAlex links, recent papers, outreach hooks, and **zero fabricated email addresses**).

## Initial Setup, Undergraduate Doc Readiness & Route Eligibility (v0.5.0)

On first launch (`onboarding_required: true`), both the MCP tools (`open_copilot_dashboard` → `onboarding_questions`) and the UIs (`web/mcp_app.html` & `web/dashboard.html`) support both **Graduate (Master's / PhD)** and **Undergraduate (Bachelor's)** pathways:
- **Application level:** `graduate` or `undergraduate`
- **Prior education:** Completed Bachelor's degree (graduate) or High School / +2 / A-Levels / IB (undergraduate), plus optional major, GPA/%, test scores (`SAT/ACT/GRE/IELTS/TOEFL/Duolingo`), and research/work experience
- **Target U.S. program & intake season:** `auto`, `fall`, `spring`, `summer`, or `winter` (auto-computing the next open term from today's date when set to `auto`/blank)
- **Application route:**
  - *Undergraduate:* defaults to `common_app_direct` (**Common App / Direct University Portal**) with merit/need-based aid & honors scholarship guidance
  - *Graduate:* direct university representative, through professors for eligible **RA/TA/GA** assistantship roles, hybrid (both), or auto-recommend based on course type
- **Undergraduate Document Readiness Questionnaire (8 keys):** `high_school_transcripts`, `board_exam_certificate`, `english_proficiency`, `sat_act_status`, `personal_essay`, `counselor_teacher_lors`, `financial_support_docs`, and `valid_passport` (`ready` / `in_progress` / `missing` / `not_applicable`) — mapped directly into the Admissions checklist when tailoring quickstart defaults.

## Date-Aware Seasonal Intake & Live University/Faculty Discovery

- **REST APIs:** `GET /api/seasons?application_level=undergraduate|graduate` and `POST /api/discover` power the standalone web dashboard's **Discover (Live Scan)** section.
- **Seasonal Calendar:** Dynamically computes upcoming **Fall / Winter / Spring / Summer** priority & regular deadlines and days remaining relative to today's date (highlighting `open_now`, `closing_soon`, `upcoming`, `closed`).
- **Live University Scanner:** Queries OpenAlex Institutions (with Hipolabs & curated offline fallback), attaches seasonal deadlines & funding signals, and offers **1-click `+ Add to My List`**.
- **Live Professor / Lab Scanner:** Queries OpenAlex Works/Authors for real faculty at the target U.S. university, returning recent papers, citation counts, ORCID/OpenAlex links, concise outreach hooks, and a **`Draft Email`** shortcut with an official `.edu` verification reminder (never fabricates emails).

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
- **Container App:** `grad-visa-mcp` (`v0.5.0`, HTTPS-only external ingress, port `8080`, `AUTO_SEED_QUICKSTART=true`)
- **Registry:** `ttstudentacr1d00.azurecr.io/grad-visa-mcp:v4` (`AcrPull` via `grad-visa-mcp-id`)
- **Database:** Dedicated `grad_visa_mcp` database on `tradetalk-student-pg-1d00.postgres.database.azure.com` owned exclusively by Entra Managed Identity `grad-visa-mcp-id`
- **Secrets:** RSA-2048 signing key stored only in Azure Container App secret `oauth-signing-key`
