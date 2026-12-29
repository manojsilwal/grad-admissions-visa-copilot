"""Pydantic schemas for the Grad & Visa Remote MCP Server."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

UniversityPhase = Literal["prep", "outreach", "replies", "visa", "decision"]
DraftStatus = Literal["draft", "approved", "sent", "archived"]
DocumentBucket = Literal["admissions", "visa"]
DocumentStatus = Literal["missing", "in_progress", "ready", "submitted"]
TaskStatus = Literal["open", "in_progress", "done", "blocked"]
TaskPriority = Literal["low", "medium", "high"]
VisaCategory = Literal["program_fit", "funding", "home_ties", "academic_history", "general"]
CourseType = Literal["thesis_research", "coursework_professional", "either_unsure"]
ApplicationRoute = Literal[
    "direct_university_rep",
    "professor_ra_ta_ga",
    "hybrid_both",
    "auto_recommend",
]


class StudentProfileUpsert(BaseModel):
    bachelor_degree: str = Field(..., min_length=2, max_length=200)
    bachelor_major: str = Field(default="", max_length=150)
    gpa_or_percentage: str = Field(default="", max_length=80)
    research_or_work_experience: str = Field(default="", max_length=1000)
    target_us_master_program: str = Field(..., min_length=2, max_length=200)
    target_term: str = Field(default="Fall 2027", max_length=60)
    course_type: CourseType = "either_unsure"
    application_route: ApplicationRoute = "auto_recommend"
    notes: str = Field(default="", max_length=1000)


class UniversityUpsert(BaseModel):
    id: str | None = None
    name: str = Field(..., min_length=1, max_length=200)
    program: str = Field(..., min_length=1, max_length=200)
    term: str = Field(default="Fall 2027", max_length=60)
    phase: UniversityPhase = "prep"
    status: str = Field(default="researching", max_length=80)
    priority_deadline: str | None = None
    final_deadline: str | None = None
    funding_signal: str | None = None
    portal_url: str | None = None
    notes: str = ""


class DraftCreate(BaseModel):
    university_id: str | None = None
    recipient_name: str = Field(..., min_length=1, max_length=200)
    recipient_role: str = Field(default="professor", max_length=80)
    subject: str = Field(..., min_length=1, max_length=250)
    body: str = Field(..., min_length=1, max_length=8000)
    attachment_reminder: str = Field(default="", max_length=500)


class DraftEdit(BaseModel):
    id: str = Field(..., min_length=1)
    recipient_name: str | None = None
    recipient_role: str | None = None
    subject: str | None = None
    body: str | None = None
    attachment_reminder: str | None = None


class DraftApprove(BaseModel):
    id: str = Field(..., min_length=1)
    reviewer_note: str = Field(default="", max_length=500)


class DocumentUpdate(BaseModel):
    id: str | None = None
    title: str = Field(..., min_length=1, max_length=200)
    bucket: DocumentBucket = "admissions"
    status: DocumentStatus = "missing"
    university_id: str | None = None
    file_ref: str = Field(default="", max_length=500)
    notes: str = ""


class ReplyLog(BaseModel):
    university_id: str | None = None
    sender_name: str = Field(..., min_length=1, max_length=200)
    sender_role: str = Field(default="professor", max_length=80)
    subject: str = Field(default="", max_length=250)
    summary: str = Field(..., min_length=1, max_length=2000)
    sentiment: Literal["positive", "neutral", "negative", "action_required"] = "neutral"
    next_step: str = Field(default="", max_length=1000)
    received_at: str | None = None


class TaskUpsert(BaseModel):
    id: str | None = None
    title: str = Field(..., min_length=1, max_length=250)
    university_id: str | None = None
    phase: str = Field(default="prep", max_length=60)
    due_date: str | None = None
    priority: TaskPriority = "medium"
    status: TaskStatus = "open"
    notes: str = ""


class VisaAnswerSave(BaseModel):
    session_id: str | None = None
    category: VisaCategory = "program_fit"
    question: str = Field(..., min_length=1, max_length=1000)
    user_answer: str = Field(..., min_length=1, max_length=4000)
    refined_answer: str = Field(default="", max_length=4000)
    critique: str = Field(default="", max_length=2000)
    readiness_score: int = Field(default=3, ge=1, le=5)


class StateImportRequest(BaseModel):
    replace: bool = False
    snapshot: dict[str, Any]


UiTab = Literal[
    "overview",
    "universities",
    "drafts",
    "documents",
    "replies",
    "tasks",
    "visa",
    "history",
]


class OpenCopilotDashboardArgs(BaseModel):
    tab: UiTab = "overview"
    phase: UniversityPhase | None = None
    bucket: DocumentBucket | None = None
    task_status: TaskStatus | None = None
    history_limit: int = Field(default=50, ge=1, le=500)
    seed_if_empty: bool = False


class ManageApplicationsArgs(BaseModel):
    profile: StudentProfileUpsert | None = None
    seed_quickstart: bool = False
    force_reset_quickstart: bool = False
    universities: list[UniversityUpsert] = Field(default_factory=list)
    documents: list[DocumentUpdate] = Field(default_factory=list)
    tasks: list[TaskUpsert] = Field(default_factory=list)


class ManageCommunicationsArgs(BaseModel):
    create_drafts: list[DraftCreate] = Field(default_factory=list)
    edit_drafts: list[DraftEdit] = Field(default_factory=list)
    approve_drafts: list[DraftApprove] = Field(default_factory=list)
    log_replies: list[ReplyLog] = Field(default_factory=list)


class PracticeVisaInterviewArgs(BaseModel):
    save_answers: list[VisaAnswerSave] = Field(default_factory=list)
    draw_next_question: bool = True
    category: VisaCategory | None = None
    seed: int | None = None
