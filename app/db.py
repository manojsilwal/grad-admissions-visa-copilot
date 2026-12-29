"""Persistent multi-user data store (SQLite default, PostgreSQL drop-in).

Every table is strictly partitioned by `user_id` and every mutation appends a
timestamped entry to `activity_history` inside the same database transaction.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import Settings

from app.models import (
    DocumentUpdate,
    DraftApprove,
    DraftCreate,
    DraftEdit,
    ReplyLog,
    TaskUpsert,
    UniversityUpsert,
    VisaAnswerSave,
)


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


TABLE_NAMES = (
    "universities",
    "email_drafts",
    "documents",
    "incoming_replies",
    "future_tasks",
    "activity_history",
    "visa_qa_sessions",
)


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
            "metadata_json": json.dumps(metadata or {}, ensure_ascii=False),
            "created_at": utc_now_iso(),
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
        self._seed_default_oauth_client()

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

        return {
            "user_id": user_id,
            "generated_at": utc_now_iso(),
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
            return self._row_to_dict(cur.fetchone())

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
                        file_ref = {p}, notes = {p}, updated_at = {p}
                    WHERE id = {p} AND user_id = {p}
                    """,
                    (
                        payload.university_id,
                        payload.title,
                        payload.bucket,
                        payload.status,
                        payload.file_ref,
                        payload.notes,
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
                        (id, user_id, university_id, title, bucket, status, file_ref, notes, created_at, updated_at)
                    VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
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
