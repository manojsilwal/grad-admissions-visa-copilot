"""Public Privacy Policy & Terms of Service pages for MCP compliance."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.config import Settings
from app.oauth import resolve_public_base_url

compliance_router = APIRouter(tags=["compliance"])


def _page_shell(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title} — Grad &amp; Visa Remote MCP Server</title>
  <style>
    body {{
      margin: 0; padding: 32px 16px;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f6f8fb; color: #17212b; line-height: 1.6;
    }}
    main {{
      max-width: 780px; margin: 0 auto; background: #fff;
      border: 1px solid #dde3ec; border-radius: 12px; padding: 32px;
    }}
    h1 {{ margin-top: 0; font-size: 1.5rem; }}
    h2 {{ font-size: 1.1rem; margin-top: 24px; }}
    code {{ background: #f1f5f9; padding: 2px 5px; border-radius: 4px; font-size: 0.9em; }}
    a {{ color: #1d4ed8; }}
    .meta {{ color: #5d6b7a; font-size: 0.88rem; margin-bottom: 20px; }}
  </style>
</head>
<body>
  <main>
    {body_html}
    <p class="meta"><a href="/">Back to Dashboard</a> &middot; <a href="/privacy">Privacy Policy</a> &middot; <a href="/terms">Terms of Service</a></p>
  </main>
</body>
</html>"""


@compliance_router.get("/privacy", response_class=HTMLResponse)
async def privacy_policy(request: Request) -> HTMLResponse:
    settings: Settings = request.app.state.settings
    base = resolve_public_base_url(request, settings)
    body = f"""
    <h1>Privacy Policy</h1>
    <p class="meta">Effective Date: December 29, 2026 &middot; Service: <code>{base}</code></p>

    <h2>1. Information We Store</h2>
    <p>When you create an account via OAuth 2.1 and use the Grad &amp; Visa Remote MCP Server, we store only the data needed to run your personal workspace:</p>
    <ul>
      <li>Account identifier, email address, optional display name, and a salted <code>scrypt</code> password hash (never plaintext passwords).</li>
      <li>Graduate admissions workflow records you explicitly save: universities, email drafts, document status entries, logged replies, future tasks, F-1 visa mock Q&amp;A sessions, and activity history.</li>
      <li>Hashed OAuth authorization codes, hashed rotating refresh tokens, and revoked token IDs.</li>
    </ul>

    <h2>2. Sensitive Identifiers Prohibited</h2>
    <p>Please do <strong>not</strong> store passport numbers, Social Security numbers, bank account numbers, payment card details, or raw credentials in notes, drafts, or document references.</p>

    <h2>3. Strict Per-User Tenant Isolation</h2>
    <p>Every database table is scoped by your authenticated <code>user_id</code>. Other users and unauthenticated requests cannot read, modify, approve, export, or delete your records. We do not sell, rent, or use your application data for advertising.</p>

    <h2>4. Human-in-the-Loop Email Safety</h2>
    <p>This server never sends outbound emails automatically. The <code>draft_approve</code> tool only marks a draft ready for your manual review and sending.</p>

    <h2>5. Infrastructure &amp; Encryption</h2>
    <p>This service is hosted on Microsoft Azure Container Apps (North Central US) over HTTPS-only TLS with Azure Database for PostgreSQL secured by passwordless Microsoft Entra Managed Identity authentication.</p>

    <h2>6. Your Rights (Access, Export &amp; Erasure)</h2>
    <ul>
      <li><strong>Export:</strong> Download all your data anytime via <code>GET /api/state/export</code> or the dashboard <em>Download JSON</em> button.</li>
      <li><strong>Erase Workspace Data:</strong> Delete all application records via <code>DELETE /api/account/data</code>.</li>
      <li><strong>Delete Account:</strong> Permanently remove your account, tokens, and all records via <code>DELETE /api/account</code>.</li>
    </ul>
    """
    return HTMLResponse(_page_shell("Privacy Policy", body))


@compliance_router.get("/terms", response_class=HTMLResponse)
async def terms_of_service(request: Request) -> HTMLResponse:
    settings: Settings = request.app.state.settings
    base = resolve_public_base_url(request, settings)
    body = f"""
    <h1>Terms of Service</h1>
    <p class="meta">Effective Date: December 29, 2026 &middot; Service: <code>{base}</code></p>

    <h2>1. Educational &amp; Organizational Purpose Only</h2>
    <p>The Grad &amp; Visa Remote MCP Server is a personal workflow organization and mock interview practice tool. It does <strong>not</strong> provide legal, immigration, financial, or official admissions advice. Always verify program deadlines, funding rules, and F-1 visa requirements directly with universities and official U.S. government sources (travel.state.gov / studyinthestates.dhs.gov).</p>

    <h2>2. User Responsibilities</h2>
    <ul>
      <li>Use a unique, strong password (minimum 10 characters) when signing up.</li>
      <li>Do not store passport numbers, bank account numbers, or confidential third-party records in the workspace.</li>
      <li>Review every drafted email before sending it manually from your own email client.</li>
    </ul>

    <h2>3. Acceptable Use</h2>
    <p>You may not abuse, attempt to bypass tenant isolation or rate limits, probe other users' data, or use this service for unlawful or automated spam activity.</p>

    <h2>4. Availability &amp; Disclaimers</h2>
    <p>This service is provided &ldquo;as is&rdquo; on a best-effort student/community cloud deployment without warranties of uninterrupted uptime. Keep periodic backups using the JSON export feature.</p>
    """
    return HTMLResponse(_page_shell("Terms of Service", body))
