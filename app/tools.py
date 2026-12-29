"""MCP tool definitions and dispatcher for Grad & Visa Remote MCP Server."""

from __future__ import annotations

import random
from typing import Any

from app.db import GradVisaStore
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


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "dashboard_get_overview",
        "description": "Return a high-level overview of the user's graduate applications, draft approval queue, document readiness, open tasks, visa prep score, and recent activity.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "university_list",
        "description": "List tracked target universities, optionally filtered by phase (prep, outreach, replies, visa, decision).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "phase": {
                    "type": "string",
                    "enum": ["prep", "outreach", "replies", "visa", "decision"],
                    "description": "Optional workflow phase filter.",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "university_upsert",
        "description": "Create or update a target university entry and automatically log the change to activity_history.",
        "inputSchema": UniversityUpsert.model_json_schema(),
    },
    {
        "name": "draft_create",
        "description": "Create a new professor cold email, recommender follow-up, or admissions draft in 'draft' status (never sends email).",
        "inputSchema": DraftCreate.model_json_schema(),
    },
    {
        "name": "draft_edit",
        "description": "Edit an existing email draft. Editing a previously approved draft resets its status to 'draft' so a human must re-approve before sending.",
        "inputSchema": DraftEdit.model_json_schema(),
    },
    {
        "name": "draft_approve",
        "description": "Human-in-the-loop gate: mark an email draft as 'approved' and ready for manual send WITHOUT silently sending any external email.",
        "inputSchema": DraftApprove.model_json_schema(),
    },
    {
        "name": "document_list",
        "description": "List documents split by bucket (admissions or visa) and optionally filtered by university_id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bucket": {"type": "string", "enum": ["admissions", "visa"]},
                "university_id": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "document_update",
        "description": "Create or update an admissions or visa document status and log the change to activity_history.",
        "inputSchema": DocumentUpdate.model_json_schema(),
    },
    {
        "name": "reply_log",
        "description": "Log an incoming reply from a professor, admissions office, or recommender with summary, sentiment, and next step.",
        "inputSchema": ReplyLog.model_json_schema(),
    },
    {
        "name": "reply_list",
        "description": "List logged incoming replies, optionally filtered by university_id.",
        "inputSchema": {
            "type": "object",
            "properties": {"university_id": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "task_list",
        "description": "List future tasks/follow-ups, optionally filtered by status or university_id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["open", "in_progress", "done", "blocked"]},
                "university_id": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "task_upsert",
        "description": "Create or update a future task or follow-up reminder and record it in activity_history.",
        "inputSchema": TaskUpsert.model_json_schema(),
    },
    {
        "name": "history_list",
        "description": "List timestamped activity_history entries for auditing mutations across sessions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity_type": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 500, "default": 50},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "visa_mock_question",
        "description": "Return one F-1 visa mock interview question with coaching tip and target 30-45 second response window.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["program_fit", "funding", "home_ties", "academic_history", "general"],
                    "description": "Optional interview category.",
                },
                "seed": {
                    "type": "integer",
                    "description": "Optional deterministic seed for repeatable selection.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "visa_answer_save",
        "description": "Save an F-1 visa mock interview answer, refined phrasing, critique, and readiness score (1-5).",
        "inputSchema": VisaAnswerSave.model_json_schema(),
    },
]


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


def dispatch_tool(
    store: GradVisaStore,
    user_id: str,
    name: str,
    arguments: dict[str, Any] | None = None,
) -> Any:
    """Execute one MCP tool under the authenticated user_id."""
    args = arguments or {}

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
