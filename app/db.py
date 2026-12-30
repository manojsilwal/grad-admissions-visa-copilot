"""Persistent multi-user data store (SQLite default, PostgreSQL drop-in).

Every table is strictly partitioned by `user_id` and every mutation appends a
timestamped entry to `activity_history` inside the same database transaction.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import Settings

from app.models import (
    DocumentUpdate,
    DraftApprove,
    DraftCreate,
    DraftEdit,
    ReplyLog,
    StudentProfileUpsert,
    TaskUpsert,
    UniversityUpsert,
    VisaAnswerSave,
)


# Where the current mutation originates: "web" (REST/dashboard) or "gemini" (MCP /mcp endpoint).
activity_source: ContextVar[str] = ContextVar("activity_source", default="web")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS universities (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    program TEXT NOT NULL,
    term TEXT NOT NULL DEFAULT 'Fall 2027',
    phase TEXT NOT NULL DEFAULT 'prep',
    status TEXT NOT NULL DEFAULT 'researching',
    priority_deadline TEXT,
    final_deadline TEXT,
    funding_signal TEXT,
    portal_url TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_universities_user ON universities(user_id);

CREATE TABLE IF NOT EXISTS email_drafts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    university_id TEXT,
    recipient_name TEXT NOT NULL,
    recipient_role TEXT NOT NULL DEFAULT 'professor',
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    attachment_reminder TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    approved_at TEXT,
    reviewer_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_email_drafts_user ON email_drafts(user_id);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    university_id TEXT,
    title TEXT NOT NULL,
    bucket TEXT NOT NULL DEFAULT 'admissions',
    status TEXT NOT NULL DEFAULT 'missing',
    file_ref TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    requirement_level TEXT NOT NULL DEFAULT 'required',
    category TEXT NOT NULL DEFAULT 'general',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);

CREATE TABLE IF NOT EXISTS incoming_replies (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    university_id TEXT,
    sender_name TEXT NOT NULL,
    sender_role TEXT NOT NULL DEFAULT 'professor',
    subject TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL,
    sentiment TEXT NOT NULL DEFAULT 'neutral',
    next_step TEXT NOT NULL DEFAULT '',
    received_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_incoming_replies_user ON incoming_replies(user_id);

CREATE TABLE IF NOT EXISTS future_tasks (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    university_id TEXT,
    title TEXT NOT NULL,
    phase TEXT NOT NULL DEFAULT 'prep',
    due_date TEXT,
    priority TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'open',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_future_tasks_user ON future_tasks(user_id);

CREATE TABLE IF NOT EXISTS activity_history (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    summary TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activity_history_user ON activity_history(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS visa_qa_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'program_fit',
    question TEXT NOT NULL,
    user_answer TEXT NOT NULL,
    refined_answer TEXT NOT NULL DEFAULT '',
    critique TEXT NOT NULL DEFAULT '',
    readiness_score INTEGER NOT NULL DEFAULT 3,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_visa_qa_sessions_user ON visa_qa_sessions(user_id);

CREATE TABLE IF NOT EXISTS student_profile (
    id TEXT PRIMARY KEY,
    user_id TEXT UNIQUE NOT NULL,
    application_level TEXT NOT NULL DEFAULT 'graduate',
    bachelor_degree TEXT NOT NULL DEFAULT '',
    prior_education TEXT NOT NULL DEFAULT '',
    bachelor_major TEXT NOT NULL DEFAULT '',
    gpa_or_percentage TEXT NOT NULL DEFAULT '',
    test_scores_summary TEXT NOT NULL DEFAULT '',
    research_or_work_experience TEXT NOT NULL DEFAULT '',
    target_us_master_program TEXT NOT NULL DEFAULT '',
    target_us_program TEXT NOT NULL DEFAULT '',
    target_term TEXT NOT NULL DEFAULT '',
    intake_season TEXT NOT NULL DEFAULT 'auto',
    course_type TEXT NOT NULL DEFAULT 'either_unsure',
    application_route TEXT NOT NULL DEFAULT 'auto_recommend',
    recommended_route TEXT NOT NULL DEFAULT '',
    eligible_roles_json TEXT NOT NULL DEFAULT '[]',
    route_guidance TEXT NOT NULL DEFAULT '',
    funding_source TEXT NOT NULL DEFAULT '',
    annual_budget_usd INTEGER,
    expected_stipend_monthly_usd INTEGER,
    internship_duration_months INTEGER,
    housing_provided TEXT NOT NULL DEFAULT '',
    home_ties_summary TEXT NOT NULL DEFAULT '',
    undergrad_doc_readiness_json TEXT NOT NULL DEFAULT '{}',
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_student_profile_user ON student_profile(user_id);

CREATE TABLE IF NOT EXISTS oauth_users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS oauth_clients (
    client_id TEXT PRIMARY KEY,
    client_secret_hash TEXT NOT NULL DEFAULT '',
    client_name TEXT NOT NULL,
    redirect_uris_json TEXT NOT NULL,
    grant_types_json TEXT NOT NULL,
    response_types_json TEXT NOT NULL,
    token_endpoint_auth_method TEXT NOT NULL DEFAULT 'none',
    scope TEXT NOT NULL DEFAULT 'mcp:read mcp:write',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS oauth_auth_codes (
    code_hash TEXT PRIMARY KEY,
    client_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    redirect_uri TEXT NOT NULL,
    scope TEXT NOT NULL,
    code_challenge TEXT NOT NULL,
    code_challenge_method TEXT NOT NULL,
    resource TEXT NOT NULL DEFAULT '',
    expires_at BIGINT NOT NULL,
    used_at BIGINT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_oauth_auth_codes_user ON oauth_auth_codes(user_id);

CREATE TABLE IF NOT EXISTS oauth_refresh_tokens (
    token_hash TEXT PRIMARY KEY,
    family_id TEXT NOT NULL,
    client_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    resource TEXT NOT NULL DEFAULT '',
    expires_at BIGINT NOT NULL,
    revoked_at BIGINT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_oauth_refresh_tokens_family ON oauth_refresh_tokens(family_id);
CREATE INDEX IF NOT EXISTS idx_oauth_refresh_tokens_user ON oauth_refresh_tokens(user_id);

CREATE TABLE IF NOT EXISTS oauth_revoked_jtis (
    jti TEXT PRIMARY KEY,
    expires_at BIGINT NOT NULL,
    revoked_at BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS uploaded_files (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    document_id TEXT,
    filename TEXT NOT NULL,
    content_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    content_b64 TEXT NOT NULL,
    extracted_text TEXT NOT NULL DEFAULT '',
    extraction_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_uploaded_files_user ON uploaded_files(user_id, created_at DESC);
"""


DEFAULT_GEMINI_CLIENT_ID = "gemini-connector-default"
DEFAULT_GEMINI_REDIRECT_URIS = [
    "https://vertexaisearch.cloud.google.com/oauth-redirect",
]


class _AzurePostgresTokenProvider:
    """Fetches & caches Entra ID access tokens for Azure Database for PostgreSQL."""

    RESOURCE = "https://ossrdbms-aad.database.windows.net"

    def __init__(self, client_id: str = "") -> None:
        self._client_id = client_id.strip()
        self._lock = threading.Lock()
        self._token: str = ""
        self._expires_on: int = 0

    def get_token(self) -> str:
        with self._lock:
            now = int(time.time())
            if self._token and now < (self._expires_on - 300):
                return self._token

            endpoint = os.getenv("IDENTITY_ENDPOINT", "").strip()
            header = os.getenv("IDENTITY_HEADER", "").strip()
            if not endpoint or not header:
                raise RuntimeError(
                    "POSTGRES_AZURE_IAM_AUTH=true requires IDENTITY_ENDPOINT and IDENTITY_HEADER "
                    "(provided automatically by Azure Container Apps Managed Identity)."
                )

            params = {
                "api-version": "2019-08-01",
                "resource": self.RESOURCE,
            }
            if self._client_id:
                params["client_id"] = self._client_id
            url = f"{endpoint}?{urllib.parse.urlencode(params)}"
            req = urllib.request.Request(url, headers={"X-IDENTITY-HEADER": header})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))

            token = str(data.get("access_token") or "")
            if not token:
                raise RuntimeError("Azure Managed Identity endpoint returned empty access_token.")
            expires_raw = data.get("expires_on")
            try:
                expires_on = int(expires_raw)
            except (TypeError, ValueError):
                expires_on = now + 3600

            self._token = token
            self._expires_on = expires_on
            return token


OPERATIONAL_TABLES = (
    "universities",
    "email_drafts",
    "documents",
    "incoming_replies",
    "future_tasks",
    "activity_history",
    "visa_qa_sessions",
)

TABLE_NAMES = OPERATIONAL_TABLES + ("student_profile",)


STUDENT_PROFILE_MIGRATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("application_level", "TEXT NOT NULL DEFAULT 'graduate'"),
    ("prior_education", "TEXT NOT NULL DEFAULT ''"),
    ("test_scores_summary", "TEXT NOT NULL DEFAULT ''"),
    ("target_us_program", "TEXT NOT NULL DEFAULT ''"),
    ("intake_season", "TEXT NOT NULL DEFAULT 'auto'"),
    ("undergrad_doc_readiness_json", "TEXT NOT NULL DEFAULT '{}'"),
    ("funding_source", "TEXT NOT NULL DEFAULT ''"),
    ("annual_budget_usd", "INTEGER"),
    ("expected_stipend_monthly_usd", "INTEGER"),
    ("internship_duration_months", "INTEGER"),
    ("housing_provided", "TEXT NOT NULL DEFAULT ''"),
    ("home_ties_summary", "TEXT NOT NULL DEFAULT ''"),
)

DOCUMENT_MIGRATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("requirement_level", "TEXT NOT NULL DEFAULT 'required'"),
    ("category", "TEXT NOT NULL DEFAULT 'general'"),
)


def _resolve_term_and_deadlines(
    application_level: str,
    requested_term: str = "",
    intake_season: str = "auto",
) -> tuple[str, str, str, dict[str, Any]]:
    """Resolve target term and seasonal priority/regular deadlines from live date-aware calendar."""
    from app.discovery import compute_upcoming_seasons

    try:
        seasons_info = compute_upcoming_seasons(application_level=application_level)
    except Exception:
        seasons_info = {}
    seasons: list[dict[str, Any]] = list(seasons_info.get("seasons") or [])
    if application_level == "internship" and (
        not seasons or str(seasons_info.get("application_level") or "") != "internship"
    ):
        today_dt = datetime.now(timezone.utc).date()
        default_term = (requested_term or "").strip()
        if not default_term or default_term.lower() == "auto":
            default_term = (
                f"Summer {today_dt.year + 1}" if today_dt.month >= 9 else f"Summer {today_dt.year}"
            )
        prio_dl = (today_dt + timedelta(days=45)).isoformat()
        reg_dl = (today_dt + timedelta(days=105)).isoformat()
        return default_term, prio_dl, reg_dl, seasons_info

    recommended_term = str(seasons_info.get("recommended_next_term") or "Fall 2027")

    cleaned_req = (requested_term or "").strip()
    season_pref = (intake_season or "auto").strip().lower()

    matched: dict[str, Any] | None = None
    if cleaned_req and cleaned_req.lower() != "auto":
        resolved_term = cleaned_req
        for s in seasons:
            if str(s.get("term", "")).lower() == cleaned_req.lower():
                matched = s
                break
    elif season_pref != "auto":
        open_matches = [
            s
            for s in seasons
            if str(s.get("season", "")).lower() == season_pref and s.get("status") != "closed"
        ]
        all_matches = [s for s in seasons if str(s.get("season", "")).lower() == season_pref]
        matched = open_matches[0] if open_matches else (all_matches[0] if all_matches else None)
        resolved_term = str(matched.get("term")) if matched and matched.get("term") else recommended_term
    else:
        resolved_term = recommended_term
        for s in seasons:
            if str(s.get("term", "")).lower() == recommended_term.lower():
                matched = s
                break

    if matched is None and seasons:
        non_closed = [s for s in seasons if s.get("status") != "closed"]
        matched = non_closed[0] if non_closed else seasons[0]

    default_prio = "2026-11-01" if application_level == "undergraduate" else "2026-12-01"
    default_reg = "2027-01-15"
    prio_dl = str((matched or {}).get("priority_deadline") or default_prio)
    reg_dl = str((matched or {}).get("regular_deadline") or default_reg)
    return resolved_term, prio_dl, reg_dl, seasons_info


def _shift_iso_date(iso_date: str, days_offset: int) -> str:
    try:
        d = date.fromisoformat(iso_date)
        return (d + timedelta(days=days_offset)).isoformat()
    except ValueError:
        return iso_date


def _map_readiness_to_doc(
    readiness_value: str | None,
    default_status: str,
    default_note: str,
) -> tuple[str, str]:
    if not readiness_value:
        return default_status, default_note
    val = readiness_value.strip().lower()
    if val in {"ready", "in_progress", "missing"}:
        return val, default_note
    if val == "not_applicable":
        return "ready", f"{default_note} (Marked Not Applicable during onboarding.)"
    return default_status, default_note


def compute_route_guidance(payload: StudentProfileUpsert) -> tuple[str, list[str], str]:
    """Recommend Common App/direct, university-rep, or professor RA/TA/GA route based on level & eligibility."""
    prior_edu = payload.prior_education or payload.bachelor_degree
    target_prog = payload.target_us_program or payload.target_us_master_program

    route_labels = {
        "direct_university_rep": "Direct via University Representative",
        "professor_ra_ta_ga": "Through Professors (RA/TA/GA)",
        "hybrid_both": "Hybrid (Both)",
        "common_app_direct": "Common App / Direct University Portal",
        "direct_host_plus_sponsor": "Direct Host Offer + Self-Arranged J-1 Sponsor",
        "j1_sponsor_placement": "Full-Service J-1 Sponsor Placement",
    }

    if payload.application_level == "internship":
        recommended = "direct_host_plus_sponsor"
        roles = [
            "Paid Internship Stipend",
            "Subsidized / Staff Housing",
            "Meals on Shift",
            "J-1 Completion Certificate",
        ]
        guidance = (
            f"For your J-1 {target_prog} internship (from {prior_edu}), compare two routes: "
            "(1) Direct Host Offer + Self-Arranged J-1 Sponsor (recommended) — secure a paid offer "
            "directly from hotel/host HR and hire a Dept. of State designated sponsor only for DS-7002/DS-2019, "
            "saving $1,200–$2,000 in sponsor fees versus full placement; or "
            "(2) Full-Service J-1 Sponsor Placement — higher upfront fee (~$3,200+ est.) in exchange for "
            "curated host matching and hand-holding. Always verify stipend vs housing and visa-denial refund terms."
        )
        if payload.application_route != "auto_recommend" and payload.application_route != recommended:
            guidance += (
                f" You selected '{route_labels.get(payload.application_route, payload.application_route)}'; "
                "compare its total upfront fee against self-arranged sponsor pricing before paying."
            )
        return recommended, roles, guidance

    if payload.application_level == "undergraduate":
        recommended = "common_app_direct"
        roles = [
            "Merit / Presidential Scholarship",
            "Need-Based Financial Aid (CSS Profile where eligible)",
            "Honors College Stipend",
            "On-Campus Work / Student Employment (after enrollment)",
        ]
        guidance = (
            f"Because you are applying for an undergraduate {target_prog} program after {prior_edu}, "
            "apply directly via Common App or the official university admissions portal. "
            "Undergraduates generally do NOT email professors for RA positions before admission, "
            "though strong STEM applicants can mention undergraduate research programs and Honors College "
            "opportunities in their application essays."
        )
        if payload.application_route != "auto_recommend" and payload.application_route != recommended:
            guidance += (
                f" You selected '{route_labels.get(payload.application_route, payload.application_route)}'; "
                f"keep '{route_labels[recommended]}' as your primary undergraduate admissions route."
            )
        return recommended, roles, guidance

    prog_lower = target_prog.lower()
    exp_lower = payload.research_or_work_experience.lower()
    has_research = any(
        kw in exp_lower for kw in ("research", "paper", "thesis", "lab", "publication", "ieee", "acm", "ml ", "ai ")
    )
    looks_professional = any(
        kw in prog_lower for kw in ("mba", "meng", "m.eng", "mpa", "mpp", "mph", "professional", "applied", "coursework")
    )

    if payload.course_type == "thesis_research":
        recommended = "professor_ra_ta_ga" if has_research or not exp_lower else "hybrid_both"
        roles = [
            "Research Assistant (RA)",
            "Teaching Assistant (TA)",
            "Graduate Assistant (GA)",
        ]
        guidance = (
            f"Because you are targeting a thesis/research {target_prog} track "
            f"after completing {prior_edu}, combine your portal application with targeted "
            "professor outreach 2–3 months before priority funding deadlines for eligible RA/TA/GA roles."
        )
    elif payload.course_type == "coursework_professional" or (
        payload.course_type == "either_unsure" and looks_professional
    ):
        recommended = "direct_university_rep"
        roles = [
            "Graduate Assistant (GA - campus/department)",
            "Teaching Assistant / Grader (TA, post-enrollment)",
            "Merit Scholarship",
        ]
        guidance = (
            f"For a coursework/professional {target_prog} track "
            f"(from {prior_edu}), apply directly through the university admissions "
            "representative / official portal rather than cold-emailing research labs. Check merit "
            "scholarships and department GA/grader roles once admitted."
        )
    else:
        recommended = "hybrid_both"
        roles = [
            "Research Assistant (RA - thesis tracks)",
            "Teaching Assistant (TA)",
            "Graduate Assistant (GA)",
            "Merit Scholarship",
        ]
        guidance = (
            f"Since your course type is open for {target_prog} "
            f"(from {prior_edu}), use a hybrid strategy: apply directly with university "
            "representatives for coursework-only schools, and send tailored emails to professors at "
            "thesis/research schools for eligible RA/TA/GA assistantships."
        )

    if payload.application_route != "auto_recommend" and payload.application_route != recommended:
        guidance += (
            f" You selected '{route_labels.get(payload.application_route, payload.application_route)}'; "
            f"keep an eye on '{route_labels.get(recommended, recommended)}' opportunities as well."
        )

    return recommended, roles, guidance


class GradVisaStore:
    """Tenant-isolated data store supporting SQLite, PostgreSQL URLs, and Azure Entra IAM Postgres."""

    def __init__(
        self,
        database_url: str = "sqlite:///./data/grad_visa_mcp.db",
        settings: Settings | None = None,
    ) -> None:
        self.database_url = database_url
        self._settings = settings
        self._lock = threading.RLock()
        self._mem_conn: sqlite3.Connection | None = None
        self._pg_iam_params: dict[str, Any] | None = None
        self._token_provider: _AzurePostgresTokenProvider | None = None

        if settings and settings.postgres_azure_iam_auth and settings.postgres_host:
            self.backend = "postgres"
            self.sqlite_path = ""
            self._pg_iam_params = {
                "host": settings.postgres_host,
                "port": settings.postgres_port,
                "dbname": settings.postgres_db,
                "user": settings.postgres_user,
                "sslmode": settings.postgres_sslmode or "require",
            }
            self._token_provider = _AzurePostgresTokenProvider(settings.azure_client_id)
        elif database_url.startswith("sqlite:///"):
            raw_path = database_url[len("sqlite:///") :]
            self.backend = "sqlite"
            self.sqlite_path = raw_path
            if raw_path != ":memory:":
                Path(raw_path).parent.mkdir(parents=True, exist_ok=True)
            if raw_path == ":memory:":
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._mem_conn.row_factory = sqlite3.Row
        elif database_url.startswith("postgresql://") or database_url.startswith("postgres://"):
            self.backend = "postgres"
            self.sqlite_path = ""
        else:
            raise ValueError(
                f"Unsupported DATABASE_URL scheme: {database_url!r}. "
                "Use 'sqlite:///path/to.db', 'postgresql://...', or POSTGRES_AZURE_IAM_AUTH=true."
            )

        self.init_schema()

    def _ph(self) -> str:
        return "?" if self.backend == "sqlite" else "%s"

    @contextmanager
    def _connect(self) -> Iterator[Any]:
        if self.backend == "sqlite":
            with self._lock:
                if self._mem_conn is not None:
                    conn = self._mem_conn
                    try:
                        yield conn
                        conn.commit()
                    except Exception:
                        conn.rollback()
                        raise
                else:
                    conn = sqlite3.connect(self.sqlite_path, check_same_thread=False)
                    conn.row_factory = sqlite3.Row
                    try:
                        yield conn
                        conn.commit()
                    except Exception:
                        conn.rollback()
                        raise
                    finally:
                        conn.close()
        else:
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as exc:
                raise RuntimeError(
                    "PostgreSQL DATABASE_URL requires psycopg. Install with: pip install '.[postgres]'"
                ) from exc

            if self._pg_iam_params is not None and self._token_provider is not None:
                token = self._token_provider.get_token()
                conn = psycopg.connect(
                    **self._pg_iam_params,
                    password=token,
                    row_factory=dict_row,
                )
            else:
                conn = psycopg.connect(self.database_url, row_factory=dict_row)
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        return dict(row) if row is not None else {}

    def _log_activity(
        self,
        cur: Any,
        user_id: str,
        entity_type: str,
        entity_id: str,
        action: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        p = self._ph()
        record = {
            "id": new_id("act"),
            "user_id": user_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "summary": summary,
            "metadata_json": json.dumps({**(metadata or {}), "source": activity_source.get()}, ensure_ascii=False),
            # Microsecond precision keeps the audit trail strictly ordered within one second.
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        cur.execute(
            f"""
            INSERT INTO activity_history
                (id, user_id, entity_type, entity_id, action, summary, metadata_json, created_at)
            VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
            """,
            (
                record["id"],
                record["user_id"],
                record["entity_type"],
                record["entity_id"],
                record["action"],
                record["summary"],
                record["metadata_json"],
                record["created_at"],
            ),
        )
        return record

    def init_schema(self) -> None:
        with self._connect() as conn:
            if self.backend == "sqlite":
                conn.executescript(SQLITE_SCHEMA)
            else:
                cur = conn.cursor()
                for stmt in [s.strip() for s in SQLITE_SCHEMA.split(";") if s.strip()]:
                    cur.execute(stmt)
            self._ensure_profile_columns(conn)
            self._ensure_document_columns(conn)
        self._seed_default_oauth_client()

    def _ensure_document_columns(self, conn: Any) -> None:
        """Idempotently migrate documents table to include requirement_level & category."""
        cur = conn.cursor()
        if self.backend == "sqlite":
            cur.execute("PRAGMA table_info(documents)")
            existing = {str(row["name"]) for row in cur.fetchall()}
            for col_name, col_spec in DOCUMENT_MIGRATION_COLUMNS:
                if col_name not in existing:
                    cur.execute(f"ALTER TABLE documents ADD COLUMN {col_name} {col_spec}")
        else:
            for col_name, col_spec in DOCUMENT_MIGRATION_COLUMNS:
                cur.execute(f"ALTER TABLE documents ADD COLUMN IF NOT EXISTS {col_name} {col_spec}")

    def _ensure_profile_columns(self, conn: Any) -> None:
        """Idempotently migrate v0.4.0 student_profile tables to v0.5.0 without data loss."""
        cur = conn.cursor()
        if self.backend == "sqlite":
            cur.execute("PRAGMA table_info(student_profile)")
            existing = {str(row["name"]) for row in cur.fetchall()}
            for col_name, col_spec in STUDENT_PROFILE_MIGRATION_COLUMNS:
                if col_name not in existing:
                    cur.execute(f"ALTER TABLE student_profile ADD COLUMN {col_name} {col_spec}")
        else:
            for col_name, col_spec in STUDENT_PROFILE_MIGRATION_COLUMNS:
                cur.execute(f"ALTER TABLE student_profile ADD COLUMN IF NOT EXISTS {col_name} {col_spec}")

    def _seed_default_oauth_client(self) -> None:
        """Seed a public Gemini Connector OAuth client for pre-configured setups."""
        p = self._ph()
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT client_id FROM oauth_clients WHERE client_id = {p}",
                (DEFAULT_GEMINI_CLIENT_ID,),
            )
            if cur.fetchone():
                return
            cur.execute(
                f"""
                INSERT INTO oauth_clients
                    (client_id, client_secret_hash, client_name, redirect_uris_json,
                     grant_types_json, response_types_json, token_endpoint_auth_method, scope, created_at)
                VALUES ({p}, '', {p}, {p}, {p}, {p}, 'none', 'mcp:read mcp:write', {p})
                """,
                (
                    DEFAULT_GEMINI_CLIENT_ID,
                    "Gemini Connectors (Public PKCE Client)",
                    json.dumps(DEFAULT_GEMINI_REDIRECT_URIS),
                    json.dumps(["authorization_code", "refresh_token"]),
                    json.dumps(["code"]),
                    now,
                ),
            )

    # --- Dashboard Overview ---

    def get_dashboard_overview(self, user_id: str) -> dict[str, Any]:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()

            cur.execute(
                f"SELECT phase, COUNT(*) AS cnt FROM universities WHERE user_id = {p} GROUP BY phase",
                (user_id,),
            )
            by_phase = {row["phase"]: row["cnt"] for row in cur.fetchall()}

            cur.execute(
                f"SELECT status, COUNT(*) AS cnt FROM email_drafts WHERE user_id = {p} GROUP BY status",
                (user_id,),
            )
            drafts_by_status = {row["status"]: row["cnt"] for row in cur.fetchall()}

            cur.execute(
                f"SELECT bucket, status, COUNT(*) AS cnt FROM documents WHERE user_id = {p} GROUP BY bucket, status",
                (user_id,),
            )
            docs_summary: dict[str, dict[str, int]] = {"admissions": {}, "visa": {}}
            for row in cur.fetchall():
                docs_summary.setdefault(row["bucket"], {})[row["status"]] = row["cnt"]

            cur.execute(
                f"SELECT COUNT(*) AS cnt FROM future_tasks WHERE user_id = {p} AND status IN ('open', 'in_progress', 'blocked')",
                (user_id,),
            )
            open_tasks_count = cur.fetchone()["cnt"]

            cur.execute(
                f"SELECT COUNT(*) AS cnt FROM incoming_replies WHERE user_id = {p}",
                (user_id,),
            )
            replies_count = cur.fetchone()["cnt"]

            cur.execute(
                f"SELECT COUNT(*) AS cnt, AVG(readiness_score) AS avg_score FROM visa_qa_sessions WHERE user_id = {p}",
                (user_id,),
            )
            visa_row = cur.fetchone()
            visa_sessions = visa_row["cnt"]
            avg_readiness = round(float(visa_row["avg_score"]), 2) if visa_row["avg_score"] is not None else None

            cur.execute(
                f"SELECT * FROM future_tasks WHERE user_id = {p} AND status != 'done' ORDER BY due_date IS NULL, due_date ASC LIMIT 5",
                (user_id,),
            )
            upcoming_tasks = [self._row_to_dict(r) for r in cur.fetchall()]

            cur.execute(
                f"SELECT * FROM activity_history WHERE user_id = {p} ORDER BY created_at DESC LIMIT 8",
                (user_id,),
            )
            recent_activity = [self._row_to_dict(r) for r in cur.fetchall()]

        profile = self.get_student_profile(user_id)
        onboarding_required = not bool(profile and profile.get("onboarding_completed"))

        return {
            "user_id": user_id,
            "generated_at": utc_now_iso(),
            "onboarding_required": onboarding_required,
            "student_profile": profile,
            "totals": {
                "universities": sum(by_phase.values()),
                "drafts": sum(drafts_by_status.values()),
                "drafts_awaiting_approval": drafts_by_status.get("draft", 0),
                "drafts_approved_ready": drafts_by_status.get("approved", 0),
                "incoming_replies": replies_count,
                "open_tasks": open_tasks_count,
                "visa_qa_sessions": visa_sessions,
                "visa_avg_readiness": avg_readiness,
            },
            "universities_by_phase": by_phase,
            "drafts_by_status": drafts_by_status,
            "documents_by_bucket": docs_summary,
            "upcoming_tasks": upcoming_tasks,
            "recent_activity": recent_activity,
        }

    # --- Universities ---

    def list_universities(self, user_id: str, phase: str | None = None) -> list[dict[str, Any]]:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            if phase:
                cur.execute(
                    f"SELECT * FROM universities WHERE user_id = {p} AND phase = {p} ORDER BY priority_deadline IS NULL, priority_deadline ASC, name ASC",
                    (user_id, phase),
                )
            else:
                cur.execute(
                    f"SELECT * FROM universities WHERE user_id = {p} ORDER BY priority_deadline IS NULL, priority_deadline ASC, name ASC",
                    (user_id,),
                )
            return [self._row_to_dict(r) for r in cur.fetchall()]

    def upsert_university(self, user_id: str, payload: UniversityUpsert) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        uni_id = payload.id or new_id("uni")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM universities WHERE id = {p} AND user_id = {p}",
                (uni_id, user_id),
            )
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    f"""
                    UPDATE universities
                    SET name = {p}, program = {p}, term = {p}, phase = {p}, status = {p},
                        priority_deadline = {p}, final_deadline = {p}, funding_signal = {p},
                        portal_url = {p}, notes = {p}, updated_at = {p}
                    WHERE id = {p} AND user_id = {p}
                    """,
                    (
                        payload.name,
                        payload.program,
                        payload.term,
                        payload.phase,
                        payload.status,
                        payload.priority_deadline,
                        payload.final_deadline,
                        payload.funding_signal,
                        payload.portal_url,
                        payload.notes,
                        now,
                        uni_id,
                        user_id,
                    ),
                )
                action = "updated"
            else:
                cur.execute(
                    f"""
                    INSERT INTO universities
                        (id, user_id, name, program, term, phase, status, priority_deadline,
                         final_deadline, funding_signal, portal_url, notes, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (
                        uni_id,
                        user_id,
                        payload.name,
                        payload.program,
                        payload.term,
                        payload.phase,
                        payload.status,
                        payload.priority_deadline,
                        payload.final_deadline,
                        payload.funding_signal,
                        payload.portal_url,
                        payload.notes,
                        now,
                        now,
                    ),
                )
                action = "created"

            self._log_activity(
                cur,
                user_id,
                "university",
                uni_id,
                action,
                f"{action.title()} university {payload.name} ({payload.program}) in phase '{payload.phase}'",
                {"status": payload.status, "phase": payload.phase},
            )
            cur.execute(
                f"SELECT * FROM universities WHERE id = {p} AND user_id = {p}",
                (uni_id, user_id),
            )
            saved_uni = self._row_to_dict(cur.fetchone())

        if action == "created" and payload.generate_requirements:
            self.ensure_university_documents(user_id, uni_id)
        return saved_uni

    # --- Email Drafts (Human-in-the-loop gated) ---

    def create_draft(self, user_id: str, payload: DraftCreate) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        draft_id = new_id("drf")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO email_drafts
                    (id, user_id, university_id, recipient_name, recipient_role, subject, body,
                     attachment_reminder, status, approved_at, reviewer_note, created_at, updated_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, 'draft', NULL, '', {p}, {p})
                """,
                (
                    draft_id,
                    user_id,
                    payload.university_id,
                    payload.recipient_name,
                    payload.recipient_role,
                    payload.subject,
                    payload.body,
                    payload.attachment_reminder,
                    now,
                    now,
                ),
            )
            self._log_activity(
                cur,
                user_id,
                "email_draft",
                draft_id,
                "created",
                f"Created email draft to {payload.recipient_name}: {payload.subject}",
                {"status": "draft", "university_id": payload.university_id},
            )
            cur.execute(
                f"SELECT * FROM email_drafts WHERE id = {p} AND user_id = {p}",
                (draft_id, user_id),
            )
            return self._row_to_dict(cur.fetchone())

    def edit_draft(self, user_id: str, payload: DraftEdit) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM email_drafts WHERE id = {p} AND user_id = {p}",
                (payload.id, user_id),
            )
            row = cur.fetchone()
            if not row:
                raise KeyError(f"Draft not found: {payload.id}")
            existing = self._row_to_dict(row)

            # Editing resets approval so a human must re-approve before sending.
            recipient_name = payload.recipient_name if payload.recipient_name is not None else existing["recipient_name"]
            recipient_role = payload.recipient_role if payload.recipient_role is not None else existing["recipient_role"]
            subject = payload.subject if payload.subject is not None else existing["subject"]
            body = payload.body if payload.body is not None else existing["body"]
            attachment_reminder = (
                payload.attachment_reminder
                if payload.attachment_reminder is not None
                else existing["attachment_reminder"]
            )
            new_status = "draft" if existing["status"] == "approved" else existing["status"]
            approved_at = None if new_status == "draft" else existing["approved_at"]

            cur.execute(
                f"""
                UPDATE email_drafts
                SET recipient_name = {p}, recipient_role = {p}, subject = {p}, body = {p},
                    attachment_reminder = {p}, status = {p}, approved_at = {p}, updated_at = {p}
                WHERE id = {p} AND user_id = {p}
                """,
                (
                    recipient_name,
                    recipient_role,
                    subject,
                    body,
                    attachment_reminder,
                    new_status,
                    approved_at,
                    now,
                    payload.id,
                    user_id,
                ),
            )
            self._log_activity(
                cur,
                user_id,
                "email_draft",
                payload.id,
                "edited",
                f"Edited email draft to {recipient_name}: {subject}",
                {"status": new_status, "reapproval_required": new_status == "draft"},
            )
            cur.execute(
                f"SELECT * FROM email_drafts WHERE id = {p} AND user_id = {p}",
                (payload.id, user_id),
            )
            return self._row_to_dict(cur.fetchone())

    def approve_draft(self, user_id: str, payload: DraftApprove) -> dict[str, Any]:
        """Human-in-the-loop gate: mark draft approved/ready WITHOUT sending email."""
        p = self._ph()
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM email_drafts WHERE id = {p} AND user_id = {p}",
                (payload.id, user_id),
            )
            row = cur.fetchone()
            if not row:
                raise KeyError(f"Draft not found: {payload.id}")
            existing = self._row_to_dict(row)

            cur.execute(
                f"""
                UPDATE email_drafts
                SET status = 'approved', approved_at = {p}, reviewer_note = {p}, updated_at = {p}
                WHERE id = {p} AND user_id = {p}
                """,
                (now, payload.reviewer_note, now, payload.id, user_id),
            )
            self._log_activity(
                cur,
                user_id,
                "email_draft",
                payload.id,
                "approved",
                f"Approved draft (not sent externally) to {existing['recipient_name']}: {existing['subject']}",
                {"sent": False, "reviewer_note": payload.reviewer_note},
            )
            cur.execute(
                f"SELECT * FROM email_drafts WHERE id = {p} AND user_id = {p}",
                (payload.id, user_id),
            )
            result = self._row_to_dict(cur.fetchone())
            result["sent"] = False
            result["gate_notice"] = (
                "Draft marked approved and ready for manual send. "
                "This MCP server never sends external emails silently."
            )
            return result

    # --- Documents ---

    def list_documents(
        self,
        user_id: str,
        bucket: str | None = None,
        university_id: str | None = None,
    ) -> list[dict[str, Any]]:
        p = self._ph()
        clauses = [f"user_id = {p}"]
        params: list[Any] = [user_id]
        if bucket:
            clauses.append(f"bucket = {p}")
            params.append(bucket)
        if university_id:
            clauses.append(f"university_id = {p}")
            params.append(university_id)
        where = " AND ".join(clauses)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT * FROM documents WHERE {where} ORDER BY bucket ASC, title ASC", params)
            return [self._row_to_dict(r) for r in cur.fetchall()]

    def update_document(self, user_id: str, payload: DocumentUpdate) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        doc_id = payload.id or new_id("doc")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM documents WHERE id = {p} AND user_id = {p}",
                (doc_id, user_id),
            )
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    f"""
                    UPDATE documents
                    SET university_id = {p}, title = {p}, bucket = {p}, status = {p},
                        file_ref = {p}, notes = {p}, requirement_level = {p}, category = {p},
                        updated_at = {p}
                    WHERE id = {p} AND user_id = {p}
                    """,
                    (
                        payload.university_id,
                        payload.title,
                        payload.bucket,
                        payload.status,
                        payload.file_ref,
                        payload.notes,
                        payload.requirement_level,
                        payload.category,
                        now,
                        doc_id,
                        user_id,
                    ),
                )
                action = "updated"
            else:
                cur.execute(
                    f"""
                    INSERT INTO documents
                        (id, user_id, university_id, title, bucket, status, file_ref, notes,
                         requirement_level, category, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (
                        doc_id,
                        user_id,
                        payload.university_id,
                        payload.title,
                        payload.bucket,
                        payload.status,
                        payload.file_ref,
                        payload.notes,
                        payload.requirement_level,
                        payload.category,
                        now,
                        now,
                    ),
                )
                action = "created"

            self._log_activity(
                cur,
                user_id,
                "document",
                doc_id,
                action,
                f"{action.title()} document '{payload.title}' [{payload.bucket}] -> {payload.status}",
                {"bucket": payload.bucket, "status": payload.status},
            )
            cur.execute(
                f"SELECT * FROM documents WHERE id = {p} AND user_id = {p}",
                (doc_id, user_id),
            )
            return self._row_to_dict(cur.fetchone())

    # --- Incoming Replies ---

    def log_reply(self, user_id: str, payload: ReplyLog) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        reply_id = new_id("rep")
        received_at = payload.received_at or now
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO incoming_replies
                    (id, user_id, university_id, sender_name, sender_role, subject,
                     summary, sentiment, next_step, received_at, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                """,
                (
                    reply_id,
                    user_id,
                    payload.university_id,
                    payload.sender_name,
                    payload.sender_role,
                    payload.subject,
                    payload.summary,
                    payload.sentiment,
                    payload.next_step,
                    received_at,
                    now,
                ),
            )
            self._log_activity(
                cur,
                user_id,
                "incoming_reply",
                reply_id,
                "logged",
                f"Logged reply from {payload.sender_name} ({payload.sentiment}): {payload.summary[:120]}",
                {"sentiment": payload.sentiment, "university_id": payload.university_id},
            )
            cur.execute(
                f"SELECT * FROM incoming_replies WHERE id = {p} AND user_id = {p}",
                (reply_id, user_id),
            )
            return self._row_to_dict(cur.fetchone())

    def list_replies(self, user_id: str, university_id: str | None = None) -> list[dict[str, Any]]:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            if university_id:
                cur.execute(
                    f"SELECT * FROM incoming_replies WHERE user_id = {p} AND university_id = {p} ORDER BY received_at DESC",
                    (user_id, university_id),
                )
            else:
                cur.execute(
                    f"SELECT * FROM incoming_replies WHERE user_id = {p} ORDER BY received_at DESC",
                    (user_id,),
                )
            return [self._row_to_dict(r) for r in cur.fetchall()]

    # --- Future Tasks ---

    def list_tasks(
        self,
        user_id: str,
        status: str | None = None,
        university_id: str | None = None,
    ) -> list[dict[str, Any]]:
        p = self._ph()
        clauses = [f"user_id = {p}"]
        params: list[Any] = [user_id]
        if status:
            clauses.append(f"status = {p}")
            params.append(status)
        if university_id:
            clauses.append(f"university_id = {p}")
            params.append(university_id)
        where = " AND ".join(clauses)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM future_tasks WHERE {where} ORDER BY due_date IS NULL, due_date ASC, created_at DESC",
                params,
            )
            return [self._row_to_dict(r) for r in cur.fetchall()]

    def upsert_task(self, user_id: str, payload: TaskUpsert) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        task_id = payload.id or new_id("tsk")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM future_tasks WHERE id = {p} AND user_id = {p}",
                (task_id, user_id),
            )
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    f"""
                    UPDATE future_tasks
                    SET university_id = {p}, title = {p}, phase = {p}, due_date = {p},
                        priority = {p}, status = {p}, notes = {p}, updated_at = {p}
                    WHERE id = {p} AND user_id = {p}
                    """,
                    (
                        payload.university_id,
                        payload.title,
                        payload.phase,
                        payload.due_date,
                        payload.priority,
                        payload.status,
                        payload.notes,
                        now,
                        task_id,
                        user_id,
                    ),
                )
                action = "updated"
            else:
                cur.execute(
                    f"""
                    INSERT INTO future_tasks
                        (id, user_id, university_id, title, phase, due_date, priority, status, notes, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (
                        task_id,
                        user_id,
                        payload.university_id,
                        payload.title,
                        payload.phase,
                        payload.due_date,
                        payload.priority,
                        payload.status,
                        payload.notes,
                        now,
                        now,
                    ),
                )
                action = "created"

            self._log_activity(
                cur,
                user_id,
                "future_task",
                task_id,
                action,
                f"{action.title()} task '{payload.title}' ({payload.status}, priority={payload.priority})",
                {"status": payload.status, "due_date": payload.due_date, "priority": payload.priority},
            )
            cur.execute(
                f"SELECT * FROM future_tasks WHERE id = {p} AND user_id = {p}",
                (task_id, user_id),
            )
            return self._row_to_dict(cur.fetchone())

    # --- Activity History ---

    def list_history(
        self,
        user_id: str,
        entity_type: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        p = self._ph()
        safe_limit = max(1, min(int(limit), 500))
        with self._connect() as conn:
            cur = conn.cursor()
            if entity_type:
                cur.execute(
                    f"SELECT * FROM activity_history WHERE user_id = {p} AND entity_type = {p} ORDER BY created_at DESC LIMIT {p}",
                    (user_id, entity_type, safe_limit),
                )
            else:
                cur.execute(
                    f"SELECT * FROM activity_history WHERE user_id = {p} ORDER BY created_at DESC LIMIT {p}",
                    (user_id, safe_limit),
                )
            return [self._row_to_dict(r) for r in cur.fetchall()]

    # --- Visa QA Sessions ---

    def save_visa_answer(self, user_id: str, payload: VisaAnswerSave) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        session_id = payload.session_id or new_id("vqa")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM visa_qa_sessions WHERE id = {p} AND user_id = {p}",
                (session_id, user_id),
            )
            existing = cur.fetchone()
            if existing:
                cur.execute(
                    f"""
                    UPDATE visa_qa_sessions
                    SET category = {p}, question = {p}, user_answer = {p}, refined_answer = {p},
                        critique = {p}, readiness_score = {p}, updated_at = {p}
                    WHERE id = {p} AND user_id = {p}
                    """,
                    (
                        payload.category,
                        payload.question,
                        payload.user_answer,
                        payload.refined_answer,
                        payload.critique,
                        payload.readiness_score,
                        now,
                        session_id,
                        user_id,
                    ),
                )
                action = "updated"
            else:
                cur.execute(
                    f"""
                    INSERT INTO visa_qa_sessions
                        (id, user_id, category, question, user_answer, refined_answer,
                         critique, readiness_score, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (
                        session_id,
                        user_id,
                        payload.category,
                        payload.question,
                        payload.user_answer,
                        payload.refined_answer,
                        payload.critique,
                        payload.readiness_score,
                        now,
                        now,
                    ),
                )
                action = "created"

            self._log_activity(
                cur,
                user_id,
                "visa_qa",
                session_id,
                action,
                f"Saved F-1 visa mock answer [{payload.category}] (score={payload.readiness_score}/5)",
                {"category": payload.category, "readiness_score": payload.readiness_score},
            )
            cur.execute(
                f"SELECT * FROM visa_qa_sessions WHERE id = {p} AND user_id = {p}",
                (session_id, user_id),
            )
            return self._row_to_dict(cur.fetchone())

    # --- JSON Snapshot Export / Import ---

    def export_state(self, user_id: str) -> dict[str, Any]:
        p = self._ph()
        data: dict[str, Any] = {
            "schema_version": "1.0",
            "exported_at": utc_now_iso(),
            "user_id": user_id,
            "tables": {},
        }
        with self._connect() as conn:
            cur = conn.cursor()
            for table in TABLE_NAMES:
                cur.execute(f"SELECT * FROM {table} WHERE user_id = {p}", (user_id,))
                data["tables"][table] = [self._row_to_dict(r) for r in cur.fetchall()]
        return data

    def import_state(
        self,
        user_id: str,
        snapshot: dict[str, Any],
        replace: bool = False,
    ) -> dict[str, Any]:
        p = self._ph()
        tables = snapshot.get("tables", {})
        if not isinstance(tables, dict):
            raise ValueError("Snapshot must contain a 'tables' object.")

        counts: dict[str, int] = {}
        with self._connect() as conn:
            cur = conn.cursor()
            if replace:
                for table in TABLE_NAMES:
                    cur.execute(f"DELETE FROM {table} WHERE user_id = {p}", (user_id,))

            for table in TABLE_NAMES:
                rows = tables.get(table, [])
                if not isinstance(rows, list):
                    continue
                inserted = 0
                for raw_row in rows:
                    if not isinstance(raw_row, dict) or not raw_row.get("id"):
                        continue
                    row = dict(raw_row)
                    # Enforce tenant isolation on import: always re-bind to authenticated user_id
                    # and refuse to overwrite a row owned by a different tenant.
                    row["user_id"] = user_id
                    cur.execute(f"SELECT user_id FROM {table} WHERE id = {p}", (row["id"],))
                    owner_row = cur.fetchone()
                    if owner_row and owner_row["user_id"] != user_id:
                        continue
                    cols = list(row.keys())
                    placeholders = ", ".join([p] * len(cols))
                    col_list = ", ".join(cols)
                    if self.backend == "sqlite":
                        sql = f"INSERT OR REPLACE INTO {table} ({col_list}) VALUES ({placeholders})"
                    else:
                        updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c != "id")
                        sql = (
                            f"INSERT INTO {table} ({col_list}) VALUES ({placeholders}) "
                            f"ON CONFLICT (id) DO UPDATE SET {updates} WHERE {table}.user_id = EXCLUDED.user_id"
                        )
                    cur.execute(sql, tuple(row[c] for c in cols))
                    inserted += 1
                counts[table] = inserted

            self._log_activity(
                cur,
                user_id,
                "state_snapshot",
                "import",
                "imported",
                f"Imported state snapshot (replace={replace})",
                {"counts": counts, "replace": replace},
            )

        return {"status": "ok", "replace": replace, "imported_counts": counts}

    # --- OAuth 2.1 User, Client, Code & Token Persistence ---

    def create_oauth_user(
        self,
        email: str,
        password_hash: str,
        display_name: str = "",
    ) -> dict[str, Any]:
        p = self._ph()
        norm_email = email.strip().lower()
        now = utc_now_iso()
        user_id = new_id("usr")
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT id FROM oauth_users WHERE email = {p}", (norm_email,))
            if cur.fetchone():
                raise ValueError("An account with this email already exists.")
            cur.execute(
                f"""
                INSERT INTO oauth_users (id, email, display_name, password_hash, created_at, updated_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p})
                """,
                (user_id, norm_email, display_name.strip(), password_hash, now, now),
            )
            cur.execute(f"SELECT * FROM oauth_users WHERE id = {p}", (user_id,))
            return self._row_to_dict(cur.fetchone())

    def get_oauth_user_by_email(self, email: str) -> dict[str, Any] | None:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM oauth_users WHERE email = {p}",
                (email.strip().lower(),),
            )
            row = cur.fetchone()
            return self._row_to_dict(row) if row else None

    def get_oauth_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT id, email, display_name, created_at, updated_at FROM oauth_users WHERE id = {p}",
                (user_id,),
            )
            row = cur.fetchone()
            return self._row_to_dict(row) if row else None

    def register_oauth_client(
        self,
        *,
        client_id: str,
        client_secret_hash: str,
        client_name: str,
        redirect_uris: list[str],
        grant_types: list[str],
        response_types: list[str],
        token_endpoint_auth_method: str,
        scope: str,
    ) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO oauth_clients
                    (client_id, client_secret_hash, client_name, redirect_uris_json,
                     grant_types_json, response_types_json, token_endpoint_auth_method, scope, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                """,
                (
                    client_id,
                    client_secret_hash,
                    client_name,
                    json.dumps(redirect_uris),
                    json.dumps(grant_types),
                    json.dumps(response_types),
                    token_endpoint_auth_method,
                    scope,
                    now,
                ),
            )
        return self.get_oauth_client(client_id) or {}

    def get_oauth_client(self, client_id: str) -> dict[str, Any] | None:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT * FROM oauth_clients WHERE client_id = {p}", (client_id,))
            row = cur.fetchone()
            if not row:
                return None
            rec = self._row_to_dict(row)
            rec["redirect_uris"] = json.loads(rec.pop("redirect_uris_json", "[]"))
            rec["grant_types"] = json.loads(rec.pop("grant_types_json", "[]"))
            rec["response_types"] = json.loads(rec.pop("response_types_json", "[]"))
            return rec

    def create_auth_code(
        self,
        *,
        code_hash: str,
        client_id: str,
        user_id: str,
        redirect_uri: str,
        scope: str,
        code_challenge: str,
        code_challenge_method: str,
        resource: str,
        expires_at: int,
    ) -> None:
        p = self._ph()
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO oauth_auth_codes
                    (code_hash, client_id, user_id, redirect_uri, scope, code_challenge,
                     code_challenge_method, resource, expires_at, used_at, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, NULL, {p})
                """,
                (
                    code_hash,
                    client_id,
                    user_id,
                    redirect_uri,
                    scope,
                    code_challenge,
                    code_challenge_method,
                    resource,
                    expires_at,
                    now,
                ),
            )

    def consume_auth_code(self, code_hash: str) -> dict[str, Any] | None:
        """Atomically mark an unused authorization code as consumed."""
        p = self._ph()
        now_ts = int(time.time())
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT * FROM oauth_auth_codes WHERE code_hash = {p}", (code_hash,))
            row = cur.fetchone()
            if not row:
                return None
            rec = self._row_to_dict(row)
            if rec.get("used_at") is not None or int(rec["expires_at"]) < now_ts:
                return None
            cur.execute(
                f"UPDATE oauth_auth_codes SET used_at = {p} WHERE code_hash = {p} AND used_at IS NULL",
                (now_ts, code_hash),
            )
            if cur.rowcount == 0:
                return None
            return rec

    def create_refresh_token(
        self,
        *,
        token_hash: str,
        family_id: str,
        client_id: str,
        user_id: str,
        scope: str,
        resource: str,
        expires_at: int,
    ) -> None:
        p = self._ph()
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                INSERT INTO oauth_refresh_tokens
                    (token_hash, family_id, client_id, user_id, scope, resource, expires_at, revoked_at, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, NULL, {p})
                """,
                (token_hash, family_id, client_id, user_id, scope, resource, expires_at, now),
            )

    def rotate_refresh_token(
        self,
        *,
        old_token_hash: str,
        new_token_hash: str,
        new_expires_at: int,
    ) -> dict[str, Any] | None:
        """Rotate a refresh token; replay of a revoked token revokes the entire family."""
        p = self._ph()
        now_ts = int(time.time())
        now_iso = utc_now_iso()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM oauth_refresh_tokens WHERE token_hash = {p}",
                (old_token_hash,),
            )
            row = cur.fetchone()
            if not row:
                return None
            rec = self._row_to_dict(row)
            if rec.get("revoked_at") is not None:
                # Token reuse detected: revoke entire family.
                cur.execute(
                    f"UPDATE oauth_refresh_tokens SET revoked_at = {p} WHERE family_id = {p} AND revoked_at IS NULL",
                    (now_ts, rec["family_id"]),
                )
                return None
            if int(rec["expires_at"]) < now_ts:
                cur.execute(
                    f"UPDATE oauth_refresh_tokens SET revoked_at = {p} WHERE token_hash = {p}",
                    (now_ts, old_token_hash),
                )
                return None

            cur.execute(
                f"UPDATE oauth_refresh_tokens SET revoked_at = {p} WHERE token_hash = {p} AND revoked_at IS NULL",
                (now_ts, old_token_hash),
            )
            if cur.rowcount == 0:
                return None

            cur.execute(
                f"""
                INSERT INTO oauth_refresh_tokens
                    (token_hash, family_id, client_id, user_id, scope, resource, expires_at, revoked_at, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, NULL, {p})
                """,
                (
                    new_token_hash,
                    rec["family_id"],
                    rec["client_id"],
                    rec["user_id"],
                    rec["scope"],
                    rec["resource"],
                    new_expires_at,
                    now_iso,
                ),
            )
            return rec

    def revoke_refresh_token(self, token_hash: str) -> bool:
        p = self._ph()
        now_ts = int(time.time())
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT family_id FROM oauth_refresh_tokens WHERE token_hash = {p}",
                (token_hash,),
            )
            row = cur.fetchone()
            if not row:
                return False
            cur.execute(
                f"UPDATE oauth_refresh_tokens SET revoked_at = {p} WHERE family_id = {p} AND revoked_at IS NULL",
                (now_ts, row["family_id"]),
            )
            return True

    def revoke_jti(self, jti: str, expires_at: int) -> None:
        p = self._ph()
        now_ts = int(time.time())
        with self._connect() as conn:
            cur = conn.cursor()
            if self.backend == "sqlite":
                cur.execute(
                    f"INSERT OR REPLACE INTO oauth_revoked_jtis (jti, expires_at, revoked_at) VALUES ({p}, {p}, {p})",
                    (jti, expires_at, now_ts),
                )
            else:
                cur.execute(
                    f"""
                    INSERT INTO oauth_revoked_jtis (jti, expires_at, revoked_at)
                    VALUES ({p}, {p}, {p})
                    ON CONFLICT (jti) DO UPDATE SET expires_at = EXCLUDED.expires_at, revoked_at = EXCLUDED.revoked_at
                    """,
                    (jti, expires_at, now_ts),
                )
            # Lazy cleanup of expired revocation rows
            cur.execute(f"DELETE FROM oauth_revoked_jtis WHERE expires_at < {p}", (now_ts,))

    def is_jti_revoked(self, jti: str) -> bool:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT jti FROM oauth_revoked_jtis WHERE jti = {p}", (jti,))
            return cur.fetchone() is not None

    # --- GDPR / CCPA Data Export & Erasure ---

    def delete_user_data(self, user_id: str) -> dict[str, int]:
        """Erase all application records for one user while keeping their account."""
        p = self._ph()
        deleted: dict[str, int] = {}
        with self._connect() as conn:
            cur = conn.cursor()
            for table in TABLE_NAMES:
                cur.execute(f"DELETE FROM {table} WHERE user_id = {p}", (user_id,))
                deleted[table] = int(cur.rowcount or 0)
            cur.execute(f"DELETE FROM uploaded_files WHERE user_id = {p}", (user_id,))
            deleted["uploaded_files"] = int(cur.rowcount or 0)
        return deleted

    def delete_user_account(self, user_id: str) -> dict[str, Any]:
        """Full erasure: deletes all application records, OAuth codes/tokens, and account row."""
        p = self._ph()
        deleted: dict[str, int] = {}
        with self._connect() as conn:
            cur = conn.cursor()
            for table in TABLE_NAMES:
                cur.execute(f"DELETE FROM {table} WHERE user_id = {p}", (user_id,))
                deleted[table] = int(cur.rowcount or 0)
            cur.execute(f"DELETE FROM uploaded_files WHERE user_id = {p}", (user_id,))
            deleted["uploaded_files"] = int(cur.rowcount or 0)
            cur.execute(f"DELETE FROM oauth_auth_codes WHERE user_id = {p}", (user_id,))
            deleted["oauth_auth_codes"] = int(cur.rowcount or 0)
            cur.execute(f"DELETE FROM oauth_refresh_tokens WHERE user_id = {p}", (user_id,))
            deleted["oauth_refresh_tokens"] = int(cur.rowcount or 0)
            cur.execute(f"DELETE FROM oauth_users WHERE id = {p}", (user_id,))
            account_deleted = bool(cur.rowcount and cur.rowcount > 0)
        return {
            "status": "deleted",
            "user_id": user_id,
            "account_deleted": account_deleted,
            "deleted_counts": deleted,
        }

    # --- Student Profile & Onboarding Eligibility ---

    def _hydrate_profile(self, row: Any) -> dict[str, Any]:
        rec = self._row_to_dict(row)
        try:
            rec["eligible_roles"] = json.loads(rec.pop("eligible_roles_json", "[]"))
        except Exception:
            rec["eligible_roles"] = []
        try:
            parsed_readiness = json.loads(rec.pop("undergrad_doc_readiness_json", "{}"))
            rec["undergrad_doc_readiness"] = parsed_readiness if isinstance(parsed_readiness, dict) else {}
        except Exception:
            rec["undergrad_doc_readiness"] = {}
        rec["application_level"] = rec.get("application_level") or "graduate"
        rec["intake_season"] = rec.get("intake_season") or "auto"
        rec["test_scores_summary"] = rec.get("test_scores_summary") or ""
        rec["prior_education"] = rec.get("prior_education") or rec.get("bachelor_degree") or ""
        rec["bachelor_degree"] = rec.get("bachelor_degree") or rec["prior_education"]
        rec["target_us_program"] = rec.get("target_us_program") or rec.get("target_us_master_program") or ""
        rec["target_us_master_program"] = rec.get("target_us_master_program") or rec["target_us_program"]
        rec["funding_source"] = rec.get("funding_source") or ""
        rec["housing_provided"] = rec.get("housing_provided") or ""
        rec["home_ties_summary"] = rec.get("home_ties_summary") or ""
        rec["onboarding_completed"] = bool(rec.get("onboarding_completed"))
        return rec

    def get_student_profile(self, user_id: str) -> dict[str, Any] | None:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT * FROM student_profile WHERE user_id = {p}", (user_id,))
            row = cur.fetchone()
            return self._hydrate_profile(row) if row else None

    def upsert_student_profile(self, user_id: str, payload: StudentProfileUpsert) -> dict[str, Any]:
        p = self._ph()
        now = utc_now_iso()
        profile_id = f"prf_{user_id}"
        recommended_route, eligible_roles, route_guidance = compute_route_guidance(payload)
        effective_route = (
            recommended_route if payload.application_route == "auto_recommend" else payload.application_route
        )
        resolved_term, _, _, _ = _resolve_term_and_deadlines(
            application_level=payload.application_level,
            requested_term=payload.target_term,
            intake_season=payload.intake_season,
        )
        roles_json = json.dumps(eligible_roles, ensure_ascii=False)
        readiness_json = json.dumps(payload.undergrad_doc_readiness or {}, ensure_ascii=False)
        prior_edu = payload.prior_education or payload.bachelor_degree
        target_prog = payload.target_us_program or payload.target_us_master_program

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT id FROM student_profile WHERE user_id = {p}", (user_id,))
            exists = cur.fetchone()
            if exists:
                cur.execute(
                    f"""
                    UPDATE student_profile
                    SET application_level = {p}, bachelor_degree = {p}, prior_education = {p},
                        bachelor_major = {p}, gpa_or_percentage = {p}, test_scores_summary = {p},
                        research_or_work_experience = {p}, target_us_master_program = {p},
                        target_us_program = {p}, target_term = {p}, intake_season = {p},
                        course_type = {p}, application_route = {p}, recommended_route = {p},
                        eligible_roles_json = {p}, route_guidance = {p},
                        funding_source = {p}, annual_budget_usd = {p},
                        expected_stipend_monthly_usd = {p}, internship_duration_months = {p},
                        housing_provided = {p}, home_ties_summary = {p},
                        undergrad_doc_readiness_json = {p}, onboarding_completed = 1,
                        notes = {p}, updated_at = {p}
                    WHERE user_id = {p}
                    """,
                    (
                        payload.application_level,
                        payload.bachelor_degree,
                        prior_edu,
                        payload.bachelor_major,
                        payload.gpa_or_percentage,
                        payload.test_scores_summary,
                        payload.research_or_work_experience,
                        payload.target_us_master_program,
                        target_prog,
                        resolved_term,
                        payload.intake_season,
                        payload.course_type,
                        effective_route,
                        recommended_route,
                        roles_json,
                        route_guidance,
                        payload.funding_source,
                        payload.annual_budget_usd,
                        payload.expected_stipend_monthly_usd,
                        payload.internship_duration_months,
                        payload.housing_provided,
                        payload.home_ties_summary,
                        readiness_json,
                        payload.notes,
                        now,
                        user_id,
                    ),
                )
                action = "updated"
            else:
                cur.execute(
                    f"""
                    INSERT INTO student_profile
                        (id, user_id, application_level, bachelor_degree, prior_education,
                         bachelor_major, gpa_or_percentage, test_scores_summary,
                         research_or_work_experience, target_us_master_program, target_us_program,
                         target_term, intake_season, course_type, application_route,
                         recommended_route, eligible_roles_json, route_guidance,
                         funding_source, annual_budget_usd, expected_stipend_monthly_usd,
                         internship_duration_months, housing_provided, home_ties_summary,
                         undergrad_doc_readiness_json, onboarding_completed, notes,
                         created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, 1, {p}, {p}, {p})
                    """,
                    (
                        profile_id,
                        user_id,
                        payload.application_level,
                        payload.bachelor_degree,
                        prior_edu,
                        payload.bachelor_major,
                        payload.gpa_or_percentage,
                        payload.test_scores_summary,
                        payload.research_or_work_experience,
                        payload.target_us_master_program,
                        target_prog,
                        resolved_term,
                        payload.intake_season,
                        payload.course_type,
                        effective_route,
                        recommended_route,
                        roles_json,
                        route_guidance,
                        payload.funding_source,
                        payload.annual_budget_usd,
                        payload.expected_stipend_monthly_usd,
                        payload.internship_duration_months,
                        payload.housing_provided,
                        payload.home_ties_summary,
                        readiness_json,
                        payload.notes,
                        now,
                        now,
                    ),
                )
                action = "created"

            self._log_activity(
                cur,
                user_id,
                "student_profile",
                profile_id,
                action,
                f"Saved {payload.application_level} setup profile: {prior_edu} -> {target_prog} ({resolved_term}, route={effective_route})",
                {
                    "application_level": payload.application_level,
                    "intake_season": payload.intake_season,
                    "course_type": payload.course_type,
                    "application_route": effective_route,
                    "recommended_route": recommended_route,
                    "eligible_roles": eligible_roles,
                },
            )
            cur.execute(f"SELECT * FROM student_profile WHERE user_id = {p}", (user_id,))
            return self._hydrate_profile(cur.fetchone())

    # --- Uploaded Files (Per-User Storage Shared with Gemini MCP) ---

    def _file_row_to_meta(self, row: Any) -> dict[str, Any]:
        rec = self._row_to_dict(row)
        text = str(rec.pop("extracted_text", "") or "")
        rec.pop("content_b64", None)
        rec["has_text"] = bool(text.strip())
        rec["text_length"] = len(text)
        rec["text_preview"] = text[:200]
        return rec

    def save_uploaded_file(
        self,
        user_id: str,
        *,
        filename: str,
        content_type: str,
        raw_bytes: bytes,
        extracted_text: str,
        extraction_note: str = "",
        document_id: str | None = None,
    ) -> dict[str, Any]:
        from app.files import MAX_FILE_BYTES, MAX_USER_STORAGE_BYTES

        size_bytes = len(raw_bytes)
        if size_bytes <= 0:
            raise ValueError("Uploaded file is empty.")
        if size_bytes > MAX_FILE_BYTES:
            raise ValueError("File exceeds 5 MB limit.")

        p = self._ph()
        now = datetime.now(timezone.utc).isoformat()
        file_id = new_id("fil")
        sha = hashlib.sha256(raw_bytes).hexdigest()
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        clean_doc_id = (document_id or "").strip() or None

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT COALESCE(SUM(size_bytes), 0) AS total_bytes FROM uploaded_files WHERE user_id = {p}",
                (user_id,),
            )
            used = int(cur.fetchone()["total_bytes"] or 0)
            if used + size_bytes > MAX_USER_STORAGE_BYTES:
                raise ValueError("Storage quota exceeded (25 MB per account). Delete older files first.")

            linked_doc_id: str | None = None
            if clean_doc_id:
                cur.execute(
                    f"SELECT id FROM documents WHERE id = {p} AND user_id = {p}",
                    (clean_doc_id, user_id),
                )
                if cur.fetchone():
                    linked_doc_id = clean_doc_id
                    cur.execute(
                        f"UPDATE documents SET file_ref = {p}, updated_at = {p} WHERE id = {p} AND user_id = {p}",
                        (file_id, now, linked_doc_id, user_id),
                    )

            cur.execute(
                f"""
                INSERT INTO uploaded_files
                    (id, user_id, document_id, filename, content_type, size_bytes, sha256,
                     content_b64, extracted_text, extraction_note, created_at, updated_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                """,
                (
                    file_id,
                    user_id,
                    linked_doc_id,
                    filename,
                    content_type,
                    size_bytes,
                    sha,
                    b64,
                    extracted_text,
                    extraction_note,
                    now,
                    now,
                ),
            )
            size_kb = max(1, round(size_bytes / 1024))
            self._log_activity(
                cur,
                user_id,
                "uploaded_file",
                file_id,
                "uploaded",
                f"Uploaded file '{filename}' ({size_kb} KB)",
                {
                    "filename": filename,
                    "content_type": content_type,
                    "size_bytes": size_bytes,
                    "document_id": linked_doc_id,
                    "has_text": bool(extracted_text.strip()),
                },
            )
            cur.execute(
                f"""
                SELECT id, user_id, document_id, filename, content_type, size_bytes,
                       sha256, extracted_text, extraction_note, created_at, updated_at
                FROM uploaded_files WHERE id = {p} AND user_id = {p}
                """,
                (file_id, user_id),
            )
            return self._file_row_to_meta(cur.fetchone())

    def list_uploaded_files(self, user_id: str) -> list[dict[str, Any]]:
        p = self._ph()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"""
                SELECT id, user_id, document_id, filename, content_type, size_bytes,
                       sha256, extracted_text, extraction_note, created_at, updated_at
                FROM uploaded_files
                WHERE user_id = {p}
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
            return [self._file_row_to_meta(r) for r in cur.fetchall()]

    def get_uploaded_file(
        self,
        user_id: str,
        file_id: str,
        *,
        include_binary: bool = False,
        include_text: bool = True,
    ) -> dict[str, Any] | None:
        p = self._ph()
        cols = [
            "id",
            "user_id",
            "document_id",
            "filename",
            "content_type",
            "size_bytes",
            "sha256",
            "extraction_note",
            "created_at",
            "updated_at",
        ]
        if include_text:
            cols.append("extracted_text")
        if include_binary:
            cols.append("content_b64")
        col_sql = ", ".join(cols)
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT {col_sql} FROM uploaded_files WHERE id = {p} AND user_id = {p}",
                (file_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            rec = self._row_to_dict(row)
            if include_binary and "content_b64" in rec:
                rec["raw_bytes"] = base64.b64decode(rec["content_b64"])
            if include_text:
                txt = str(rec.get("extracted_text") or "")
                rec["has_text"] = bool(txt.strip())
                rec["text_length"] = len(txt)
            return rec

    def delete_uploaded_file(self, user_id: str, file_id: str) -> bool:
        p = self._ph()
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT id, filename FROM uploaded_files WHERE id = {p} AND user_id = {p}",
                (file_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                return False
            filename = str(row["filename"])
            cur.execute(
                f"UPDATE documents SET file_ref = '', updated_at = {p} WHERE user_id = {p} AND file_ref = {p}",
                (now, user_id, file_id),
            )
            cur.execute(
                f"DELETE FROM uploaded_files WHERE id = {p} AND user_id = {p}",
                (file_id, user_id),
            )
            self._log_activity(
                cur,
                user_id,
                "uploaded_file",
                file_id,
                "deleted",
                f"Deleted file '{filename}'",
                {"filename": filename},
            )
            return True

    # --- Subject & Per-University Dynamic Document Requirements ---

    def ensure_university_documents(self, user_id: str, university_id: str) -> list[dict[str, Any]]:
        """Idempotently generate tailored requirement docs for one university owned by user_id."""
        from app.requirements import build_university_documents

        p = self._ph()
        profile = self.get_student_profile(user_id) or {}
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                f"SELECT * FROM universities WHERE id = {p} AND user_id = {p}",
                (university_id, user_id),
            )
            uni_row = cur.fetchone()
            if not uni_row:
                return []
            uni = self._row_to_dict(uni_row)

            cur.execute(
                f"SELECT title, category FROM documents WHERE user_id = {p} AND university_id = {p}",
                (user_id, university_id),
            )
            existing_rows = cur.fetchall()
            existing_titles = {str(r["title"]).strip().lower() for r in existing_rows}
            existing_cats = {
                str(r["category"]).strip().lower()
                for r in existing_rows
                if str(r["category"] or "").strip().lower() != "general"
            }

            level = str(profile.get("application_level") or "graduate")
            major = str(profile.get("bachelor_major") or "")
            course_type = str(profile.get("course_type") or "either_unsure")
            prior_edu = str(profile.get("prior_education") or profile.get("bachelor_degree") or "")
            program = str(uni.get("program") or profile.get("target_us_program") or profile.get("target_us_master_program") or "")

            specs = build_university_documents(
                str(uni["name"]),
                program,
                level=level,
                major=major,
                course_type=course_type,
                prior_education=prior_edu,
            )
            now = datetime.now(timezone.utc).isoformat()
            created: list[dict[str, Any]] = []
            for spec in specs:
                t_norm = spec["title"].strip().lower()
                c_norm = spec["category"].strip().lower()
                if t_norm in existing_titles or (c_norm in existing_cats and c_norm in {"english", "testing", "financial"}):
                    continue
                doc_id = new_id("doc")
                cur.execute(
                    f"""
                    INSERT INTO documents
                        (id, user_id, university_id, title, bucket, status, file_ref, notes,
                         requirement_level, category, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, '', {p}, {p}, {p}, {p}, {p})
                    """,
                    (
                        doc_id,
                        user_id,
                        university_id,
                        spec["title"],
                        spec["bucket"],
                        spec["status"],
                        spec["notes"],
                        spec["requirement_level"],
                        spec["category"],
                        now,
                        now,
                    ),
                )
                cur.execute(f"SELECT * FROM documents WHERE id = {p} AND user_id = {p}", (doc_id, user_id))
                created.append(self._row_to_dict(cur.fetchone()))

            if created:
                self._log_activity(
                    cur,
                    user_id,
                    "document",
                    university_id,
                    "requirements_synced",
                    f"Generated {len(created)} requirement(s) for {uni['name']}",
                    {"university_id": university_id, "count": len(created)},
                )
            return created

    def sync_all_university_documents(self, user_id: str) -> dict[str, Any]:
        """Fill missing per-university requirements across every school for user_id."""
        unis = self.list_universities(user_id)
        created_all: list[dict[str, Any]] = []
        for u in unis:
            created_all.extend(self.ensure_university_documents(user_id, u["id"]))
        return {
            "universities_checked": len(unis),
            "documents_created": len(created_all),
            "documents": created_all,
        }

    # --- Workspace Hydration & Fall 2027 Quickstart Defaults ---

    def get_workspace_state(self, user_id: str) -> dict[str, Any]:
        """Return full tenant-isolated overview + tables for instant MCP App UI hydration."""
        from app.requirements import classify_subject
        from app.visa_probability import compute_visa_probability

        overview = self.get_dashboard_overview(user_id)
        exported = self.export_state(user_id)
        uploaded_files = self.list_uploaded_files(user_id)
        overview.setdefault("totals", {})["uploaded_files"] = len(uploaded_files)
        prof = overview.get("student_profile") or {}
        subject_profile = classify_subject(
            str(prof.get("target_us_program") or prof.get("target_us_master_program") or ""),
            str(prof.get("bachelor_major") or ""),
            str(prof.get("application_level") or "graduate"),
        )
        workspace = {
            "user_id": user_id,
            "generated_at": overview["generated_at"],
            "onboarding_required": overview["onboarding_required"],
            "student_profile": overview["student_profile"],
            "subject_profile": subject_profile,
            "overview": overview,
            "tables": exported["tables"],
            "uploaded_files": uploaded_files,
        }
        workspace["visa_probability"] = compute_visa_probability(workspace)
        return workspace

    def seed_quickstart_defaults(self, user_id: str, force: bool = False) -> dict[str, Any]:
        """Idempotently populate zero-PII quickstart defaults tailored to student_profile if present."""
        p = self._ph()
        if not force:
            with self._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    f"SELECT COUNT(*) AS cnt FROM universities WHERE user_id = {p}",
                    (user_id,),
                )
                if int(cur.fetchone()["cnt"]) > 0:
                    return {
                        "seeded": False,
                        "reason": "workspace_already_has_data",
                        "overview": self.get_dashboard_overview(user_id),
                    }
        else:
            # Preserve saved student_profile while resetting operational tables.
            with self._connect() as conn:
                cur = conn.cursor()
                for table in OPERATIONAL_TABLES:
                    cur.execute(f"DELETE FROM {table} WHERE user_id = {p}", (user_id,))

        profile = self.get_student_profile(user_id)
        app_level = (profile or {}).get("application_level") or "graduate"
        is_undergrad = app_level == "undergraduate"
        is_internship = app_level == "internship"
        intake_season = (profile or {}).get("intake_season") or "auto"
        requested_term = (profile or {}).get("target_term") or ""
        target_term, prio_dl, reg_dl, _ = _resolve_term_and_deadlines(
            application_level=app_level,
            requested_term=requested_term,
            intake_season=intake_season,
        )
        alt_prio_dl = _shift_iso_date(prio_dl, 14)
        later_reg_dl = _shift_iso_date(reg_dl, 90)
        task_due_early = _shift_iso_date(prio_dl, -26)
        task_due_mid = _shift_iso_date(prio_dl, -21)
        task_due_prep = _shift_iso_date(prio_dl, -16)
        task_due_outreach = _shift_iso_date(prio_dl, -11)
        task_due_visa = _shift_iso_date(reg_dl, 90)

        target_program = (
            (profile or {}).get("target_us_program")
            or (profile or {}).get("target_us_master_program")
            or (
                "Hotel & Hospitality J-1 Internship"
                if is_internship
                else ("B.S. Computer Science" if is_undergrad else "MS Computer Science")
            )
        )
        prior_edu = (
            (profile or {}).get("prior_education")
            or (profile or {}).get("bachelor_degree")
            or (
                "Bachelor's in Hotel Management (Final Year)"
                if is_internship
                else ("High School / +2" if is_undergrad else "your completed bachelor's degree")
            )
        )
        active_route = (profile or {}).get("application_route") or (
            "direct_host_plus_sponsor"
            if is_internship
            else ("common_app_direct" if is_undergrad else "hybrid_both")
        )
        is_direct = active_route == "direct_university_rep"
        readiness = (profile or {}).get("undergrad_doc_readiness") or {}

        from app.requirements import classify_subject

        subj_info = classify_subject(
            target_program,
            str((profile or {}).get("bachelor_major") or ""),
            app_level,
        )

        now = utc_now_iso()
        if is_internship:
            if subj_info["key"] == "hospitality_hotel" or subj_info["key"] == "general":
                uni_specs = [
                    (
                        "Marriott International",
                        target_program,
                        "prep",
                        "priority_cutoff_alert",
                        prio_dl,
                        reg_dl,
                        "Paid hourly stipend + meals on shift (housing varies)",
                        "https://careers.marriott.com/",
                        "Direct hotel HR route: pair offer with self-arranged J-1 sponsor to save ~$1,200–$2,000.",
                    ),
                    (
                        "Hilton Worldwide",
                        target_program,
                        "prep",
                        "priority_cutoff_alert",
                        prio_dl,
                        reg_dl,
                        "Paid Front Office / F&B stipend + shift meals",
                        "https://jobs.hilton.com/",
                        "Confirm property-specific staff housing subsidy before accepting offer.",
                    ),
                    (
                        "Hyatt Hotels Corporation",
                        target_program,
                        "prep",
                        "researching",
                        alt_prio_dl,
                        reg_dl,
                        "Paid internship + resort housing options",
                        "https://careers.hyatt.com/",
                        "Structured Culinary, F&B, and Rooms Division DS-7002 rotations.",
                    ),
                    (
                        "Four Seasons Hotels & Resorts",
                        target_program,
                        "prep",
                        "researching",
                        alt_prio_dl,
                        reg_dl,
                        "Paid luxury training + meals on duty",
                        "https://jobs.fourseasons.com/",
                        "Strong luxury brand prestige supports J-1 DS-7002 credibility.",
                    ),
                    (
                        "The Ritz-Carlton",
                        target_program,
                        "prep",
                        "researching",
                        alt_prio_dl,
                        reg_dl,
                        "Paid hospitality leadership track + shift meals",
                        "https://careers.marriott.com/",
                        "Verify self-arranged sponsor acceptance (HRC / Alliance Abroad / CIEE).",
                    ),
                    (
                        "Omni Hotels & Resorts",
                        target_program,
                        "prep",
                        "researching",
                        reg_dl,
                        later_reg_dl,
                        "Paid stipend + subsidized staff housing at select resorts",
                        "https://careers.omnihotels.com/",
                        "Strong resort F&B and Rooms Division housing support.",
                    ),
                    (
                        "The Broadmoor",
                        target_program,
                        "prep",
                        "researching",
                        reg_dl,
                        later_reg_dl,
                        "Paid 5-star resort training + employee housing",
                        "https://www.broadmoor.com/careers",
                        "Check monthly employee housing deduction against hourly wage.",
                    ),
                    (
                        "HRC International (J-1 Sponsor)",
                        target_program,
                        "prep",
                        "researching",
                        prio_dl,
                        reg_dl,
                        "Designated J-1 Sponsor — compare Self-Arranged vs Full Placement fee",
                        "https://www.hrc-international.com/",
                        "Request itemized self-arranged DS-2019 fee vs full-placement fee + refund policy.",
                    ),
                ]
            else:
                uni_specs = [
                    (
                        "Cultural Vistas (J-1 Sponsor)",
                        target_program,
                        "prep",
                        "priority_cutoff_alert",
                        prio_dl,
                        reg_dl,
                        "Self-arranged DS-2019 sponsor (strong for STEM/Business/Design)",
                        "https://culturalvistas.org/",
                        "Compare self-arranged DS-2019 fee vs full-placement fees.",
                    ),
                    (
                        "Intrax (J-1 Sponsor)",
                        target_program,
                        "prep",
                        "priority_cutoff_alert",
                        prio_dl,
                        reg_dl,
                        "Designated J-1 Intern/Trainee sponsor",
                        "https://www.intraxinternships.com/",
                        "Ask about DS-7002 turnaround time and visa-denial refund terms.",
                    ),
                    (
                        "InterExchange (J-1 Sponsor)",
                        target_program,
                        "prep",
                        "researching",
                        alt_prio_dl,
                        reg_dl,
                        "Cost-competitive self-arranged DS-2019 sponsor",
                        "https://www.interexchange.org/",
                        "Verify health insurance inclusion and host EIN requirements.",
                    ),
                    (
                        "CIEE (J-1 Sponsor)",
                        target_program,
                        "prep",
                        "researching",
                        alt_prio_dl,
                        reg_dl,
                        "J-1 Intern/Trainee sponsor with global support",
                        "https://www.ciee.org/",
                        "Compare total upfront fee + mandatory insurance cost.",
                    ),
                    (
                        "Alliance Abroad (J-1 Sponsor)",
                        target_program,
                        "prep",
                        "researching",
                        alt_prio_dl,
                        reg_dl,
                        "Self-arranged & host-matched J-1 placements",
                        "https://www.allianceabroad.com/",
                        "Request itemized fee sheet before committing.",
                    ),
                    (
                        f"Target U.S. Host #1 ({subj_info['label']})",
                        target_program,
                        "prep",
                        "researching",
                        reg_dl,
                        later_reg_dl,
                        "Target paid internship ($1,800+/mo est.)",
                        "",
                        "Replace with specific U.S. company offering paid DS-7002 training.",
                    ),
                    (
                        f"Target U.S. Host #2 ({subj_info['label']})",
                        target_program,
                        "prep",
                        "researching",
                        reg_dl,
                        later_reg_dl,
                        "Check stipend vs local housing affordability",
                        "",
                        "Verify supervisor credentials and structured training phases.",
                    ),
                    (
                        f"Target U.S. Host #3 ({subj_info['label']})",
                        target_program,
                        "prep",
                        "researching",
                        reg_dl,
                        later_reg_dl,
                        "Confirm remote/hybrid limits (J-1 requires mostly on-site)",
                        "",
                        "Ensure host can sign Form DS-7002 promptly.",
                    ),
                ]
        elif is_undergrad:
            uni_specs = [
                (
                    "Purdue University",
                    target_program,
                    "prep",
                    "priority_cutoff_alert",
                    prio_dl,
                    reg_dl,
                    "Merit / Presidential Scholarship priority (EA)",
                    "https://www.admissions.purdue.edu/",
                    f"Early Action / priority scholarship deadline {prio_dl}. Regular deadline {reg_dl}.",
                ),
                (
                    "University of Georgia (UGA)",
                    target_program,
                    "prep",
                    "priority_cutoff_alert",
                    prio_dl,
                    reg_dl,
                    "Classic Scholars / Honors priority",
                    "https://www.admissions.uga.edu/",
                    f"Verify EA/priority scholarship cutoff {prio_dl}.",
                ),
                (
                    "University of Illinois Urbana-Champaign (UIUC)",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "Merit aid & Honors College review",
                    "https://www.admissions.illinois.edu/",
                    "Apply via Common App or myIllini; check major-specific prerequisites.",
                ),
                (
                    "Arizona State University (ASU)",
                    target_program,
                    "prep",
                    "researching",
                    prio_dl,
                    reg_dl,
                    "New American University Scholarship",
                    "https://admission.asu.edu/first-year",
                    "Rolling/early review strongly improves merit scholarship awards.",
                ),
                (
                    "University of Minnesota Twin Cities",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "Global Excellence Scholarship",
                    "https://admissions.tc.umn.edu/",
                    "Check Honors and undergraduate research program links.",
                ),
                (
                    "University of Colorado Boulder",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "Chancellor's Achievement Scholarship",
                    "https://www.colorado.edu/admissions/",
                    "Confirm Common App essay and supplemental prompt requirements.",
                ),
                (
                    "University of Texas at Dallas (UTD)",
                    target_program,
                    "prep",
                    "researching",
                    reg_dl,
                    later_reg_dl,
                    "Academic Excellence Scholarship (AES)",
                    "https://enroll.utdallas.edu/",
                    f"Priority scholarship milestone {reg_dl}.",
                ),
                (
                    "Michigan State University",
                    target_program,
                    "prep",
                    "researching",
                    prio_dl,
                    reg_dl,
                    "International Tuition Grant & Honors",
                    "https://admissions.msu.edu/",
                    "Strong merit scholarship options for international first-year applicants.",
                ),
                (
                    "University of South Florida (USF)",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    later_reg_dl,
                    "USF International Merit Scholarships",
                    "https://www.usf.edu/admissions/freshmen/",
                    "Check SAT/ACT and English proficiency scholarship thresholds.",
                ),
            ]
            doc_specs = [
                # Undergraduate Admissions packet (6) mapped directly to undergrad_doc_readiness
                (
                    "High School Transcripts (Grades 9–12)",
                    "admissions",
                    *_map_readiness_to_doc(
                        readiness.get("high_school_transcripts"),
                        "in_progress",
                        "Official school-sealed transcripts and English translation if needed.",
                    ),
                ),
                (
                    "+2 / Board Exam Certificate",
                    "admissions",
                    *_map_readiness_to_doc(
                        readiness.get("board_exam_certificate"),
                        "in_progress",
                        "NEB / +2 / A-Levels / IB / CBSE final or predicted grades certificate.",
                    ),
                ),
                (
                    "English Proficiency (IELTS / TOEFL / Duolingo)",
                    "admissions",
                    *_map_readiness_to_doc(
                        readiness.get("english_proficiency"),
                        "in_progress",
                        "Schedule official score sends to Common App universities early.",
                    ),
                ),
                (
                    "SAT / ACT Score Plan",
                    "admissions",
                    *_map_readiness_to_doc(
                        readiness.get("sat_act_status"),
                        "in_progress",
                        "Verify test-required vs test-optional and merit scholarship score thresholds.",
                    ),
                ),
                (
                    "Common App Personal Essay & Supplements",
                    "admissions",
                    *_map_readiness_to_doc(
                        readiness.get("personal_essay"),
                        "in_progress",
                        "650-word Common App essay aligned with your target major and F-1 story.",
                    ),
                ),
                (
                    "Counselor Report & Teacher LORs",
                    "admissions",
                    *_map_readiness_to_doc(
                        readiness.get("counselor_teacher_lors"),
                        "missing",
                        "Invite school counselor and 2 core-subject teachers via Common App.",
                    ),
                ),
                # F-1 Visa packet (7) including financial_support_docs & valid_passport
                (
                    "Official Admission & Scholarship Letter",
                    "visa",
                    "missing",
                    "Save PDF showing program dates, major, and merit scholarship terms.",
                ),
                (
                    "Form I-20 (Verify SEVIS ID & Dates)",
                    "visa",
                    "missing",
                    "Verify spelling and date of birth match passport exactly.",
                ),
                (
                    "SEVIS I-901 Fee Payment Receipt",
                    "visa",
                    "missing",
                    "Print confirmation receipt for consular visa interview.",
                ),
                (
                    "DS-160 Confirmation Page",
                    "visa",
                    "missing",
                    "Keep barcode confirmation; do not store ID numbers in notes.",
                ),
                (
                    "Valid Passport (6+ Months Validity)",
                    "visa",
                    *_map_readiness_to_doc(
                        readiness.get("valid_passport"),
                        "ready",
                        "Confirm validity extends 6+ months past U.S. entry date.",
                    ),
                ),
                (
                    "Financial Support & Bank Sponsor Letters",
                    "visa",
                    *_map_readiness_to_doc(
                        readiness.get("financial_support_docs"),
                        "missing",
                        "Keep originals offline; never paste account numbers here.",
                    ),
                ),
                (
                    "Original High School / Board Certificates",
                    "visa",
                    "ready",
                    "Folder ready for consular interview.",
                ),
            ]
        else:
            uni_specs = [
                (
                    "Purdue University",
                    target_program,
                    "prep",
                    "priority_cutoff_alert",
                    prio_dl,
                    reg_dl,
                    "Merit & GA/TA priority" if is_direct else "TA/RA funding priority",
                    "https://www.purdue.edu/gradschool/",
                    f"Priority funding cutoff {prio_dl}. Final milestone {reg_dl}.",
                ),
                (
                    "University of Georgia (UGA)",
                    target_program,
                    "prep",
                    "priority_cutoff_alert",
                    prio_dl,
                    reg_dl,
                    "Assistantship priority review",
                    "https://grad.uga.edu/",
                    f"Verify assistantship priority cutoff {prio_dl}.",
                ),
                (
                    "University of Illinois Urbana-Champaign (UIUC)",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "Merit aid & department GA/TA" if is_direct else "Competitive RA/TA support",
                    "https://grad.illinois.edu/",
                    "Verify program track (thesis vs coursework) and prerequisite match.",
                ),
                (
                    "University of Wisconsin–Madison",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "TA/PA funding review",
                    "https://grad.wisc.edu/",
                    "Check department funding deadlines and faculty/rep contacts.",
                ),
                (
                    "North Carolina State University (NCSU)",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "Department fellowships & GA/TA",
                    "https://grad.ncsu.edu/",
                    "Prepare concise academic/project summary for outreach.",
                ),
                (
                    "Arizona State University (ASU)",
                    target_program,
                    "prep",
                    "researching",
                    prio_dl,
                    reg_dl,
                    "Merit & RA/TA opportunities",
                    "https://admission.asu.edu/graduate",
                    "Early review improves merit scholarship chances.",
                ),
                (
                    "University of Minnesota Twin Cities",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "TA/RA support available",
                    "https://grad.umn.edu/",
                    "Confirm direct admissions contact or 2 aligned faculty advisors.",
                ),
                (
                    "University of Colorado Boulder",
                    target_program,
                    "prep",
                    "researching",
                    alt_prio_dl,
                    reg_dl,
                    "Scholarship & assistantship options",
                    "https://www.colorado.edu/graduateschool/",
                    "Confirm thesis vs coursework track deadlines.",
                ),
                (
                    "University of Texas at Dallas (UTD)",
                    target_program,
                    "prep",
                    "researching",
                    reg_dl,
                    later_reg_dl,
                    "Scholarship priority review",
                    "https://graduate.utdallas.edu/",
                    f"Priority scholarship milestone {reg_dl}.",
                ),
            ]
            doc_specs = [
                # Admissions packet (6)
                ("Academic CV (2-page research format)", "admissions", "in_progress", "Include GPA, projects, publications, and skills."),
                ("Statement of Purpose (Tailored per program)", "admissions", "in_progress", "Align academic goals cleanly with F-1 visa story."),
                ("Combined Academic Transcripts PDF", "admissions", "ready", "Unofficial combined PDF for portal uploads."),
                ("Official English Test Scores (IELTS/TOEFL)", "admissions", "in_progress", "Schedule official ETS/IELTS score sends early."),
                ("3 Letters of Recommendation (LORs)", "admissions", "missing", "Send packet & early reminder to recommenders."),
                ("GitHub / Research Portfolio Summary", "admissions", "ready", "Public links only; no private credentials."),
                # F-1 Visa packet (7)
                ("Official Admission & Funding Letter", "visa", "missing", "Save PDF showing program dates and assistantship terms."),
                ("Form I-20 (Verify SEVIS ID & Dates)", "visa", "missing", "Verify spelling matches passport exactly."),
                ("SEVIS I-901 Fee Payment Receipt", "visa", "missing", "Print confirmation receipt for visa interview."),
                ("DS-160 Confirmation Page", "visa", "missing", "Keep barcode confirmation; do not store ID numbers in notes."),
                ("Valid Passport (6+ Months Validity)", "visa", "ready", "Confirm validity extends 6+ months past entry date."),
                ("Financial Sponsorship & Bank Support Letters", "visa", "missing", "Keep originals offline; never paste account numbers here."),
                ("Original Academic Transcripts & Certificates", "visa", "ready", "Folder ready for consular interview."),
            ]

        from app.requirements import build_core_documents, build_university_documents

        bachelor_major = str((profile or {}).get("bachelor_major") or "")
        course_type = str((profile or {}).get("course_type") or "either_unsure")
        core_doc_specs = build_core_documents(
            level=app_level,
            program=target_program,
            major=bachelor_major,
            course_type=course_type,
            readiness=readiness,
        )

        with self._connect() as conn:
            cur = conn.cursor()
            uni_ids: list[str] = []
            uni_names: list[tuple[str, str]] = []
            for name, program, phase, status, u_prio, u_final, funding, portal, notes in uni_specs:
                uid = new_id("uni")
                uni_ids.append(uid)
                uni_names.append((uid, name))
                cur.execute(
                    f"""
                    INSERT INTO universities
                        (id, user_id, name, program, term, phase, status, priority_deadline,
                         final_deadline, funding_signal, portal_url, notes, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (uid, user_id, name, program, target_term, phase, status, u_prio, u_final, funding, portal, notes, now, now),
                )
            purdue_id = uni_ids[0]

            if is_internship:
                primary_host_name = uni_names[0][1] if uni_names else "Host Organization"
                draft_1 = (
                    purdue_id,
                    f"{primary_host_name} HR / Internship Recruiting",
                    "hr",
                    f"J-1 {target_program} Application ({target_term}) — Stipend, Housing & DS-7002",
                    (
                        f"Hello {primary_host_name} Recruiting Team,\n\n"
                        f"I am currently pursuing {prior_edu} and preparing for a structured U.S. J-1 "
                        f"internship in {target_program} starting around {target_term}.\n\n"
                        "Could you confirm whether your upcoming cohort accepts self-arranged J-1 interns "
                        "(using a designated sponsor for DS-7002/DS-2019), the expected monthly/hourly stipend, "
                        "meals on shift, and whether subsidized or staff housing is available?\n\n"
                        "I have attached my updated CV and would welcome a brief interview.\n\n"
                        "Best regards,\n[Your Name]"
                    ),
                    "Attach 1–2 page CV with practical rotations and references.",
                )
                draft_2 = (
                    purdue_id,
                    "J-1 Sponsor Coordinator (HRC / Alliance Abroad / CIEE)",
                    "sponsor",
                    f"Self-Arranged vs Full Placement Fee Comparison — J-1 {target_program}",
                    (
                        f"Hello J-1 Sponsor Team,\n\n"
                        f"I am preparing for a {target_term} J-1 internship in {target_program} "
                        f"while completing {prior_edu}.\n\n"
                        "Could you send an itemized fee comparison between:\n"
                        "1. Self-Arranged DS-2019 sponsorship (if I secure my own host offer), and\n"
                        "2. Full-Service Placement.\n\n"
                        "Please include required J-1 health insurance, SEVIS I-901 ($220), expected "
                        "DS-7002/DS-2019 processing time, and your refund policy if the visa is denied.\n\n"
                        "Thank you,\n[Your Name]"
                    ),
                    "No attachment required yet; share CV if requesting eligibility pre-check.",
                )
                draft_3 = (
                    None,
                    "University Registrar / Department Chair",
                    "recommender",
                    f"Request for Enrollment Verification & NOC — Pre-Graduation J-1 Internship ({target_term})",
                    (
                        f"Dear Registrar / Department Chair,\n\n"
                        f"As an enrolled student in {prior_edu}, I am applying for an international "
                        f"practical training internship ({target_program}) under the U.S. J-1 Intern category "
                        f"for {target_term}, with the clear plan to return and complete my remaining degree requirements.\n\n"
                        "Could your office issue (1) an official Enrollment Verification letter listing my "
                        "remaining semesters and expected graduation date, and (2) a No Objection Certificate (NOC)?\n\n"
                        "Thank you for your support.\n\n"
                        "Sincerely,\n[Your Name]"
                    ),
                    "Provide student ID and expected internship dates to registrar offline.",
                )
                task_specs = [
                    (purdue_id, "Check host stipend vs sponsor fees & housing cost", "prep", task_due_early, "high", "open", "Use the Visa & Cost Estimator to confirm net outcome before paying any placement fee."),
                    (None, "Request Enrollment Verification & NOC from university registrar", "prep", task_due_mid, "high", "open", "Required for J-1 eligibility AND 214(b) return-to-graduate proof."),
                    (purdue_id, "Draft Form DS-7002 training rotation plan", "outreach", task_due_prep, "high", "in_progress", "Outline phased rotations (e.g., Front Office, F&B, Operations) matching your degree."),
                    (None, "Complete mock J-1 sponsor English oral interview", "outreach", task_due_outreach, "medium", "open", "Practice 30–60s answers on hospitality/field service scenarios and training goals."),
                    (None, "Run J-1 visa mock interview (return-to-graduate ties & funding)", "visa", task_due_visa, "high", "open", "Focus on returning to complete your Bachelor's degree, DS-7002 fit, and upfront cost buffer."),
                ]
                reply_sender = "Sample Hospitality HR / J-1 Sponsor (Template)"
                reply_role = "hr"
                reply_summary = (
                    "Sample triage entry: confirmed self-arranged J-1 interns are welcome, shared hourly stipend + staff housing option, and requested DS-7002 rotation preferences."
                )
                visa_specs = [
                    (
                        "home_ties",
                        "You have not graduated yet — why will you return home after this J-1 internship?",
                        "I am enrolled in my Bachelor's program and will return to finish my final semester and graduate.",
                        f"I am completing {prior_edu} and have an official NOC and enrollment letter from my university confirming my remaining credits. I must return right after this {target_program} internship to finish my degree, graduate with my cohort, and begin my career back home.",
                        "Strong 214(b) tie: cite Enrollment Verification, NOC, and exact remaining semesters.",
                        4,
                    ),
                    (
                        "funding",
                        "How are you covering sponsor fees, flights, and living expenses for your J-1 internship?",
                        "My upfront fees are covered by family savings/buffer and my monthly living costs are offset by the paid internship stipend.",
                        "My upfront costs (sponsor fee, $220 SEVIS, $185 MRV, and flight) are covered by [family savings / liquid buffer], and my host provides a paid stipend plus [included/subsidized] housing covering my monthly living costs as reflected on my DS-2019.",
                        "Keep figures exact and match your DS-2019 and bank proof.",
                        4,
                    ),
                    (
                        "program_fit",
                        "How does this U.S. internship connect to your current degree and DS-7002 training plan?",
                        "It gives me structured rotational exposure aligned with my coursework and DS-7002 objectives.",
                        f"This {target_program} internship builds directly on my {prior_edu} coursework through structured, supervised rotations listed on my Form DS-7002 — not routine labor — so I can bring international standards back to my home-country career.",
                        "Emphasize structured training objectives over general work.",
                        4,
                    ),
                ]
            elif is_undergrad:
                draft_1 = (
                    purdue_id,
                    "International Undergraduate Admissions Representative",
                    "admissions",
                    f"{target_term} {target_program} — Common App & Merit Scholarship Inquiry",
                    (
                        f"Hello Undergraduate Admissions Team,\n\n"
                        f"I am completing {prior_edu} and preparing my Common App application to "
                        f"Purdue University's {target_term} {target_program} program.\n\n"
                        "Could you confirm the priority/Early Action deadline for international merit "
                        "scholarships, Honors College consideration, and whether my test/English "
                        "scores may arrive shortly after submission?\n\n"
                        "Thank you for your guidance.\n\n"
                        "Best regards,\n[Your Name]"
                    ),
                    "No attachment required; reference Common App ID if already created.",
                )
                draft_2 = (
                    purdue_id,
                    "[School Counselor / Teacher Name]",
                    "recommender",
                    f"Common App LOR & Transcript Request — {target_term} {target_program} (Priority: {prio_dl})",
                    (
                        f"Dear [Counselor / Teacher Name],\n\n"
                        f"I am applying to U.S. undergraduate {target_program} programs for {target_term} "
                        f"via Common App, with Early Action / priority deadlines starting {prio_dl} and "
                        f"regular deadlines on {reg_dl}.\n\n"
                        "Would you be willing to submit my School Report / Letter of Recommendation on "
                        "Common App? I can share my brag sheet, essay draft, and university list right away.\n\n"
                        "Thank you very much for your support.\n\n"
                        "Best regards,\n[Your Name]"
                    ),
                    "Attach brag sheet, unofficial transcripts, and university deadline table.",
                )
                draft_3 = (
                    purdue_id,
                    "Honors College & Financial Aid Office",
                    "admissions",
                    f"Undergraduate Merit Aid & CSS Profile Question — {target_term} {target_program}",
                    (
                        f"Hello Financial Aid & Honors Team,\n\n"
                        f"As a prospective international first-year student applying to {target_program} "
                        f"for {target_term}, could you share whether CSS Profile is required for merit or "
                        "need-based aid consideration and how students apply to undergraduate research "
                        "programs or Honors College stipends?\n\n"
                        "Thank you for your time.\n\n"
                        "Sincerely,\n[Your Name]"
                    ),
                    "No attachment required.",
                )
                task_specs = [
                    (purdue_id, f"Verify {target_term} Early Action / priority cutoffs ({prio_dl})", "prep", task_due_early, "high", "open", "Check official undergraduate admissions sites and test-optional policy."),
                    (None, "Invite school counselor & 2 teachers on Common App", "outreach", task_due_mid, "high", "open", "Share brag sheet and deadline list early."),
                    (None, "Finalize Common App Personal Essay & transcript PDFs", "prep", task_due_prep, "high", "in_progress", "Keep essay goals aligned with your F-1 visa story."),
                    (purdue_id, "Confirm SAT/ACT & English score sends + fee waiver checks", "outreach", task_due_outreach, "medium", "open", "Review merit scholarship eligibility and CSS Profile requirements."),
                    (None, "Practice 10 timed undergrad F-1 visa mock Q&As (30–45s each)", "visa", task_due_visa, "low", "open", "Cover major choice, sponsor funding, and home-country ties."),
                ]
                reply_sender = "Sample Undergraduate Admissions Representative (Template)"
                reply_role = "admissions"
                reply_summary = (
                    f"Sample triage entry: confirmed Common App review timeline and shared merit scholarship / Honors link for {prio_dl} priority cutoff."
                )
                visa_specs = [
                    (
                        "program_fit",
                        "Why did you choose this specific university and undergraduate major?",
                        f"Connect your {prior_edu} coursework directly to {target_program} in 30–45 seconds.",
                        f"I chose [University]'s {target_program} because it builds directly on my {prior_edu} studies with hands-on labs and undergraduate research opportunities, preparing me for a strong career back home.",
                        "Keep it concise, concrete, and aligned with your Common App essay.",
                        4,
                    ),
                    (
                        "funding",
                        "Who is funding your undergraduate education and living expenses?",
                        "State exact sponsor funding and merit scholarships matching your I-20.",
                        "My Bachelor's degree is funded through [merit scholarship / family savings / sponsor income], covering tuition and living costs shown on my Form I-20 without unauthorized off-campus work.",
                        "Match figures directly to your sponsor letter and I-20.",
                        4,
                    ),
                ]
            else:
                if is_direct:
                    draft_1 = (
                        purdue_id,
                        "International Admissions Representative",
                        "admissions",
                        f"{target_term} {target_program} — Direct Application & Scholarship/GA Inquiry",
                        (
                            f"Hello Admissions Team,\n\n"
                            f"I completed {prior_edu} and am preparing my direct application to Purdue University's "
                            f"{target_term} {target_program} program.\n\n"
                            "Could you confirm the eligibility criteria for merit scholarships, campus Graduate "
                            "Assistant (GA) positions, or post-enrollment TA/grader roles for coursework students, "
                            "along with the priority deadline for funding review?\n\n"
                            "Thank you for your guidance.\n\n"
                            "Best regards,\n[Your Name]"
                        ),
                        "Attach 2-page CV/resume if requesting a pre-evaluation.",
                    )
                    draft_3 = (
                        purdue_id,
                        "Department Graduate Coordinator",
                        "admissions",
                        f"Prerequisite & GA Eligibility Check — {target_program} ({target_term})",
                        (
                            f"Hello Graduate Coordinator,\n\n"
                            f"With a background in {prior_edu}, I would like to verify whether my coursework meets "
                            f"all prerequisites for the {target_term} {target_program} program and whether application "
                            "fee waivers or GA roles are available.\n\n"
                            "Thank you for your time.\n\n"
                            "Sincerely,\n[Your Name]"
                        ),
                        "Optional: attach unofficial transcript summary.",
                    )
                    task_4 = (
                        purdue_id,
                        "Approve & send university representative inquiries",
                        "outreach",
                        task_due_outreach,
                        "medium",
                        "open",
                        "Direct route: confirm merit scholarships, GA/grader options, and document checklist.",
                    )
                else:
                    draft_1 = (
                        purdue_id,
                        "[Faculty Advisor Name]",
                        "professor",
                        f"Prospective {target_term} {target_program} Applicant — Research/RA Inquiry",
                        (
                            f"Dear Professor [Last Name],\n\n"
                            f"I completed {prior_edu} and am preparing my application for Purdue University's "
                            f"{target_term} {target_program} program. I closely read your recent work on [specific paper/lab topic].\n\n"
                            "During my undergraduate studies, I worked on [1–2 sentence project summary + concrete result]. "
                            "I would be excited to contribute to similar problems in your group.\n\n"
                            f"Are you planning to advise incoming graduate students or offer RA/TA support for {target_term}? "
                            "I have attached my 2-page CV for your convenience.\n\n"
                            "Best regards,\n[Your Name]"
                        ),
                        "Attach 2-page Academic CV PDF before manual send.",
                    )
                    draft_3 = (
                        purdue_id,
                        "Graduate Admissions Committee",
                        "admissions",
                        f"{target_term} {target_program} Priority Funding Deadline & Assistantship Inquiry",
                        (
                            f"Hello Graduate Admissions Team,\n\n"
                            f"I am preparing my {target_term} {target_program} application (following {prior_edu}) "
                            f"and wanted to confirm whether {prio_dl} is the strict cutoff for priority TA/RA funding "
                            "consideration, and whether recommendation letters and official English scores may arrive shortly after submission.\n\n"
                            "Thank you for your help.\n\n"
                            "Sincerely,\n[Your Name]"
                        ),
                        "No attachment required.",
                    )
                    task_4 = (
                        purdue_id,
                        "Approve & send tailored professor RA/TA outreach drafts",
                        "outreach",
                        task_due_outreach,
                        "medium",
                        "open",
                        "Review each draft and send manually; set 7–10 day follow-up.",
                    )

                draft_2 = (
                    purdue_id,
                    "[Recommender Name]",
                    "recommender",
                    f"LOR Request for {target_term} {target_program} Applications (Priority Cutoff: {prio_dl})",
                    (
                        f"Dear Professor [Last Name],\n\n"
                        f"I am applying to {target_program} programs in the U.S. for {target_term}, with priority funding "
                        f"deadlines starting {prio_dl} (Purdue & UGA) and main milestones on {reg_dl}.\n\n"
                        "Would you be willing to write a strong letter of recommendation on my behalf? "
                        "If yes, I can share my updated CV, SOP draft, transcript summary, and exact portal links right away.\n\n"
                        "Thank you very much for your guidance and time.\n\n"
                        "Best regards,\n[Your Name]"
                    ),
                    "Attach CV, SOP draft, and target deadline table.",
                )
                task_specs = [
                    (purdue_id, f"Verify Purdue & UGA priority funding cutoffs ({prio_dl})", "prep", task_due_early, "high", "open", "Check official program sites before locking submission order."),
                    (None, "Send recommender LOR packets before priority deadline", "outreach", task_due_mid, "high", "open", "Include CV, SOP outline, and portal links."),
                    (None, "Finalize 2-page Academic CV & tailored SOP draft", "prep", task_due_prep, "high", "in_progress", "Keep SOP and F-1 visa story aligned."),
                    task_4,
                    (None, "Practice 10 timed F-1 visa mock Q&As (30–45s each)", "visa", task_due_visa, "low", "open", "Cover program fit, funding, and home-country ties."),
                ]
                reply_sender = "Sample Admissions Representative (Template)" if is_direct else "Sample Faculty Advisor (Template)"
                reply_role = "admissions" if is_direct else "professor"
                reply_summary = (
                    f"Sample triage entry: confirmed direct portal review and shared scholarship/GA link for {prio_dl} priority cutoff."
                    if is_direct
                    else f"Sample triage entry: interested in applicant background; requested CV and link to recent project before {prio_dl} review."
                )
                visa_specs = [
                    (
                        "program_fit",
                        "Why did you choose this specific university and graduate program?",
                        f"Connect your {prior_edu} background directly to {target_program} in 30–45 seconds.",
                        f"I chose [University]'s {target_program} because it builds directly on my {prior_edu} training through [2 courses/focus], preparing me for a role in [specific industry role] back home.",
                        "Keep it concise, concrete, and aligned with your SOP.",
                        4,
                    ),
                    (
                        "funding",
                        "Who is funding your education and living expenses?",
                        "State exact funding sources (assistantship/savings/sponsor) matching your I-20.",
                        "My program is funded through [family savings / graduate assistantship / education loan], covering tuition and living costs shown on my Form I-20 without needing unauthorized off-campus work.",
                        "Match figures directly to your sponsor letter and I-20.",
                        4,
                    ),
                ]

            draft_specs = [draft_1, draft_2, draft_3]
            for u_id, r_name, r_role, subj, body, attach in draft_specs:
                did = new_id("drf")
                cur.execute(
                    f"""
                    INSERT INTO email_drafts
                        (id, user_id, university_id, recipient_name, recipient_role, subject, body,
                         attachment_reminder, status, approved_at, reviewer_note, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, 'draft', NULL, '', {p}, {p})
                    """,
                    (did, user_id, u_id, r_name, r_role, subj, body, attach, now, now),
                )

            for spec in core_doc_specs:
                doc_id = new_id("doc")
                cur.execute(
                    f"""
                    INSERT INTO documents
                        (id, user_id, university_id, title, bucket, status, file_ref, notes,
                         requirement_level, category, created_at, updated_at)
                    VALUES ({p}, {p}, NULL, {p}, {p}, {p}, '', {p}, {p}, {p}, {p}, {p})
                    """,
                    (
                        doc_id,
                        user_id,
                        spec["title"],
                        spec["bucket"],
                        spec["status"],
                        spec["notes"],
                        spec["requirement_level"],
                        spec["category"],
                        now,
                        now,
                    ),
                )

            uni_doc_count = 0
            for u_id, u_name in uni_names:
                u_specs = build_university_documents(
                    u_name,
                    target_program,
                    level=app_level,
                    major=bachelor_major,
                    course_type=course_type,
                    prior_education=prior_edu,
                )
                for spec in u_specs:
                    doc_id = new_id("doc")
                    cur.execute(
                        f"""
                        INSERT INTO documents
                            (id, user_id, university_id, title, bucket, status, file_ref, notes,
                             requirement_level, category, created_at, updated_at)
                        VALUES ({p}, {p}, {p}, {p}, {p}, {p}, '', {p}, {p}, {p}, {p}, {p})
                        """,
                        (
                            doc_id,
                            user_id,
                            u_id,
                            spec["title"],
                            spec["bucket"],
                            spec["status"],
                            spec["notes"],
                            spec["requirement_level"],
                            spec["category"],
                            now,
                            now,
                        ),
                    )
                    uni_doc_count += 1

            for u_id, title, phase, due, prio, status, notes in task_specs:
                tid = new_id("tsk")
                cur.execute(
                    f"""
                    INSERT INTO future_tasks
                        (id, user_id, university_id, title, phase, due_date, priority, status, notes, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (tid, user_id, u_id, title, phase, due, prio, status, notes, now, now),
                )

            rep_id = new_id("rep")
            cur.execute(
                f"""
                INSERT INTO incoming_replies
                    (id, user_id, university_id, sender_name, sender_role, subject,
                     summary, sentiment, next_step, received_at, created_at)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, 'positive', {p}, {p}, {p})
                """,
                (
                    rep_id,
                    user_id,
                    purdue_id,
                    reply_sender,
                    reply_role,
                    f"Re: Prospective {target_term} {target_program} Applicant",
                    reply_summary,
                    "Replace with real replies as they arrive; draft concise follow-up for approval.",
                    now,
                    now,
                ),
            )

            for cat, q, ua, ra, crit, score in visa_specs:
                vid = new_id("vqa")
                cur.execute(
                    f"""
                    INSERT INTO visa_qa_sessions
                        (id, user_id, category, question, user_answer, refined_answer,
                         critique, readiness_score, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                    """,
                    (vid, user_id, cat, q, ua, ra, crit, score, now, now),
                )

            counts = {
                "universities": len(uni_specs),
                "email_drafts": len(draft_specs),
                "documents": len(core_doc_specs) + uni_doc_count,
                "core_documents": len(core_doc_specs),
                "university_specific_documents": uni_doc_count,
                "future_tasks": len(task_specs),
                "incoming_replies": 1,
                "visa_qa_sessions": len(visa_specs),
            }
            self._log_activity(
                cur,
                user_id,
                "quickstart",
                target_term.lower().replace(" ", "-"),
                "seeded",
                f"Seeded {app_level} {target_term} quickstart defaults for {target_program} (route={active_route})",
                {"counts": counts, "force": force, "application_level": app_level, "route": active_route},
            )

        return {
            "seeded": True,
            "counts": counts,
            "overview": self.get_dashboard_overview(user_id),
        }
