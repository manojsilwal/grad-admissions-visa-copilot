"""Grouped MCP tools + interactive MCP Apps metadata + legacy tool dispatch compatibility."""

from __future__ import annotations

import random
from typing import Any

from app.config import get_settings
from app.db import GradVisaStore
from app.models import (
    DiscoverArgs,
    DocumentUpdate,
    DraftApprove,
    DraftCreate,
    DraftEdit,
    ManageApplicationsArgs,
    ManageCommunicationsArgs,
    OpenCopilotDashboardArgs,
    PracticeVisaInterviewArgs,
    ReplyLog,
    TaskUpsert,
    UniversityUpsert,
    VisaAnswerSave,
)

MCP_APP_URI = "ui://grad-visa/command-center.html"
MCP_APP_MIME = "text/html;profile=mcp-app"

UNDERGRAD_DOC_QUESTIONS: list[dict[str, str]] = [
    {
        "key": "high_school_transcripts",
        "question": "Do you have official High School transcripts (Grades 9–12 / 9–11) ready (ready / in_progress / missing / not_applicable)?",
    },
    {
        "key": "board_exam_certificate",
        "question": "Do you have your +2 / Board Exam Certificate (NEB / A-Levels / IB / CBSE) or predicted grades ready?",
    },
    {
        "key": "english_proficiency",
        "question": "Have you completed an English proficiency test (IELTS / TOEFL / Duolingo) or scheduled score sends?",
    },
    {
        "key": "sat_act_status",
        "question": "What is your SAT / ACT score status (ready / in_progress / missing / not_applicable for test-optional)?",
    },
    {
        "key": "personal_essay",
        "question": "Is your Common App Personal Essay (and supplemental essays) ready or in progress?",
    },
    {
        "key": "counselor_teacher_lors",
        "question": "Are your School Counselor report and 2 Teacher Letters of Recommendation lined up?",
    },
    {
        "key": "financial_support_docs",
        "question": "Are your family bank/sponsor financial support letters ready for I-20 / visa review?",
    },
    {
        "key": "valid_passport",
        "question": "Do you have a valid passport with at least 6+ months validity past your intended U.S. entry date?",
    },
]

ONBOARDING_QUESTIONS: list[dict[str, str]] = [
    {
        "field": "application_level",
        "question": "Are you applying for an Undergraduate (Bachelor's), Graduate (Master's / PhD), or J-1 Internship program in the U.S.?",
    },
    {
        "field": "prior_education",
        "question": "What prior education have you completed or are finishing (High School / +2 / A-Levels / IB for undergrad, or Bachelor's degree + major/GPA/test scores for grad)?",
    },
    {
        "field": "target_us_program",
        "question": "Which U.S. program and intake season do you want to target (e.g., B.S. Computer Science or MS Computer Science; intake_season: fall, spring, summer, winter, or auto based on today's date)?",
    },
    {
        "field": "application_route",
        "question": "For Undergraduate, we recommend Common App / direct university portal (`common_app_direct`). For Graduate, are you targeting thesis/research (`professor_ra_ta_ga`), coursework/professional (`direct_university_rep`), hybrid (`hybrid_both`), or `auto_recommend`?",
    },
    {
        "field": "undergrad_doc_readiness",
        "question": "If applying as an Undergraduate, share your readiness status (ready / in_progress / missing / not_applicable) for each item in undergrad_doc_questions (transcripts, board exam cert, English test, SAT/ACT, Common App essay, counselor/teacher LORs, financial letters, valid passport).",
    },
]

VISA_QUESTION_BANK: dict[str, list[dict[str, str]]] = {
    "program_fit": [
        {
            "question": "Why did you choose this specific university and program?",
            "coaching_tip": "Name one concrete lab, course sequence, or faculty area and tie it to your prior education/work background in 30-45 seconds.",
        },
        {
            "question": "Why are you pursuing this degree now instead of continuing to work?",
            "coaching_tip": "Show a clear skill gap that the degree directly closes for your next career step.",
        },
        {
            "question": "How many universities did you apply to, and which others admitted you?",
            "coaching_tip": "Answer honestly and calmly; explain briefly why your final choice fits best academically.",
        },
    ],
    "funding": [
        {
            "question": "Who is sponsoring your education, and how are tuition and living costs covered?",
            "coaching_tip": "State exact annual sources (scholarship/assistantship, family savings, education loan) matching your I-20 and financial letters.",
        },
        {
            "question": "What does your sponsor do for a living?",
            "coaching_tip": "Give a concise, factual summary of role/business and income stability without rambling.",
        },
    ],
    "home_ties": [
        {
            "question": "What do you plan to do after graduating from this program?",
            "coaching_tip": "Describe a concrete career path and clear intention to return to your home country with these new skills.",
        },
        {
            "question": "Why not stay in the United States permanently after your degree?",
            "coaching_tip": "Keep it honest and grounded in family, career opportunities, or long-term plans back home.",
        },
    ],
    "academic_history": [
        {
            "question": "Can you briefly summarize your academic background and how it connects to this degree?",
            "coaching_tip": "Highlight 1-2 relevant projects, coursework, or research experiences in plain language.",
        },
        {
            "question": "How do you explain any gap year or lower grade in your transcript?",
            "coaching_tip": "Be direct, own the context briefly, and pivot to how you grew or performed afterward.",
        },
    ],
    "general": [
        {
            "question": "What will you do during your first semester to succeed in this program?",
            "coaching_tip": "Keep it focused on coursework, labs, and academic goals—not part-time work.",
        },
        {
            "question": "Do you have relatives currently living in the United States?",
            "coaching_tip": "Answer strictly truthfully and keep the response short and matter-of-fact.",
        },
    ],
}


def _ui_meta(*, entrypoints: bool = False) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "ui": {"resourceUri": MCP_APP_URI, "visibility": ["model", "app"]},
        "ui/resourceUri": MCP_APP_URI,
    }
    if entrypoints:
        meta["com.google.antigravity/ui"] = {
            "entrypoints": [
                {"type": "aux_pane", "title": "Grad & Visa Copilot"},
                {"type": "global", "title": "Grad & Visa Copilot"},
            ]
        }
    return meta


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "open_copilot_dashboard",
        "title": "Open Grad & Visa Command Center",
        "description": (
            "Open the interactive Grad & Visa Command Center UI inline in chat with all tabs "
            "(including Discover Live Scan) hydrated in a single read-only call. On initial setup "
            "(when onboarding_required is true), returns onboarding_questions and undergrad_doc_questions "
            "so the assistant asks for Undergraduate vs Graduate level, prior education, target U.S. program, "
            "intake season, application route, and undergraduate document readiness when applicable. "
            "Also lists files uploaded from the web dashboard (CVs, SOPs, transcripts); pass read_file_id "
            "to read a specific uploaded file's extracted text directly in chat."
        ),
        "inputSchema": OpenCopilotDashboardArgs.model_json_schema(),
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
        "_meta": _ui_meta(entrypoints=True),
    },
    {
        "name": "manage_applications",
        "title": "Manage Applications (Batched)",
        "description": (
            "Batch-update your Undergraduate or Graduate application workspace in ONE single call: "
            "save the student profile (application_level, prior_education / bachelor_degree, "
            "target_us_program / target_us_master_program, intake_season, test_scores_summary, "
            "course_type, application_route, and undergrad_doc_readiness with automatic route guidance), "
            "optionally seed/re-tailor date-aware quickstart defaults, add/update universities "
            "(adding a new university auto-generates subject- and university-specific document requirements "
            "such as IELTS/TOEFL/Duolingo, GRE/GMAT/SAT/ACT, financial proof timing, and portfolio/WES/writing sample), "
            "optionally run sync_university_documents=true to fill missing per-university requirements for existing schools, "
            "update Admissions/Visa documents, and add/update future tasks."
        ),
        "inputSchema": ManageApplicationsArgs.model_json_schema(),
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        "_meta": _ui_meta(),
    },
    {
        "name": "manage_communications",
        "title": "Manage Drafts & Replies (Batched)",
        "description": (
            "Batch-manage outreach emails and incoming replies in ONE single call: create drafts, "
            "edit drafts (editing resets approval), approve drafts via the human-in-the-loop gate "
            "(sets sent=false; never sends external emails silently), and log incoming replies. "
            "Always returns the updated interactive Command Center UI."
        ),
        "inputSchema": ManageCommunicationsArgs.model_json_schema(),
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        "_meta": _ui_meta(),
    },
    {
        "name": "practice_visa_interview",
        "title": "F-1 Visa Mock Interview",
        "description": (
            "Save one or more F-1 visa mock interview answers (with refined phrasing, critique, "
            "and 1-5 readiness score) and/or draw the next timed 30-45 second practice question in "
            "ONE call. Always returns the updated interactive Command Center UI on the Visa Prep tab."
        ),
        "inputSchema": PracticeVisaInterviewArgs.model_json_schema(),
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
        "_meta": _ui_meta(),
    },
    {
        "name": "discover_universities_and_faculty",
        "title": "Discover Universities & Faculty (Live Scan)",
        "description": (
            "Live-scan upcoming U.S. intake seasons (Fall, Winter, Spring, Summer based on today's date), "
            "search real U.S. universities via OpenAlex/Hipolabs (with curated offline fallback), and "
            "discover real faculty/labs publishing on a research topic via OpenAlex (with ORCID, recent "
            "papers, outreach hook, and zero fabricated email addresses). Always opens the Discover tab "
            "in the interactive Command Center UI."
        ),
        "inputSchema": DiscoverArgs.model_json_schema(),
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
        "_meta": _ui_meta(),
    },
]

GROUPED_TOOL_NAMES = {t["name"] for t in TOOL_DEFINITIONS}


def _pick_visa_question(category: str | None = None, seed: int | None = None) -> dict[str, Any]:
    chosen_category = category if category in VISA_QUESTION_BANK else None
    rng = random.Random(seed)
    if chosen_category is None:
        chosen_category = rng.choice(list(VISA_QUESTION_BANK.keys()))
    item = rng.choice(VISA_QUESTION_BANK[chosen_category])
    return {
        "category": chosen_category,
        "question": item["question"],
        "coaching_tip": item["coaching_tip"],
        "target_duration_seconds": "30-45",
    }


_TAB_HASH_MAP: dict[str, str] = {
    "overview": "#home",
    "home": "#home",
    "setup": "#setup",
    "discover": "#discover",
    "universities": "#schools",
    "schools": "#schools",
    "drafts": "#emails",
    "replies": "#emails",
    "emails": "#emails",
    "documents": "#docs",
    "docs": "#docs",
    "tasks": "#tasks",
    "visa": "#visa",
    "history": "#history",
}


def _tab_deep_link(ui_tab: str) -> str:
    dash = get_settings().public_base_url
    if not dash:
        return ""
    frag = _TAB_HASH_MAP.get(ui_tab, "#home")
    return f"[Open interactive view]({dash}/{frag})"


def summarize_tool_output(name: str, output: Any) -> str | None:
    """Produce a short human-readable summary for grouped tools so chat stays clean."""
    if not isinstance(output, dict):
        return None
    if name == "open_copilot_dashboard":
        ws = output.get("workspace") or {}
        fc = output.get("file_content")
        if isinstance(fc, dict):
            extracted = str(fc.get("extracted_text") or "")
            note = str(fc.get("extraction_note") or "")
            header = (
                f"Uploaded file '{fc.get('filename')}' (id={fc.get('id')}, "
                f"type={fc.get('content_type')}, size={fc.get('size_bytes')} bytes)."
            )
            if extracted:
                snippet = extracted[:20_000]
                suffix = "\n...[truncated in chat summary]" if len(extracted) > 20_000 else ""
                return f"{header}\n\nExtracted text:\n{snippet}{suffix}"
            return f"{header} {note or 'No extractable text available for this file.'}"

        totals = ws.get("overview", {}).get("totals", {})
        base_msg = (
            f"Opened Grad & Visa Command Center (tab: {output.get('ui_tab', 'overview')}). "
            f"{totals.get('universities', 0)} schools, "
            f"{totals.get('drafts_awaiting_approval', 0)} drafts to review, "
            f"{totals.get('open_tasks', 0)} open tasks."
        )
        vp = ws.get("visa_probability") or {}
        if isinstance(vp, dict) and vp.get("probability_pct") is not None:
            base_msg += (
                f" Visa estimate: {vp['probability_pct']}% "
                f"({vp.get('band', 'Moderate')}, {vp.get('visa_type', 'F-1')})."
            )
        uploaded_files = ws.get("uploaded_files") or []
        files_hint = ""
        if uploaded_files:
            listed = ", ".join(
                f"{f.get('filename')} [id={f.get('id')}]"
                for f in uploaded_files[:10]
            )
            files_hint = (
                f" Uploaded files ({len(uploaded_files)}): {listed}. "
                "To read any uploaded file's contents, call open_copilot_dashboard(read_file_id='<id>')."
            )
        all_docs = (ws.get("tables") or {}).get("documents") or []
        uni_docs = [d for d in all_docs if d.get("university_id")]
        uni_docs_hint = ""
        if uni_docs:
            req_n = sum(1 for d in uni_docs if d.get("requirement_level") == "required")
            opt_n = sum(1 for d in uni_docs if d.get("requirement_level") in {"optional", "not_required"})
            cond_n = sum(1 for d in uni_docs if d.get("requirement_level") == "conditional")
            subj_label = (ws.get("subject_profile") or {}).get("label") or "General"
            uni_docs_hint = (
                f" Subject profile: {subj_label}. University-specific requirements tracked: "
                f"{len(uni_docs)} ({req_n} compulsory, {cond_n} conditional, {opt_n} optional/not needed)."
            )
        if output.get("onboarding_required"):
            qs = " ".join(f"({i+1}) {q['question']}" for i, q in enumerate(ONBOARDING_QUESTIONS))
            dash = get_settings().public_base_url
            dash_hint = (
                f" The user can also fill this in visually on the web dashboard ({dash}/) with the same account; "
                "once saved there, call open_copilot_dashboard again and the answers will be prefilled."
                if dash
                else " The user can also fill this in on the web dashboard with the same account; call open_copilot_dashboard again afterwards."
            )
            return (
                f"{base_msg} Initial setup is not completed yet. Ask the user these setup questions "
                f"and save them with manage_applications(profile=..., force_reset_quickstart=true): {qs}.{dash_hint}{uni_docs_hint}{files_hint}"
                + (f" {_tab_deep_link('setup')}" if _tab_deep_link("setup") else "")
            )
        prof = output.get("student_profile") or {}
        prior = prof.get("prior_education") or prof.get("bachelor_degree")
        target = prof.get("target_us_program") or prof.get("target_us_master_program")
        deep = _tab_deep_link(str(output.get("ui_tab") or "overview"))
        deep_suffix = f" {deep}" if deep else ""
        if target:
            level = prof.get("application_level", "graduate")
            readiness = prof.get("undergrad_doc_readiness") or {}
            ready_txt = (
                " Undergrad doc readiness: "
                + ", ".join(f"{k}={v}" for k, v in readiness.items())
                + "."
                if readiness
                else ""
            )
            return (
                f"{base_msg} Saved preferences (may have been set on the web dashboard or in chat; "
                f"do NOT re-ask them, just use them): level={level}, background={prior}, goal={target}, "
                f"term={prof.get('target_term')}, intake_season={prof.get('intake_season', 'auto')}, "
                f"course_type={prof.get('course_type')}, route={prof.get('application_route')}, "
                f"gpa={prof.get('gpa_or_percentage') or 'n/a'}, tests={prof.get('test_scores_summary') or 'n/a'}."
                f"{ready_txt}{uni_docs_hint}{files_hint}{deep_suffix}"
            )
        return f"{base_msg}{uni_docs_hint}{files_hint}{deep_suffix}"
    if name == "manage_applications":
        parts = []
        prof = output.get("student_profile")
        if isinstance(prof, dict) and (prof.get("target_us_program") or prof.get("target_us_master_program")):
            prior = prof.get("prior_education") or prof.get("bachelor_degree")
            target = prof.get("target_us_program") or prof.get("target_us_master_program")
            level = prof.get("application_level", "graduate")
            roles = ", ".join(prof.get("eligible_roles") or [])
            parts.append(
                f"saved {level} profile ({prior} -> {target}, "
                f"term={prof.get('target_term')}, intake_season={prof.get('intake_season', 'auto')}, "
                f"route={prof.get('application_route')}, recommended={prof.get('recommended_route')}, "
                f"eligible options: {roles})"
            )
        qs = output.get("quickstart")
        if isinstance(qs, dict):
            parts.append("seeded tailored quickstart defaults" if qs.get("seeded") else "quickstart skipped (workspace already has data)")
        for key, label in (("universities", "universities"), ("documents", "documents"), ("tasks", "tasks")):
            items = output.get(key) or []
            if items:
                parts.append(f"updated {len(items)} {label}")
        synced = output.get("synced_university_documents")
        if isinstance(synced, dict) and synced.get("documents_created"):
            parts.append(f"generated {synced['documents_created']} university-specific document requirement(s)")
        deep = _tab_deep_link(str(output.get("ui_tab") or "overview"))
        return "Application workspace updated: " + (", ".join(parts) if parts else "no changes requested") + "." + (f" {deep}" if deep else "")
    if name == "manage_communications":
        parts = []
        for key, label in (
            ("created_drafts", "created draft(s)"),
            ("edited_drafts", "edited draft(s)"),
            ("approved_drafts", "approved draft(s) [sent=false]"),
            ("logged_replies", "logged reply(ies)"),
        ):
            items = output.get(key) or []
            if items:
                parts.append(f"{len(items)} {label}")
        deep = _tab_deep_link(str(output.get("ui_tab") or "drafts"))
        return "Communications updated: " + (", ".join(parts) if parts else "no changes requested") + "." + (f" {deep}" if deep else "")
    if name == "practice_visa_interview":
        parts = []
        saved = output.get("saved_answers") or []
        if saved:
            parts.append(f"saved {len(saved)} answer(s)")
        nq = output.get("next_question")
        if isinstance(nq, dict) and nq.get("question"):
            parts.append(f"next question ({nq.get('category')}): \"{nq.get('question')}\"")
        deep = _tab_deep_link("visa")
        return "F-1 Visa Prep: " + (", ".join(parts) if parts else "ready") + "." + (f" {deep}" if deep else "")
    if name == "discover_universities_and_faculty":
        sources = output.get("sources") or {}
        unis = output.get("universities_found") or []
        profs = output.get("professors_found") or []
        seasons = output.get("seasons") or []
        parts = [f"today={output.get('today', '')}"]
        if output.get("recommended_next_term"):
            parts.append(f"next term: {output.get('recommended_next_term')}")
        if seasons:
            parts.append(f"{len(seasons)} intake window(s)")
        if unis or "universities" in sources:
            src_u = sources.get("universities", "unknown")
            parts.append(f"{len(unis)} university match(es) [{src_u}]")
        if profs or "professors" in sources:
            src_p = sources.get("professors", "unknown")
            parts.append(f"{len(profs)} faculty match(es) [{src_p}]")
        deep = _tab_deep_link("discover")
        return "Discovery Live Scan: " + ", ".join(parts) + "." + (f" {deep}" if deep else "")
    return None


def dispatch_tool(
    store: GradVisaStore,
    user_id: str,
    name: str,
    arguments: dict[str, Any] | None = None,
    *,
    auto_seed_quickstart: bool = False,
) -> Any:
    """Execute one grouped MCP tool (or legacy tool name for backward compatibility)."""
    args = arguments or {}

    # --- 5 Grouped High-Level Tools ---
    if name == "open_copilot_dashboard":
        parsed = OpenCopilotDashboardArgs.model_validate(args)
        qs_info: dict[str, Any] | None = None
        if parsed.seed_if_empty or auto_seed_quickstart:
            qs_info = store.seed_quickstart_defaults(user_id, force=False)
        workspace = store.get_workspace_state(user_id)
        out: dict[str, Any] = {
            "user_id": user_id,
            "ui_tab": parsed.tab,
            "dashboard_url": get_settings().public_base_url,
            "onboarding_required": workspace["onboarding_required"],
            "student_profile": workspace["student_profile"],
            "workspace": workspace,
        }
        if workspace["onboarding_required"]:
            out["onboarding_questions"] = ONBOARDING_QUESTIONS
            out["undergrad_doc_questions"] = UNDERGRAD_DOC_QUESTIONS
        if qs_info is not None:
            out["quickstart"] = {"seeded": qs_info.get("seeded", False)}
        if parsed.read_file_id:
            rec = store.get_uploaded_file(
                user_id,
                parsed.read_file_id.strip(),
                include_binary=False,
                include_text=True,
            )
            if not rec:
                raise KeyError(parsed.read_file_id.strip())
            out["file_content"] = {
                "id": rec["id"],
                "filename": rec["filename"],
                "content_type": rec["content_type"],
                "size_bytes": rec["size_bytes"],
                "document_id": rec.get("document_id"),
                "extracted_text": rec.get("extracted_text", ""),
                "extraction_note": rec.get("extraction_note", ""),
                "created_at": rec.get("created_at"),
            }
        return out

    if name == "manage_applications":
        parsed_app = ManageApplicationsArgs.model_validate(args)
        saved_profile = (
            store.upsert_student_profile(user_id, parsed_app.profile)
            if parsed_app.profile is not None
            else None
        )
        qs_res = None
        if parsed_app.seed_quickstart or parsed_app.force_reset_quickstart:
            qs_res = store.seed_quickstart_defaults(
                user_id,
                force=parsed_app.force_reset_quickstart,
            )
        updated_unis = [store.upsert_university(user_id, u) for u in parsed_app.universities]
        updated_docs = [store.update_document(user_id, d) for d in parsed_app.documents]
        updated_tasks = [store.upsert_task(user_id, t) for t in parsed_app.tasks]
        synced_uni_docs = (
            store.sync_all_university_documents(user_id)
            if parsed_app.sync_university_documents
            else None
        )

        if updated_unis and not (updated_docs or updated_tasks or qs_res or saved_profile):
            ui_tab = "universities"
        elif (updated_docs or synced_uni_docs) and not (updated_unis or updated_tasks or qs_res or saved_profile):
            ui_tab = "documents"
        elif updated_tasks and not (updated_unis or updated_docs or qs_res or saved_profile):
            ui_tab = "tasks"
        else:
            ui_tab = "overview"

        workspace = store.get_workspace_state(user_id)
        return {
            "ui_tab": ui_tab,
            "onboarding_required": workspace["onboarding_required"],
            "student_profile": saved_profile or workspace["student_profile"],
            "quickstart": qs_res,
            "universities": updated_unis,
            "documents": updated_docs,
            "tasks": updated_tasks,
            "synced_university_documents": synced_uni_docs,
            "workspace": workspace,
        }

    if name == "manage_communications":
        parsed_comm = ManageCommunicationsArgs.model_validate(args)
        created = [store.create_draft(user_id, d) for d in parsed_comm.create_drafts]
        edited = [store.edit_draft(user_id, d) for d in parsed_comm.edit_drafts]
        approved = [store.approve_draft(user_id, d) for d in parsed_comm.approve_drafts]
        replies = [store.log_reply(user_id, r) for r in parsed_comm.log_replies]

        ui_tab = "replies" if replies and not (created or edited or approved) else "drafts"
        return {
            "ui_tab": ui_tab,
            "created_drafts": created,
            "edited_drafts": edited,
            "approved_drafts": approved,
            "logged_replies": replies,
            "workspace": store.get_workspace_state(user_id),
        }

    if name == "practice_visa_interview":
        parsed_visa = PracticeVisaInterviewArgs.model_validate(args)
        saved = [store.save_visa_answer(user_id, a) for a in parsed_visa.save_answers]
        next_q = (
            _pick_visa_question(category=parsed_visa.category, seed=parsed_visa.seed)
            if parsed_visa.draw_next_question
            else None
        )
        return {
            "ui_tab": "visa",
            "saved_answers": saved,
            "next_question": next_q,
            "workspace": store.get_workspace_state(user_id),
        }

    if name == "discover_universities_and_faculty":
        from app.discovery import (
            compute_upcoming_seasons,
            scan_professors,
            scan_universities,
        )

        parsed_disc = DiscoverArgs.model_validate(args)
        seasons_res = compute_upcoming_seasons(application_level=parsed_disc.application_level)
        sources: dict[str, Any] = {"seasons": "computed_utc"}
        universities_found: list[dict[str, Any]] = []
        professors_found: list[dict[str, Any]] = []

        if parsed_disc.mode in {"all", "universities"}:
            uni_res = scan_universities(
                query=parsed_disc.query,
                major=parsed_disc.major_or_topic,
                application_level=parsed_disc.application_level,
                season=parsed_disc.season,
                state=parsed_disc.state,
                limit=parsed_disc.limit,
            )
            universities_found = list(uni_res.get("universities") or [])
            sources["universities"] = uni_res.get("source", "unknown")

        if parsed_disc.mode in {"all", "professors"}:
            uni_for_prof = parsed_disc.university_for_professors.strip()
            if uni_for_prof:
                prof_topic = parsed_disc.major_or_topic.strip() or parsed_disc.query.strip()
                prof_res = scan_professors(
                    university=uni_for_prof,
                    topic=prof_topic,
                    limit=parsed_disc.limit,
                )
                professors_found = list(prof_res.get("professors") or [])
                sources["professors"] = prof_res.get("source", "unknown")
                if prof_res.get("note"):
                    sources["professors_note"] = prof_res["note"]
            elif parsed_disc.mode == "professors":
                sources["professors"] = "skipped"
                sources["professors_note"] = "Provide university_for_professors to scan faculty and labs."

        return {
            "ui_tab": "discover",
            "today": seasons_res.get("today"),
            "application_level": parsed_disc.application_level,
            "recommended_next_term": seasons_res.get("recommended_next_term"),
            "seasons": list(seasons_res.get("seasons") or []),
            "universities_found": universities_found,
            "professors_found": professors_found,
            "sources": sources,
            "workspace": store.get_workspace_state(user_id),
        }

    # --- Backward-Compatible Legacy Tool Names (not advertised in tools/list) ---
    if name == "dashboard_get_overview":
        return store.get_dashboard_overview(user_id)
    if name == "university_list":
        return {"universities": store.list_universities(user_id, phase=args.get("phase"))}
    if name == "university_upsert":
        legacy_args = {"generate_requirements": False, **args}
        return store.upsert_university(user_id, UniversityUpsert.model_validate(legacy_args))
    if name == "draft_create":
        return store.create_draft(user_id, DraftCreate.model_validate(args))
    if name == "draft_edit":
        return store.edit_draft(user_id, DraftEdit.model_validate(args))
    if name == "draft_approve":
        return store.approve_draft(user_id, DraftApprove.model_validate(args))
    if name == "document_list":
        return {
            "documents": store.list_documents(
                user_id,
                bucket=args.get("bucket"),
                university_id=args.get("university_id"),
            )
        }
    if name == "document_update":
        return store.update_document(user_id, DocumentUpdate.model_validate(args))
    if name == "reply_log":
        return store.log_reply(user_id, ReplyLog.model_validate(args))
    if name == "reply_list":
        return {"replies": store.list_replies(user_id, university_id=args.get("university_id"))}
    if name == "task_list":
        return {
            "tasks": store.list_tasks(
                user_id,
                status=args.get("status"),
                university_id=args.get("university_id"),
            )
        }
    if name == "task_upsert":
        return store.upsert_task(user_id, TaskUpsert.model_validate(args))
    if name == "history_list":
        return {
            "history": store.list_history(
                user_id,
                entity_type=args.get("entity_type"),
                limit=int(args.get("limit", 50)),
            )
        }
    if name == "visa_mock_question":
        return _pick_visa_question(category=args.get("category"), seed=args.get("seed"))
    if name == "visa_answer_save":
        return store.save_visa_answer(user_id, VisaAnswerSave.model_validate(args))

    raise ValueError(f"Unknown MCP tool: {name}")
