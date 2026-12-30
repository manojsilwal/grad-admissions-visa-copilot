"""Subject-driven & per-university dynamic document requirements engine.

Generates tailored core checklists (from the student's chosen subject/level) plus
university-specific requirements (English tests, GRE/GMAT/SAT/ACT, financial proof
timing, and subject-specific supplements) so each user gets a checklist specific to them.
"""

from __future__ import annotations

from typing import Any

VERIFY_NOTE = "Verify on official portal."


def _map_readiness(value: str | None, default_status: str, default_note: str) -> tuple[str, str]:
    if not value:
        return default_status, default_note
    val = value.strip().lower()
    if val in {"ready", "in_progress", "missing"}:
        return val, default_note
    if val == "not_applicable":
        return "ready", f"{default_note} (Marked Not Applicable during onboarding.)"
    return default_status, default_note


def classify_subject(program: str, major: str = "", level: str = "graduate") -> dict[str, Any]:
    """Classify target program + major into a subject group and default test type."""
    text = f"{program} {major}".strip().lower()
    norm_level = (level or "graduate").strip().lower()
    is_ug = norm_level == "undergraduate"
    is_intern = norm_level == "internship"

    def _pack(key: str, label: str, grad_test: str = "GRE") -> dict[str, Any]:
        if is_intern:
            test_type = "English Oral / IELTS"
        elif is_ug:
            test_type = "SAT/ACT"
        else:
            test_type = grad_test
        return {
            "key": key,
            "label": label,
            "test_type": test_type,
        }

    # Check most specific fields first to avoid substring collisions.
    if any(
        kw in text
        for kw in (
            "hotel",
            "hospitality",
            "culinary",
            "tourism",
            "resort",
            "f&b",
            "food & beverage",
            "front office",
            "event management",
            "lodging",
        )
    ):
        return _pack("hospitality_hotel", "Hospitality & Hotel Management", "GRE")
    if any(
        kw in text
        for kw in (
            "m.arch",
            "march",
            "architecture",
            "interior design",
            "ux",
            "ui/ux",
            "graphic design",
            "industrial design",
            "fine art",
            "mfa",
            "bfa",
            "film",
            "music",
            "theater",
            "theatre",
            "fashion",
            "animation",
            "design",
        )
    ):
        return _pack("design_arch_arts", "Design, Architecture & Arts", "GRE")

    if any(
        kw in text
        for kw in (
            "mba",
            "business",
            "finance",
            "accounting",
            "marketing",
            "supply chain",
            "management",
            "business analytics",
            "entrepreneurship",
            "mfin",
            "msba",
        )
    ):
        return _pack("business_mba", "Business & Management", "GMAT/GRE")

    if any(
        kw in text
        for kw in (
            "ll.m",
            "llm",
            "law",
            "juris",
            "mpa",
            "mpp",
            "public policy",
            "public administration",
            "economics",
            "education",
            "history",
            "english",
            "literature",
            "political science",
            "international relations",
            "journalism",
            "sociology",
            "linguistics",
            "humanities",
        )
    ):
        return _pack("humanities_law_policy", "Humanities, Law & Policy", "GRE")

    if any(
        kw in text
        for kw in (
            "food",
            "nutrition",
            "dietetics",
            "dairy",
            "agricultur",
            "agronomy",
            "horticulture",
            "animal science",
            "poultry",
            "crop science",
            "fermentation",
            "cereal",
        )
    ):
        return _pack("food_agri_bio", "Food Science, Agriculture & Life Sciences", "GRE")

    if any(
        kw in text
        for kw in (
            "public health",
            "mph",
            "nursing",
            "bsn",
            "msn",
            "pharmacy",
            "biology",
            "biotech",
            "biotechnology",
            "neuroscience",
            "psychology",
            "medicine",
            "epidemiology",
            "healthcare",
            "health",
            "clinical",
            "biomedical",
        )
    ):
        return _pack("health_bio_nursing", "Health, Bio & Nursing", "GRE")

    if any(
        kw in text
        for kw in (
            "computer science",
            "artificial intelligence",
            "machine learning",
            "data science",
            "software eng",
            "cybersecurity",
            "information security",
            "information technology",
            "information systems",
            "informatics",
            "ms cs",
            "mscs",
            "b.s. cs",
            "bs cs",
            "computing",
            "robotics",
            " cs ",
        )
    ) or text.endswith(" cs") or text.endswith(" ai") or text.endswith(" ml") or text.endswith(" it"):
        return _pack("cs_ai_data", "Computer Science & AI", "GRE")

    if any(
        kw in text
        for kw in (
            "electrical",
            "mechanical",
            "civil",
            "chemical",
            "aerospace",
            "structural",
            "petroleum",
            "materials",
            "engineering",
            "meng",
            "m.eng",
        )
    ):
        return _pack("engineering", "Engineering", "GRE")

    if any(
        kw in text
        for kw in (
            "physics",
            "chemistry",
            "mathematics",
            "applied math",
            "statistics",
            "earth science",
            "environmental",
            "geology",
            "astronomy",
        )
    ):
        return _pack("sciences", "Mathematics & Natural Sciences", "GRE")

    return _pack("general", "General Studies", "GRE")


def _core_visa_docs(is_undergrad: bool, readiness: dict[str, str]) -> list[dict[str, Any]]:
    passport_status, passport_note = (
        _map_readiness(
            readiness.get("valid_passport"),
            "ready",
            "Confirm validity extends 6+ months past U.S. entry date.",
        )
        if is_undergrad
        else ("ready", "Confirm validity extends 6+ months past entry date.")
    )
    fin_status, fin_note = (
        _map_readiness(
            readiness.get("financial_support_docs"),
            "missing",
            "Keep originals offline; never paste account numbers here.",
        )
        if is_undergrad
        else ("missing", "Keep originals offline; never paste account numbers here.")
    )
    return [
        {
            "title": (
                "Official Admission & Scholarship Letter"
                if is_undergrad
                else "Official Admission & Funding Letter"
            ),
            "bucket": "visa",
            "status": "missing",
            "notes": (
                "Save PDF showing program dates, major, and merit scholarship terms."
                if is_undergrad
                else "Save PDF showing program dates and assistantship terms."
            ),
            "requirement_level": "required",
            "category": "visa",
        },
        {
            "title": "Form I-20 (Verify SEVIS ID & Dates)",
            "bucket": "visa",
            "status": "missing",
            "notes": "Verify spelling and date of birth match passport exactly.",
            "requirement_level": "required",
            "category": "visa",
        },
        {
            "title": "SEVIS I-901 Fee Payment Receipt",
            "bucket": "visa",
            "status": "missing",
            "notes": "Print confirmation receipt for consular visa interview.",
            "requirement_level": "required",
            "category": "visa",
        },
        {
            "title": "DS-160 Confirmation Page",
            "bucket": "visa",
            "status": "missing",
            "notes": "Keep barcode confirmation; do not store ID numbers in notes.",
            "requirement_level": "required",
            "category": "visa",
        },
        {
            "title": "Valid Passport (6+ Months Validity)",
            "bucket": "visa",
            "status": passport_status,
            "notes": passport_note,
            "requirement_level": "required",
            "category": "visa",
        },
        {
            "title": (
                "Financial Support & Bank Sponsor Letters"
                if is_undergrad
                else "Financial Sponsorship & Bank Support Letters"
            ),
            "bucket": "visa",
            "status": fin_status,
            "notes": fin_note,
            "requirement_level": "required",
            "category": "financial",
        },
        {
            "title": (
                "Original High School / Board Certificates"
                if is_undergrad
                else "Original Academic Transcripts & Certificates"
            ),
            "bucket": "visa",
            "status": "ready",
            "notes": "Folder ready for consular interview.",
            "requirement_level": "required",
            "category": "academic",
        },
    ]


def build_core_documents(
    level: str,
    program: str,
    major: str = "",
    course_type: str = "either_unsure",
    readiness: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build shared core (university_id=None) admissions & visa documents for the user's subject."""
    norm_level = (level or "graduate").strip().lower()
    is_ug = norm_level == "undergraduate"
    is_intern = norm_level == "internship"
    subj = classify_subject(program, major, level)
    subj_key = subj["key"]
    rd = readiness or {}

    if is_intern:
        return [
            # Shared Admissions / Application Packet (6 items)
            {
                "title": "Enrollment Verification & NOC (Pre-Graduation)",
                "bucket": "admissions",
                "status": "in_progress",
                "notes": "Official registrar letter confirming active student status, remaining semesters, and No Objection Certificate (NOC) for U.S. J-1 internship.",
                "requirement_level": "required",
                "category": "academic",
            },
            {
                "title": "Hospitality/Field CV & Portfolio",
                "bucket": "admissions",
                "status": "in_progress",
                "notes": "1–2 page CV highlighting practical rotations, customer service/lab skills, certifications, and supervisor details.",
                "requirement_level": "required",
                "category": "portfolio",
            },
            {
                "title": "Academic Transcripts (Current Semester)",
                "bucket": "admissions",
                "status": "ready",
                "notes": "Latest unofficial university transcript PDF covering completed semesters to date.",
                "requirement_level": "required",
                "category": "academic",
            },
            {
                "title": "English Screening / Sponsor Oral Interview",
                "bucket": "admissions",
                "status": "in_progress",
                "notes": "Most J-1 sponsors assess spoken English via live video interview or IELTS/Duolingo score.",
                "requirement_level": "required",
                "category": "english",
            },
            {
                "title": "2 Academic / Work References",
                "bucket": "admissions",
                "status": "missing",
                "notes": "Contact info & brief recommendation from faculty advisor or internship/hotel supervisor.",
                "requirement_level": "required",
                "category": "academic",
            },
            {
                "title": "Training Rotation Preferences (Department / Role)",
                "bucket": "admissions",
                "status": "in_progress",
                "notes": "Rank preferred departments (e.g., Front Office, F&B, Culinary, Rooms Division, Operations) for DS-7002.",
                "requirement_level": "optional",
                "category": "academic",
            },
            # J-1 Visa Packet (8 items)
            {
                "title": "Signed Internship Offer / Host Agreement",
                "bucket": "visa",
                "status": "missing",
                "notes": "Signed offer showing training dates, weekly hours (32+ hrs/week), stipend/wage, and housing terms.",
                "requirement_level": "required",
                "category": "visa",
            },
            {
                "title": "Form DS-7002 (Training/Internship Placement Plan)",
                "bucket": "visa",
                "status": "missing",
                "notes": "Signed by intern, host supervisor, and J-1 sponsor — details phased training rotations and learning objectives.",
                "requirement_level": "required",
                "category": "visa",
            },
            {
                "title": "Form DS-2019 (Issued by J-1 Sponsor)",
                "bucket": "visa",
                "status": "missing",
                "notes": "Original Certificate of Eligibility for J-1 status. Verify spelling, DOB, program dates, and SEVIS ID.",
                "requirement_level": "required",
                "category": "visa",
            },
            {
                "title": "J-1 SEVIS I-901 Fee Receipt ($220)",
                "bucket": "visa",
                "status": "missing",
                "notes": "Pay $220 J-1 SEVIS I-901 fee at fmjfee.com and print receipt for the consular interview.",
                "requirement_level": "required",
                "category": "visa",
            },
            {
                "title": "DS-160 Confirmation Page",
                "bucket": "visa",
                "status": "missing",
                "notes": "Complete DS-160 for J-1 category and print barcode confirmation page.",
                "requirement_level": "required",
                "category": "visa",
            },
            {
                "title": "Valid Passport (6+ Months Validity)",
                "bucket": "visa",
                "status": "ready",
                "notes": "Confirm passport stays valid 6+ months beyond your planned U.S. J-1 program end date.",
                "requirement_level": "required",
                "category": "visa",
            },
            {
                "title": "Sponsor Fee & Initial Living Funds Buffer",
                "bucket": "visa",
                "status": "missing",
                "notes": "Document liquid buffer for sponsor fee, SEVIS ($220), MRV ($185), flights, and first month deposit.",
                "requirement_level": "required",
                "category": "financial",
            },
            {
                "title": "Home Ties & Return-to-Complete-Degree Proof",
                "bucket": "visa",
                "status": "in_progress",
                "notes": "Keep enrollment proof, remaining credit schedule, and NOC showing you will return to finish your degree.",
                "requirement_level": "required",
                "category": "visa",
            },
        ]

    if is_ug:
        docs: list[dict[str, Any]] = [
            {
                "title": "High School Transcripts (Grades 9–12)",
                "bucket": "admissions",
                "status": _map_readiness(
                    rd.get("high_school_transcripts"),
                    "in_progress",
                    "Official school-sealed transcripts and English translation if needed.",
                )[0],
                "notes": _map_readiness(
                    rd.get("high_school_transcripts"),
                    "in_progress",
                    "Official school-sealed transcripts and English translation if needed.",
                )[1],
                "requirement_level": "required",
                "category": "academic",
            },
            {
                "title": "+2 / Board Exam Certificate",
                "bucket": "admissions",
                "status": _map_readiness(
                    rd.get("board_exam_certificate"),
                    "in_progress",
                    "NEB / +2 / A-Levels / IB / CBSE final or predicted grades certificate.",
                )[0],
                "notes": _map_readiness(
                    rd.get("board_exam_certificate"),
                    "in_progress",
                    "NEB / +2 / A-Levels / IB / CBSE final or predicted grades certificate.",
                )[1],
                "requirement_level": "required",
                "category": "academic",
            },
            {
                "title": "English Proficiency (IELTS / TOEFL / Duolingo)",
                "bucket": "admissions",
                "status": _map_readiness(
                    rd.get("english_proficiency"),
                    "in_progress",
                    "Schedule official score sends to Common App universities early.",
                )[0],
                "notes": _map_readiness(
                    rd.get("english_proficiency"),
                    "in_progress",
                    "Schedule official score sends to Common App universities early.",
                )[1],
                "requirement_level": "required",
                "category": "english",
            },
            {
                "title": "SAT / ACT Score Plan",
                "bucket": "admissions",
                "status": _map_readiness(
                    rd.get("sat_act_status"),
                    "in_progress",
                    "Verify test-required vs test-optional and merit scholarship score thresholds.",
                )[0],
                "notes": _map_readiness(
                    rd.get("sat_act_status"),
                    "in_progress",
                    "Verify test-required vs test-optional and merit scholarship score thresholds.",
                )[1],
                "requirement_level": "conditional",
                "category": "testing",
            },
            {
                "title": "Common App Personal Essay & Supplements",
                "bucket": "admissions",
                "status": _map_readiness(
                    rd.get("personal_essay"),
                    "in_progress",
                    "650-word Common App essay aligned with your target major and F-1 story.",
                )[0],
                "notes": _map_readiness(
                    rd.get("personal_essay"),
                    "in_progress",
                    "650-word Common App essay aligned with your target major and F-1 story.",
                )[1],
                "requirement_level": "required",
                "category": "academic",
            },
            {
                "title": "Counselor Report & Teacher LORs",
                "bucket": "admissions",
                "status": _map_readiness(
                    rd.get("counselor_teacher_lors"),
                    "missing",
                    "Invite school counselor and 2 core-subject teachers via Common App.",
                )[0],
                "notes": _map_readiness(
                    rd.get("counselor_teacher_lors"),
                    "missing",
                    "Invite school counselor and 2 core-subject teachers via Common App.",
                )[1],
                "requirement_level": "required",
                "category": "academic",
            },
        ]
        # Keep CS/engineering/general undergrad at the exact 6 core admissions + 7 visa = 13 items,
        # and add a tailored supplemental item for portfolio/business/health majors.
        if subj_key == "design_arch_arts":
            docs.append(
                {
                    "title": "Creative / Design Portfolio",
                    "bucket": "admissions",
                    "status": "missing",
                    "notes": "Prepare 10–20 curated works (SlideRoom / PDF) tailored to your studio major.",
                    "requirement_level": "required",
                    "category": "portfolio",
                }
            )
        elif subj_key == "business_mba":
            docs.append(
                {
                    "title": "Activities & Leadership Resume",
                    "bucket": "admissions",
                    "status": "in_progress",
                    "notes": "Highlight clubs, entrepreneurship, leadership roles, and quant coursework.",
                    "requirement_level": "optional",
                    "category": "portfolio",
                }
            )
        elif subj_key == "health_bio_nursing":
            docs.append(
                {
                    "title": "Science Lab / Shadowing Summary",
                    "bucket": "admissions",
                    "status": "in_progress",
                    "notes": "Document lab coursework, volunteering, or clinical observation hours.",
                    "requirement_level": "optional",
                    "category": "portfolio",
                }
            )
        docs.extend(_core_visa_docs(True, rd))
        return docs

    # Graduate core admissions docs tailored by subject
    if subj_key == "cs_ai_data":
        adm_docs = [
            ("Academic CV (2-page technical/research format)", "in_progress", "Include GPA, CS/AI projects, publications, and tech stack.", "required", "academic"),
            ("Statement of Purpose (Tailored per program)", "in_progress", "Align academic goals cleanly with F-1 visa story.", "required", "academic"),
            ("Combined Academic Transcripts PDF", "ready", "Unofficial combined PDF for portal uploads.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Schedule official ETS/IELTS score sends early; verify Duolingo policy per school.", "required", "english"),
            ("3 Letters of Recommendation (LORs)", "missing", "Send packet & early reminder to recommenders.", "required", "academic"),
            ("GitHub / Research Portfolio Summary", "ready", "Public links only; no private credentials.", "optional", "portfolio"),
        ]
    elif subj_key == "business_mba":
        adm_docs = [
            ("Professional Resume (1–2 page business format)", "in_progress", "Quantify business impact, leadership, and career progression.", "required", "academic"),
            ("Admissions Essays & Career Goals Statement", "in_progress", "Focus on short/long-term goals and why MBA/business now.", "required", "academic"),
            ("Combined Academic Transcripts PDF", "ready", "Unofficial combined PDF for portal uploads.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Verify waiver options if prior degree was taught in English.", "required", "english"),
            ("2–3 Professional / Academic Recommendations", "missing", "Prefer direct managers/supervisors for MBA applications.", "required", "academic"),
            ("GMAT / GRE Score Plan", "missing", "Check each school's waiver policy for quantitative background or work experience.", "conditional", "testing"),
        ]
    elif subj_key == "design_arch_arts":
        adm_docs = [
            ("Creative / Design Portfolio (PDF or Web)", "in_progress", "Curate 12–20 strongest projects with role, process, and final visuals.", "required", "portfolio"),
            ("Design Statement of Purpose", "in_progress", "Explain design philosophy, studio focus, and target faculty.", "required", "academic"),
            ("Academic CV & Transcripts PDF", "ready", "Combine CV, transcripts, and exhibition/project credits.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Check minimum speaking/writing bands per department.", "required", "english"),
            ("3 Letters of Recommendation (LORs)", "missing", "Include studio professors or creative directors.", "required", "academic"),
        ]
    elif subj_key == "food_agri_bio":
        adm_docs = [
            ("Academic CV (Research & Lab Format)", "in_progress", "Include GPA, food chemistry/microbiology/processing labs, QA/QC internships, and thesis/publications.", "required", "academic"),
            ("Statement of Purpose (Lab & Faculty Fit)", "in_progress", "Connect your food tech/science background to specific U.S. faculty labs and align with your F-1 story.", "required", "academic"),
            ("Combined Academic Transcripts PDF", "ready", "Unofficial combined PDF for portal uploads.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Schedule official ETS/IELTS score sends early; verify Duolingo policy per school.", "required", "english"),
            ("3 Letters of Recommendation (Academic / Lab)", "missing", "Request from thesis advisor, food lab faculty, or QA/R&D supervisor.", "required", "academic"),
            ("Lab / Food Processing Research Summary", "in_progress", "Summarize lab instruments, food safety/HACCP work, or undergraduate research.", "optional", "portfolio"),
        ]
    elif subj_key == "health_bio_nursing":
        adm_docs = [
            ("Academic / Clinical CV", "in_progress", "Detail lab/clinical hours, research, publications, and certifications.", "required", "academic"),
            ("Statement of Purpose (Health / Research Goals)", "in_progress", "Connect clinical/lab background to population health or biomedical goals.", "required", "academic"),
            ("Combined Academic Transcripts PDF", "ready", "Keep unofficial scans ready alongside official credential plans.", "required", "academic"),
            ("WES / Course-by-Course Credential Evaluation", "missing", "Often required for SOPHAS / public health & nursing programs.", "conditional", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Health/nursing programs often enforce higher speaking minimums.", "required", "english"),
            ("3 Letters of Recommendation (LORs)", "missing", "Request from academic advisors or clinical/lab supervisors.", "required", "academic"),
        ]
    elif subj_key == "humanities_law_policy":
        adm_docs = [
            ("Academic Writing Sample (10–20 pages)", "in_progress", "Select a polished thesis chapter, legal memo, or seminar paper.", "required", "portfolio"),
            ("Statement of Purpose", "in_progress", "Highlight analytical focus, policy/legal questions, and faculty fit.", "required", "academic"),
            ("Academic CV & Transcripts PDF", "ready", "Include publications, teaching, internships, and transcripts.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Humanities/law programs often require high reading & writing subscores.", "required", "english"),
            ("3 Academic Letters of Recommendation", "missing", "Request from faculty who can assess your writing and analysis.", "required", "academic"),
        ]
    elif subj_key in {"engineering", "sciences"}:
        adm_docs = [
            ("Academic CV (2-page technical/research format)", "in_progress", "Include GPA, lab/design projects, publications, and tools.", "required", "academic"),
            ("Statement of Purpose (Tailored per program)", "in_progress", "Align thesis/coursework goals with target department labs.", "required", "academic"),
            ("Combined Academic Transcripts PDF", "ready", "Unofficial combined PDF for portal uploads.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Schedule official score sends before priority cutoffs.", "required", "english"),
            ("3 Letters of Recommendation (LORs)", "missing", "Send packet & early reminder to recommenders.", "required", "academic"),
            ("Engineering / Lab Project Summary", "in_progress", "Highlight CAD, lab equipment, simulation, or thesis outcomes.", "optional" if course_type != "thesis_research" else "conditional", "portfolio"),
        ]
    else:
        adm_docs = [
            ("Academic CV / Resume (2-page format)", "in_progress", "Include GPA, key projects, experience, and skills.", "required", "academic"),
            ("Statement of Purpose (Tailored per program)", "in_progress", "Align academic goals cleanly with F-1 visa story.", "required", "academic"),
            ("Combined Academic Transcripts PDF", "ready", "Unofficial combined PDF for portal uploads.", "required", "academic"),
            ("Official English Test Scores (IELTS/TOEFL)", "in_progress", "Schedule official score sends early.", "required", "english"),
            ("3 Letters of Recommendation (LORs)", "missing", "Send packet & early reminder to recommenders.", "required", "academic"),
        ]

    docs = [
        {
            "title": title,
            "bucket": "admissions",
            "status": status,
            "notes": notes,
            "requirement_level": req_level,
            "category": cat,
        }
        for title, status, notes, req_level, cat in adm_docs
    ]
    docs.extend(_core_visa_docs(False, rd))
    return docs


# Curated school baseline policies:
# tuple of (aliases, policy_dict)
_SCHOOL_POLICIES: list[tuple[tuple[str, ...], dict[str, Any]]] = [
    (
        ("purdue",),
        {
            "grad_eng": ("required", "IELTS 6.5 (no band < 6.0) or TOEFL 80; Duolingo generally not accepted for grad."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 115 accepted for first-year review."),
            "grad_gre": ("not_required", "GRE not required / optional for most Purdue graduate tracks (verify department)."),
            "ug_sat": ("required", "SAT or ACT required for Purdue first-year admission."),
            "fin": ("conditional", "Post-admit financial certification for I-20 (waived if fully funded by RA/TA)."),
            "wes": False,
        },
    ),
    (
        ("university of georgia", "(uga)"),
        {
            "grad_eng": ("required", "IELTS 6.5 (bands >= 6.0) or TOEFL 80 required for international applicants."),
            "ug_eng": ("required", "IELTS 6.5 or TOEFL 80 required unless exempt by English schooling."),
            "grad_gre": ("required", "GRE compulsory for select UGA graduate departments (verify your program)."),
            "ug_sat": ("required", "SAT or ACT required by University System of Georgia policy."),
            "fin": ("conditional", "Submit Certificate of Finances post-admit for I-20 issuance."),
            "wes": False,
        },
    ),
    (
        ("illinois", "uiuc"),
        {
            "grad_eng": ("conditional", "IELTS 7.5 / TOEFL 103 for full status & TA eligibility (6.5 / 79 limited)."),
            "ug_eng": ("required", "IELTS 6.5–7.5, TOEFL 80–102, or Duolingo 105–125 depending on college."),
            "grad_gre": ("optional", "GRE optional for many UIUC graduate programs; submit only if it strengthens your profile."),
            "ug_sat": ("optional", "Test-optional for UIUC undergraduate admission; check Honors/scholarship impact."),
            "fin": ("conditional", "Financial proof requested after admission to issue Form I-20."),
            "wes": False,
        },
    ),
    (
        ("arizona state", "(asu)"),
        {
            "grad_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 105 accepted."),
            "ug_eng": ("required", "IELTS 6.0, TOEFL 61+, or Duolingo 95+ accepted for undergrad."),
            "grad_gre": ("conditional", "GRE required for select ASU graduate tracks (e.g. MS CS); optional for others."),
            "ug_sat": ("optional", "Test-optional for admission; SAT/ACT can boost merit scholarship tiers."),
            "fin": ("required", "Financial Guarantee & bank statement requested upfront / for fast I-20."),
            "wes": False,
        },
    ),
    (
        ("texas at dallas", "(utd)"),
        {
            "grad_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 105 accepted; waiver possible for select degrees."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 105 accepted."),
            "grad_gre": ("required", "GRE required for select UTD graduate tracks and scholarship consideration unless waived."),
            "ug_sat": ("optional", "Test-optional for admission; strongly recommended for AES merit scholarships."),
            "fin": ("required", "Financial affidavit & bank letter required early for I-20 processing."),
            "wes": True,
        },
    ),
    (
        ("wisconsin", "uw-madison"),
        {
            "grad_eng": ("required", "IELTS 7.0 or TOEFL 92 (Duolingo 125 accepted by select programs)."),
            "ug_eng": ("required", "IELTS 6.5–7.0, TOEFL 80–95, or Duolingo 115–125."),
            "grad_gre": ("optional", "GRE optional for many UW–Madison graduate programs; verify specific department policies."),
            "ug_sat": ("optional", "Test-optional for UW–Madison undergraduate admission."),
            "fin": ("conditional", "Post-admit financial documentation required for I-20."),
            "wes": False,
        },
    ),
    (
        ("north carolina state", "ncsu"),
        {
            "grad_eng": ("required", "IELTS 6.5 (bands >= 6.5) or TOEFL 80 (sections >= 18)."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 110 accepted."),
            "grad_gre": ("optional", "GRE optional/waived for most NCSU graduate cohorts; verify your department."),
            "ug_sat": ("required", "SAT/ACT required for UNC System applicants (check current cycle waiver)."),
            "fin": ("conditional", "Certificate of Financial Responsibility submitted post-admit for I-20."),
            "wes": False,
        },
    ),
    (
        ("minnesota", "umn"),
        {
            "grad_eng": ("required", "IELTS 6.5 or TOEFL 79 (higher writing/speaking for TA roles)."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 79, or Duolingo 110 accepted."),
            "grad_gre": ("not_required", "GRE not required for many UMN graduate programs; verify your department."),
            "ug_sat": ("optional", "Test-optional for UMN first-year applicants."),
            "fin": ("conditional", "Financial certification submitted after admission for I-20."),
            "wes": False,
        },
    ),
    (
        ("colorado boulder",),
        {
            "grad_eng": ("required", "IELTS 6.0–7.0, TOEFL 75–100, or Duolingo 120 depending on department."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 75–83, or Duolingo 120 accepted."),
            "grad_gre": ("optional", "GRE optional for many CU Boulder graduate tracks; verify your department."),
            "ug_sat": ("optional", "Test-optional for CU Boulder undergraduate admission."),
            "fin": ("conditional", "Post-admit bank statement required for Form I-20."),
            "wes": False,
        },
    ),
    (
        ("michigan state",),
        {
            "grad_eng": ("required", "IELTS 6.5 or TOEFL 80; Duolingo accepted by select programs."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 79, or Duolingo 110 accepted."),
            "grad_gre": ("optional", "GRE optional for select engineering/CS tracks."),
            "ug_sat": ("optional", "Test-optional for admission and merit scholarship review."),
            "fin": ("conditional", "Affidavit of Support submitted post-admit for I-20."),
            "wes": False,
        },
    ),
    (
        ("south florida", "(usf)"),
        {
            "grad_eng": ("required", "IELTS 6.5, TOEFL 79, or Duolingo 110 accepted."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 79, or Duolingo 110 accepted."),
            "grad_gre": ("required", "GRE required by several USF graduate engineering/business tracks."),
            "ug_sat": ("required", "SAT or ACT required by Florida Board of Governors for first-year applicants."),
            "fin": ("required", "Financial statement & bank verification required upfront for I-20."),
            "wes": True,
        },
    ),
    (
        ("georgia tech", "georgia institute of technology"),
        {
            "grad_eng": ("required", "IELTS 7.0 (min bands) or TOEFL 90–100 depending on college."),
            "ug_eng": ("required", "IELTS/TOEFL recommended or satisfied via high SAT/ACT EBRW."),
            "grad_gre": ("conditional", "GRE required for select MS/PhD tracks; optional for others."),
            "ug_sat": ("required", "SAT or ACT required by Georgia Tech undergraduate admissions."),
            "fin": ("conditional", "Post-admit financial verification for I-20."),
            "wes": False,
        },
    ),
    (
        ("massachusetts institute of technology", "mit"),
        {
            "grad_eng": ("required", "IELTS 7.0+ or TOEFL 90–100 (department-specific cutoffs)."),
            "ug_eng": ("conditional", "Strongly recommended if English is not primary schooling language."),
            "grad_gre": ("not_required", "GRE not required for MIT EECS and most graduate programs."),
            "ug_sat": ("required", "SAT or ACT required for MIT undergraduate admission."),
            "fin": ("conditional", "Need-based CSS Profile / aid docs if applying for undergraduate aid."),
            "wes": False,
            "css_profile": True,
        },
    ),
    (
        ("stanford",),
        {
            "grad_eng": ("required", "TOEFL 89–100 (IELTS not accepted by all grad tracks — check portal)."),
            "ug_eng": ("optional", "English test optional for Stanford undergrad, but helpful if non-native."),
            "grad_gre": ("optional", "GRE optional or not accepted depending on department."),
            "ug_sat": ("required", "SAT or ACT required for Stanford first-year admission."),
            "fin": ("conditional", "CSS Profile if requesting undergrad aid; post-admit bank letter for grad I-20."),
            "wes": False,
            "css_profile": True,
        },
    ),
    (
        ("carnegie mellon", "cmu"),
        {
            "grad_eng": ("required", "TOEFL 100 / IELTS 7.0–7.5 / Duolingo 120–130 (program-specific)."),
            "ug_eng": ("required", "TOEFL 102, IELTS 7.5, or Duolingo 135 expected."),
            "grad_gre": ("optional", "GRE optional or recommended for CMU SCS/engineering tracks."),
            "ug_sat": ("optional", "Test-optional for CMU (except select School of Computer Science cycles)."),
            "fin": ("conditional", "Post-admit financial docs required for I-20 issuance."),
            "wes": False,
        },
    ),
    (
        ("texas at austin", "ut austin"),
        {
            "grad_eng": ("required", "IELTS 6.5 or TOEFL 79 (higher for TA appointments)."),
            "ug_eng": ("required", "IELTS 6.5 or TOEFL 79 unless exempt."),
            "grad_gre": ("optional", "GRE optional for UT Austin CS; verify exact department."),
            "ug_sat": ("required", "SAT or ACT required for UT Austin first-year admission."),
            "fin": ("conditional", "Financial verification requested after admission for I-20."),
            "wes": False,
        },
    ),
    (
        ("university of michigan",),
        {
            "grad_eng": ("required", "IELTS 6.5 or TOEFL 84 (higher for Rackham TA eligibility)."),
            "ug_eng": ("required", "IELTS 7.0, TOEFL 100, or Duolingo 130 expected."),
            "grad_gre": ("not_required", "GRE not required for Michigan CSE and many Rackham programs."),
            "ug_sat": ("optional", "Test-optional for U-M Ann Arbor undergraduate admission."),
            "fin": ("conditional", "Post-admit financial certification for I-20."),
            "wes": False,
        },
    ),
    (
        ("university of washington",),
        {
            "grad_eng": ("required", "IELTS 7.0, TOEFL 92, or Duolingo 120 for full admission."),
            "ug_eng": ("required", "IELTS 7.0, TOEFL 92, or Duolingo 120 recommended."),
            "grad_gre": ("not_required", "GRE not required for UW Allen School and most grad programs."),
            "ug_sat": ("optional", "Test-optional for UW first-year applicants."),
            "fin": ("conditional", "Post-admit financial documentation for I-20."),
            "wes": False,
        },
    ),
    (
        ("berkeley",),
        {
            "grad_eng": ("required", "IELTS 7.0 or TOEFL 90 required by UC Berkeley Graduate Division."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 115 for UC admission."),
            "grad_gre": ("not_required", "GRE not required for UC Berkeley EECS and most departments."),
            "ug_sat": ("not_required", "Test-blind: UC system does not consider SAT/ACT for admission."),
            "fin": ("conditional", "Post-admit financial statement required for I-20."),
            "wes": False,
        },
    ),
    (
        ("cornell",),
        {
            "grad_eng": ("required", "IELTS 7.0 or TOEFL (writing 20, listening 15, reading 20, speaking 22)."),
            "ug_eng": ("required", "IELTS 7.5, TOEFL 100, or Duolingo 120 expected."),
            "grad_gre": ("optional", "GRE optional or not accepted across many Cornell grad fields."),
            "ug_sat": ("required", "SAT or ACT required for Cornell undergraduate admission."),
            "fin": ("conditional", "CSS Profile for undergrad international financial aid; post-admit bank letter for grad."),
            "wes": False,
            "css_profile": True,
        },
    ),
    (
        ("ohio state",),
        {
            "grad_eng": ("required", "IELTS 7.0, TOEFL 79, or Duolingo 120 accepted."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 79, or Duolingo 120 accepted."),
            "grad_gre": ("optional", "GRE optional for OSU CSE and select programs."),
            "ug_sat": ("required", "SAT or ACT required for OSU Columbus first-year admission."),
            "fin": ("conditional", "Financial review completed post-admit for Form I-20."),
            "wes": False,
        },
    ),
    (
        ("maryland",),
        {
            "grad_eng": ("required", "IELTS 7.0 or TOEFL 96 for full UMD Graduate School enrollment."),
            "ug_eng": ("required", "IELTS 7.0, TOEFL 95, or Duolingo 120 accepted."),
            "grad_gre": ("optional", "GRE optional for UMD CS; check other tracks."),
            "ug_sat": ("optional", "Test-optional for UMD College Park."),
            "fin": ("conditional", "Post-admit financial certification for I-20."),
            "wes": False,
        },
    ),
    (
        ("university of florida",),
        {
            "grad_eng": ("required", "IELTS 6.0 or TOEFL 80 (Duolingo not accepted for grad)."),
            "ug_eng": ("required", "IELTS 6.0 or TOEFL 80 (exemptions via SAT/ACT English)."),
            "grad_gre": ("required", "GRE required for UF CISE and many graduate departments."),
            "ug_sat": ("required", "SAT or ACT required by Florida state university policy."),
            "fin": ("conditional", "Post-admit Certificate of Financial Responsibility for I-20."),
            "wes": False,
        },
    ),
    (
        ("virginia tech",),
        {
            "grad_eng": ("required", "IELTS 6.5 (bands >= 6.5) or TOEFL 90."),
            "ug_eng": ("required", "IELTS 6.5, TOEFL 80, or Duolingo 115 accepted."),
            "grad_gre": ("optional", "GRE optional for Virginia Tech CS and select engineering tracks."),
            "ug_sat": ("optional", "Test-optional for Virginia Tech undergraduate admission."),
            "fin": ("conditional", "Post-admit financial documentation required for I-20."),
            "wes": False,
        },
    ),
]


def _lookup_school_policy(university_name: str) -> dict[str, Any] | None:
    lower = (university_name or "").strip().lower()
    for aliases, policy in _SCHOOL_POLICIES:
        if any(alias in lower for alias in aliases):
            return policy
    return None


_HOST_SPONSOR_POLICIES: list[tuple[tuple[str, ...], dict[str, Any]]] = [
    (
        ("marriott",),
        {
            "eng": ("required", "Fluent spoken English (interview with property HR + J-1 sponsor oral check)."),
            "route": ("required", "Self-arranged offer accepted via HRC International, CIEE, or Alliance Abroad for DS-7002/DS-2019."),
            "fin": ("required", "Typically paid hourly stipend + meals on shift; housing varies by resort/city property."),
            "rot": ("required", "Rooms Division, Front Office, or F&B rotational DS-7002 plan + standard hospitality background check."),
        },
    ),
    (
        ("hilton",),
        {
            "eng": ("required", "Conversational-to-fluent English screened via video interview (IELTS 6.0+ helpful)."),
            "route": ("required", "Direct hotel offer + self-arranged J-1 sponsor saves $1,200–$2,000 vs full placement."),
            "fin": ("required", "Confirm hourly pay, shift meals, and whether property offers subsidized staff housing."),
            "rot": ("required", "Front Office / F&B / Banquet rotations outlined on DS-7002 + pre-arrival onboarding check."),
        },
    ),
    (
        ("hyatt",),
        {
            "eng": ("required", "Live HR + J-1 sponsor oral English screening; clear guest-facing communication expected."),
            "route": ("required", "Accepts designated J-1 sponsors (HRC, Alliance Abroad, InterExchange) for DS-2019 sponsorship."),
            "fin": ("required", "Check paid wage against local rent; several resort properties provide reduced-rate housing."),
            "rot": ("required", "Structured rotational training plan (Culinary, F&B, or Guest Services) + background screening."),
        },
    ),
    (
        ("four seasons",),
        {
            "eng": ("required", "Strong luxury-service English required (multi-round video interview + sponsor oral check)."),
            "route": ("required", "Host issues offer; designated J-1 sponsor processes DS-7002 & DS-2019."),
            "fin": ("required", "Paid hospitality training with shift meals; verify high-cost-city vs resort housing support."),
            "rot": ("required", "Luxury guest-service standards, F&B/Rooms rotations, grooming & background check."),
        },
    ),
    (
        ("ritz-carlton", "ritz carlton"),
        {
            "eng": ("required", "High-proficiency spoken English required for luxury guest interaction & service standards."),
            "route": ("required", "Marriott/Ritz-Carlton property offer paired with self-arranged J-1 sponsor for DS-2019."),
            "fin": ("required", "Verify paid hourly stipend, tip-pool eligibility, and staff housing availability."),
            "rot": ("required", "Gold Standards service orientation, rotational DS-7002 sign-off, and background check."),
        },
    ),
    (
        ("omni",),
        {
            "eng": ("required", "Clear spoken English assessed via property interview and sponsor screening."),
            "route": ("required", "Direct resort HR offer + designated J-1 sponsor for DS-7002 & DS-2019."),
            "fin": ("required", "Many Omni resorts offer subsidized staff housing + shift meals — verify upfront deposit."),
            "rot": ("required", "Resort F&B, Culinary, or Front Desk rotations + seasonal background check."),
        },
    ),
    (
        ("broadmoor",),
        {
            "eng": ("required", "Strong guest-facing English evaluated by Broadmoor HR and sponsor oral test."),
            "route": ("required", "Direct 5-star resort offer paired with approved J-1 sponsor (often self-arranged)."),
            "fin": ("required", "Known for paid training + employee housing options; verify monthly deduction before signing."),
            "rot": ("required", "5-Star / Five-Diamond Culinary, F&B, or Rooms rotation plan + background check."),
        },
    ),
    (
        ("disney",),
        {
            "eng": ("required", "Fluent English video interview required for Disney Hospitality / Cultural programs."),
            "route": ("required", "Verify whether offer falls under J-1 Intern/Trainee or Q-1 Cultural Exchange sponsor rules."),
            "fin": ("required", "Paid hourly wage with Flamingo Crossings Village housing (deducted weekly from paycheck)."),
            "rot": ("required", "Structured guest-experience training track + mandatory housing & background clearance."),
        },
    ),
    (
        ("hrc international",),
        {
            "eng": ("required", "Sponsor conducts mandatory English oral assessment (video call); IELTS 6.0+ optional."),
            "route": ("required", "Supports both Self-Arranged DS-2019 (~$1,750 est.) and Full Placement (~$3,200+ est.)."),
            "fin": ("required", "Compare self-arranged vs placement sponsor fee + $220 SEVIS + insurance before paying."),
            "rot": ("required", "Hospitality-focused DS-7002 specialist (Marriott, Hyatt, Ritz-Carlton, Broadmoor networks)."),
        },
    ),
    (
        ("alliance abroad",),
        {
            "eng": ("required", "Sponsor English screening interview required prior to DS-2019 issuance."),
            "route": ("required", "U.S. Dept. of State designated sponsor offering self-arranged & host-matched J-1 placements."),
            "fin": ("required", "Request itemized fee sheet (program fee, health insurance, SEVIS $220, refund policy)."),
            "rot": ("required", "Reviews host site eligibility, supervisor ratio, and rotational DS-7002 compliance."),
        },
    ),
    (
        ("ciee",),
        {
            "eng": ("required", "English proficiency verified via sponsor interview or accepted test score."),
            "route": ("required", "Well-known J-1 sponsor for self-arranged DS-2019 and select full-placement tracks."),
            "fin": ("required", "Compare self-arranged sponsor fee + insurance against stipend; check refund terms if visa denied."),
            "rot": ("required", "Enforces strict DS-7002 training milestones and site-visit compliance checks."),
        },
    ),
    (
        ("interexchange",),
        {
            "eng": ("required", "Video English interview conducted by sponsor coordinator."),
            "route": ("required", "Cost-competitive J-1 sponsor for self-arranged Intern/Trainee DS-2019 issuance."),
            "fin": ("required", "Verify transparent self-arranged sponsor fee + required J-1 health insurance coverage."),
            "rot": ("required", "Confirms host EIN, supervisor credentials, and non-clerical training plan on DS-7002."),
        },
    ),
    (
        ("intrax",),
        {
            "eng": ("required", "Mandatory spoken English check during sponsor onboarding."),
            "route": ("required", "Designated J-1 Intern/Trainee sponsor accepting self-arranged hospitality & STEM hosts."),
            "fin": ("required", "Itemize sponsor fee, expedited processing (if any), and housing settlement deposit."),
            "rot": ("required", "Reviews host safety, structured rotations, and midpoint/final evaluation requirements."),
        },
    ),
    (
        ("cultural vistas",),
        {
            "eng": ("required", "English verification via sponsor interview or official test score."),
            "route": ("required", "Designated J-1 sponsor strong for business, engineering, architecture, and select hospitality."),
            "fin": ("required", "Check self-arranged fee tier, insurance inclusions, and visa-denial refund policy."),
            "rot": ("required", "Detailed DS-7002 competency plan with supervisor sign-off and midpoint check-in."),
        },
    ),
]


def _lookup_host_sponsor_policy(name: str) -> dict[str, Any] | None:
    lower = (name or "").strip().lower()
    for aliases, policy in _HOST_SPONSOR_POLICIES:
        if any(alias in lower for alias in aliases):
            return policy
    return None


def build_university_documents(
    university_name: str,
    program: str,
    level: str = "graduate",
    major: str = "",
    course_type: str = "either_unsure",
    prior_education: str = "",
) -> list[dict[str, Any]]:
    """Return 4 university/host-specific + subject-specific requirements."""
    del prior_education  # Reserved for future English-medium degree waiver heuristics.
    norm_level = (level or "graduate").strip().lower()
    is_ug = norm_level == "undergraduate"
    is_intern = norm_level == "internship"
    subj = classify_subject(program, major, level)
    subj_key = subj["key"]

    if is_intern:
        hs_policy = _lookup_host_sponsor_policy(university_name) or {}
        eng_req, eng_note = hs_policy.get(
            "eng",
            ("required", "Oral English screening with host HR and J-1 sponsor (IELTS 6.0+ helpful)."),
        )
        route_req, route_note = hs_policy.get(
            "route",
            ("required", "Pair direct host offer with a Dept. of State designated J-1 sponsor for DS-7002 & DS-2019."),
        )
        fin_req, fin_note = hs_policy.get(
            "fin",
            ("required", "Compare sponsor fee, $220 SEVIS, housing cost, and refund policy against monthly stipend."),
        )
        rot_req, rot_note = hs_policy.get(
            "rot",
            ("required", f"Confirm {program or 'internship'} training rotation phases and background check requirements."),
        )
        return [
            {
                "title": "English Screening Policy",
                "bucket": "admissions",
                "status": "missing",
                "notes": f"{university_name}: {eng_note} {VERIFY_NOTE}",
                "requirement_level": eng_req,
                "category": "english",
            },
            {
                "title": "DS-7002 / J-1 Sponsor Route",
                "bucket": "visa",
                "status": "missing",
                "notes": f"{university_name}: {route_note} {VERIFY_NOTE}",
                "requirement_level": route_req,
                "category": "visa",
            },
            {
                "title": "Upfront Fee & Housing Financial Check",
                "bucket": "visa",
                "status": "missing",
                "notes": f"{university_name}: {fin_note} {VERIFY_NOTE}",
                "requirement_level": fin_req,
                "category": "financial",
            },
            {
                "title": "Rotation & Background Check",
                "bucket": "admissions",
                "status": "missing",
                "notes": f"{university_name}: {rot_note} {VERIFY_NOTE}",
                "requirement_level": rot_req,
                "category": "academic",
            },
        ]

    policy = _lookup_school_policy(university_name) or {}

    # 1. English Proficiency
    if is_ug:
        eng_req, eng_note = policy.get(
            "ug_eng",
            ("required", "IELTS, TOEFL, or Duolingo accepted by most U.S. undergraduate portals."),
        )
    else:
        eng_req, eng_note = policy.get(
            "grad_eng",
            ("required", "IELTS or TOEFL required; check department cutoffs and Duolingo acceptance."),
        )
    eng_doc = {
        "title": "English Proficiency (IELTS / TOEFL / Duolingo)",
        "bucket": "admissions",
        "status": "missing",
        "notes": f"{university_name}: {eng_note} {VERIFY_NOTE}",
        "requirement_level": eng_req,
        "category": "english",
    }

    # 2. Standardized Test (SAT/ACT, GMAT/GRE, or GRE)
    if is_ug:
        test_req, test_note = policy.get(
            "ug_sat",
            ("optional", "Check whether this university is test-required, test-optional, or test-blind for scholarships."),
        )
        test_title = "SAT / ACT Score Submission"
    elif subj_key == "business_mba":
        test_req = "conditional" if policy.get("grad_gre", ("", ""))[0] in {"optional", "not_required"} else "required"
        test_note = (
            "GMAT or GRE required for many MBA/business programs unless waived via GPA or work experience."
        )
        test_title = "GMAT / GRE Score Submission"
    else:
        test_req, test_note = policy.get(
            "grad_gre",
            ("optional", "Check department policy: GRE is compulsory for some programs and optional/not required for others."),
        )
        test_title = "GRE General Score"
    test_doc = {
        "title": test_title,
        "bucket": "admissions",
        "status": "ready" if test_req == "not_required" else "missing",
        "notes": f"{university_name}: {test_note} {VERIFY_NOTE}",
        "requirement_level": test_req,
        "category": "testing",
    }

    # 3. Financial Documentation
    if is_ug and policy.get("css_profile"):
        fin_title = "CSS Profile & International Financial Aid Form"
        fin_req = "conditional"
        fin_note = "Submit CSS Profile + tax/income docs if applying for institutional need-based aid."
    else:
        fin_req, fin_note = policy.get(
            "fin",
            ("conditional", "Confirm whether bank/sponsor letters are due upfront or post-admit for Form I-20."),
        )
        fin_title = (
            "Financial Guarantee & Bank Statement (Upfront / Fast I-20)"
            if fin_req == "required"
            else "Financial Certification (Post-Admit for I-20)"
        )
    fin_doc = {
        "title": fin_title,
        "bucket": "admissions",
        "status": "missing",
        "notes": f"{university_name}: {fin_note} {VERIFY_NOTE}",
        "requirement_level": fin_req,
        "category": "financial",
    }

    # 4. Subject / Credential Supplemental
    if subj_key == "design_arch_arts":
        supp_doc = {
            "title": "Department Portfolio Submission",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Upload curated portfolio (SlideRoom/PDF) matching {program} prompts. {VERIFY_NOTE}",
            "requirement_level": "required",
            "category": "portfolio",
        }
    elif subj_key == "food_agri_bio":
        supp_doc = {
            "title": "Faculty Lab Fit & Science Prerequisites (Chem / Microbio)",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Match 2–3 food/agri faculty labs and verify organic chemistry, microbiology, and calculus prerequisites. {VERIFY_NOTE}",
            "requirement_level": "conditional",
            "category": "academic",
        }
    elif subj_key == "health_bio_nursing":
        supp_doc = {
            "title": "WES / ECE Course-by-Course Evaluation",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Required for many health/SOPHAS programs; verify if internal review replaces WES. {VERIFY_NOTE}",
            "requirement_level": "required" if ("public health" in program.lower() or "mph" in program.lower()) else "conditional",
            "category": "academic",
        }
    elif subj_key == "business_mba":
        supp_doc = {
            "title": "School-Specific Business Essays / Video Response",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Complete program-specific essays, career goals, or recorded video interview. {VERIFY_NOTE}",
            "requirement_level": "required",
            "category": "academic",
        }
    elif subj_key == "humanities_law_policy":
        supp_doc = {
            "title": "Department Writing Sample",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Confirm page limit and topic requirements for your {program} writing sample. {VERIFY_NOTE}",
            "requirement_level": "required",
            "category": "portfolio",
        }
    elif is_ug:
        supp_doc = {
            "title": "Major Prerequisites & Supplemental Essay",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Check {program} supplemental essay prompts and high school math/science prerequisites. {VERIFY_NOTE}",
            "requirement_level": "required",
            "category": "academic",
        }
    elif course_type == "thesis_research":
        supp_doc = {
            "title": "Faculty Research Fit / Lab Preference List",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: List 2–3 aligned faculty/labs inside your SOP and portal form. {VERIFY_NOTE}",
            "requirement_level": "conditional",
            "category": "academic",
        }
    else:
        wes_note = " Note: this school commonly requests third-party credential evaluation (WES/ECE) for international degrees." if policy.get("wes") else ""
        supp_doc = {
            "title": "Prerequisite Coursework / Credential Check",
            "bucket": "admissions",
            "status": "missing",
            "notes": f"{university_name}: Verify required {program} prerequisites and transcript evaluation rules.{wes_note} {VERIFY_NOTE}",
            "requirement_level": "conditional",
            "category": "academic",
        }

    return [eng_doc, test_doc, fin_doc, supp_doc]
