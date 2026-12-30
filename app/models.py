"""Pydantic schemas for the Grad & Visa Remote MCP Server."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

ApplicationLevel = Literal["undergraduate", "graduate", "internship"]
SeasonName = Literal["fall", "spring", "summer", "winter"]
IntakeSeason = Literal["auto", "fall", "spring", "summer", "winter"]
UndergradDocStatus = Literal["ready", "in_progress", "missing", "not_applicable"]
UniversityPhase = Literal["prep", "outreach", "replies", "visa", "decision"]
DraftStatus = Literal["draft", "approved", "sent", "archived"]
DocumentBucket = Literal["admissions", "visa"]
DocumentStatus = Literal["missing", "in_progress", "ready", "submitted"]
DocumentRequirementLevel = Literal["required", "optional", "conditional", "not_required"]
DocumentCategory = Literal["academic", "testing", "english", "portfolio", "financial", "visa", "general"]
TaskStatus = Literal["open", "in_progress", "done", "blocked"]
TaskPriority = Literal["low", "medium", "high"]
VisaCategory = Literal["program_fit", "funding", "home_ties", "academic_history", "general"]
CourseType = Literal[
    "thesis_research",
    "coursework_professional",
    "undergrad_major",
    "j1_internship",
    "either_unsure",
]
ApplicationRoute = Literal[
    "direct_university_rep",
    "professor_ra_ta_ga",
    "hybrid_both",
    "common_app_direct",
    "j1_sponsor_placement",
    "direct_host_plus_sponsor",
    "auto_recommend",
]
FundingSource = Literal[
    "",
    "paid_stipend",
    "assistantship_scholarship",
    "family_savings",
    "education_loan",
    "mixed",
]
HousingProvided = Literal["", "included", "subsidized", "self_paid"]

UNDERGRAD_DOC_KEYS: tuple[str, ...] = (
    "high_school_transcripts",
    "board_exam_certificate",
    "english_proficiency",
    "sat_act_status",
    "personal_essay",
    "counselor_teacher_lors",
    "financial_support_docs",
    "valid_passport",
)


class StudentProfileUpsert(BaseModel):
    application_level: ApplicationLevel = "graduate"
    bachelor_degree: str = Field(default="", max_length=200)
    prior_education: str = Field(default="", max_length=200)
    bachelor_major: str = Field(default="", max_length=150)
    gpa_or_percentage: str = Field(default="", max_length=80)
    test_scores_summary: str = Field(default="", max_length=300)
    research_or_work_experience: str = Field(default="", max_length=1000)
    target_us_master_program: str = Field(default="", max_length=200)
    target_us_program: str = Field(default="", max_length=200)
    target_term: str = Field(default="", max_length=60)
    intake_season: IntakeSeason = "auto"
    course_type: CourseType = "either_unsure"
    application_route: ApplicationRoute = "auto_recommend"
    funding_source: FundingSource = ""
    annual_budget_usd: int | None = Field(default=None, ge=0, le=500000)
    expected_stipend_monthly_usd: int | None = Field(default=None, ge=0, le=30000)
    internship_duration_months: int | None = Field(default=None, ge=1, le=24)
    housing_provided: HousingProvided = ""
    home_ties_summary: str = Field(default="", max_length=600)
    undergrad_doc_readiness: dict[str, UndergradDocStatus] = Field(default_factory=dict)
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def sync_backwards_compatible_fields(self) -> StudentProfileUpsert:
        self.bachelor_degree = self.bachelor_degree.strip()
        self.prior_education = self.prior_education.strip()
        self.target_us_master_program = self.target_us_master_program.strip()
        self.target_us_program = self.target_us_program.strip()
        self.target_term = self.target_term.strip()
        self.test_scores_summary = self.test_scores_summary.strip()
        self.home_ties_summary = self.home_ties_summary.strip()

        if self.prior_education and not self.bachelor_degree:
            self.bachelor_degree = self.prior_education
        elif self.bachelor_degree and not self.prior_education:
            self.prior_education = self.bachelor_degree

        if not self.prior_education or len(self.prior_education) < 2:
            raise ValueError(
                "At least one of 'prior_education' or 'bachelor_degree' is required (minimum 2 characters)."
            )

        if self.target_us_program and not self.target_us_master_program:
            self.target_us_master_program = self.target_us_program
        elif self.target_us_master_program and not self.target_us_program:
            self.target_us_program = self.target_us_master_program

        if not self.target_us_program or len(self.target_us_program) < 2:
            raise ValueError(
                "At least one of 'target_us_program' or 'target_us_master_program' is required (minimum 2 characters)."
            )

        return self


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
    generate_requirements: bool = True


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
    requirement_level: DocumentRequirementLevel = "required"
    category: DocumentCategory = "general"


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
    "discover",
    "history",
]


class OpenCopilotDashboardArgs(BaseModel):
    tab: UiTab = "overview"
    phase: UniversityPhase | None = None
    bucket: DocumentBucket | None = None
    task_status: TaskStatus | None = None
    history_limit: int = Field(default=50, ge=1, le=500)
    seed_if_empty: bool = False
    read_file_id: str | None = Field(default=None, max_length=80)


class ManageApplicationsArgs(BaseModel):
    profile: StudentProfileUpsert | None = None
    seed_quickstart: bool = False
    force_reset_quickstart: bool = False
    sync_university_documents: bool = False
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


class DiscoverArgs(BaseModel):
    mode: Literal["all", "seasons", "universities", "professors"] = "all"
    application_level: ApplicationLevel = "graduate"
    query: str = Field(default="", max_length=200)
    major_or_topic: str = Field(default="", max_length=200)
    university_for_professors: str = Field(default="", max_length=200)
    season: SeasonName | None = None
    state: str = Field(default="", max_length=80)
    limit: int = Field(default=6, ge=1, le=20)
