"""Grouped MCP tools + interactive MCP Apps metadata + legacy tool dispatch compatibility."""

from __future__ import annotations

import random
from typing import Any

from app.db import GradVisaStore
from app.models import (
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

ONBOARDING_QUESTIONS: list[dict[str, str]] = [
    {
        "field": "bachelor_degree",
        "question": "What bachelor's degree have you completed (plus major/GPA if you'd like to share)?",
    },
    {
        "field": "target_us_master_program",
        "question": "Which Master's course/program and intake term do you want to apply for in the USA (e.g., MS Computer Science, MS Data Science, MBA — Fall 2027)?",
    },
    {
        "field": "course_type",
        "question": "Are you targeting a thesis/research track, a coursework/professional track, or are you open to both?",
    },
    {
        "field": "application_route",
        "question": "Would you like to apply directly through university representatives/portals, reach out to professors for eligible RA/TA/GA assistantship roles, use a hybrid approach, or let the copilot recommend based on your eligibility and course type?",
    },
]

VISA_QUESTION_BANK: dict[str, list[dict[str, str]]] = {
    "program_fit": [
        {
            "question": "Why did you choose this specific university and graduate program?",
            "coaching_tip": "Name one concrete lab, course sequence, or faculty area and tie it to your undergrad/work background in 30-45 seconds.",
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
            "question": "Can you briefly summarize your undergraduate background and how it connects to this degree?",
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
            "Open the interactive Grad & Visa Command Center UI inline in chat with all 8 tabs "
            "hydrated in a single read-only call. On initial setup (when onboarding_required is true), "
            "returns onboarding_questions so the assistant asks the user for their completed bachelor's "
            "degree, target U.S. Master's course, course type (research vs coursework), and whether to "
            "apply directly with university representatives or through professors for eligible RA/TA/GA roles."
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
            "Batch-update your graduate application workspace in ONE single call: save the initial setup "
            "student profile (completed bachelor's degree, target U.S. Master's course, course type, and "
            "direct university-rep vs professor RA/TA/GA route with automatic eligibility guidance), "
            "optionally seed/re-tailor Fall 2027 quickstart defaults, add/update universities, update "
            "Admissions/Visa documents, and add/update future tasks."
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


def summarize_tool_output(name: str, output: Any) -> str | None:
    """Produce a short human-readable summary for grouped tools so chat stays clean."""
    if not isinstance(output, dict):
        return None
    if name == "open_copilot_dashboard":
        ws = output.get("workspace") or {}
        totals = ws.get("overview", {}).get("totals", {})
        base_msg = (
            f"Opened Grad & Visa Command Center (tab: {output.get('ui_tab', 'overview')}). "
            f"{totals.get('universities', 0)} schools, "
            f"{totals.get('drafts_awaiting_approval', 0)} drafts to review, "
            f"{totals.get('open_tasks', 0)} open tasks."
        )
        if output.get("onboarding_required"):
            qs = " ".join(f"({i+1}) {q['question']}" for i, q in enumerate(ONBOARDING_QUESTIONS))
            return (
                f"{base_msg} Initial setup is not completed yet. Ask the user these setup questions "
                f"and save them with manage_applications(profile=..., force_reset_quickstart=true): {qs}"
            )
        prof = output.get("student_profile") or {}
        if prof.get("target_us_master_program"):
            return (
                f"{base_msg} Profile: {prof.get('bachelor_degree')} -> {prof.get('target_us_master_program')} "
                f"({prof.get('target_term')}), route: {prof.get('application_route')}."
            )
        return base_msg
    if name == "manage_applications":
        parts = []
        prof = output.get("student_profile")
        if isinstance(prof, dict) and prof.get("target_us_master_program"):
            roles = ", ".join(prof.get("eligible_roles") or [])
            parts.append(
                f"saved profile ({prof.get('bachelor_degree')} -> {prof.get('target_us_master_program')}, "
                f"route={prof.get('application_route')}, recommended={prof.get('recommended_route')}, "
                f"eligible roles: {roles})"
            )
        qs = output.get("quickstart")
        if isinstance(qs, dict):
            parts.append("seeded tailored quickstart defaults" if qs.get("seeded") else "quickstart skipped (workspace already has data)")
        for key, label in (("universities", "universities"), ("documents", "documents"), ("tasks", "tasks")):
            items = output.get(key) or []
            if items:
                parts.append(f"updated {len(items)} {label}")
        return "Application workspace updated: " + (", ".join(parts) if parts else "no changes requested") + "."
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
        return "Communications updated: " + (", ".join(parts) if parts else "no changes requested") + "."
    if name == "practice_visa_interview":
        parts = []
        saved = output.get("saved_answers") or []
        if saved:
            parts.append(f"saved {len(saved)} answer(s)")
        nq = output.get("next_question")
        if isinstance(nq, dict) and nq.get("question"):
            parts.append(f"next question ({nq.get('category')}): \"{nq.get('question')}\"")
        return "F-1 Visa Prep: " + (", ".join(parts) if parts else "ready") + "."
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

    # --- 4 Grouped High-Level Tools ---
    if name == "open_copilot_dashboard":
        parsed = OpenCopilotDashboardArgs.model_validate(args)
        qs_info: dict[str, Any] | None = None
        if parsed.seed_if_empty or auto_seed_quickstart:
            qs_info = store.seed_quickstart_defaults(user_id, force=False)
        workspace = store.get_workspace_state(user_id)
        out: dict[str, Any] = {
            "user_id": user_id,
            "ui_tab": parsed.tab,
            "onboarding_required": workspace["onboarding_required"],
            "student_profile": workspace["student_profile"],
            "workspace": workspace,
        }
        if workspace["onboarding_required"]:
            out["onboarding_questions"] = ONBOARDING_QUESTIONS
        if qs_info is not None:
            out["quickstart"] = {"seeded": qs_info.get("seeded", False)}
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

        if updated_unis and not (updated_docs or updated_tasks or qs_res or saved_profile):
            ui_tab = "universities"
        elif updated_docs and not (updated_unis or updated_tasks or qs_res or saved_profile):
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

    # --- Backward-Compatible Legacy Tool Names (not advertised in tools/list) ---
    if name == "dashboard_get_overview":
        return store.get_dashboard_overview(user_id)
    if name == "university_list":
        return {"universities": store.list_universities(user_id, phase=args.get("phase"))}
    if name == "university_upsert":
        return store.upsert_university(user_id, UniversityUpsert.model_validate(args))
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
