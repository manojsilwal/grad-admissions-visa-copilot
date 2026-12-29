---
name: grad-admissions-visa-copilot
description: End-to-end U.S. Undergraduate (Bachelor's) and Graduate (Master's/PhD) admissions and F-1 visa preparation copilot. Use when managing applications, running live seasonal intake/university/professor scans, tracking deadlines, checking undergraduate document readiness, drafting/approving outreach emails, triaging replies, persisting history and future tasks, or practicing F-1 visa mock interviews.
---
# Grad & Undergrad Admissions & Visa Copilot

Manages the full U.S. **Undergraduate (Bachelor's)** and **Graduate (Master's / PhD)** admissions lifecycle in one repeatable workflow: initial level & route onboarding, undergraduate document readiness checklists, live date-aware seasonal intake/university/professor discovery, target list tracking, human-approved outreach drafts, reply triage, persistent history and tasks, and F-1 visa interview prep.

## When to Use

- Onboarding an **Undergraduate** (`+2` / High School / A-Levels / IB -> U.S. Bachelor's) or **Graduate** (Bachelor's -> U.S. Master's / PhD) applicant.
- Scanning live U.S. **Fall / Winter / Spring / Summer** intake windows based on today's date.
- Discovering real U.S. universities and real faculty/labs (via OpenAlex / Hipolabs, with zero fabricated emails).
- Drafting, editing, reviewing, or approving outreach cards (Common App / admissions rep, counselor/teacher LOR, or professor RA/TA/GA inquiries).
- Triaging incoming email replies and tracking split Admissions vs. F-1 Visa documents.
- Persisting application history, decisions, tasks, and F-1 visa mock Q&A sessions across sessions.

## Core Workflow

0. **Complete Initial Student Setup & Application Route Assessment**
   Call `open_copilot_dashboard` first. If `onboarding_required` is true, ask for:
   - **Application level:** `undergraduate` (Bachelor's) or `graduate` (Master's / PhD).
   - **Prior education:** High School / `+2` / A-Levels / IB (undergrad) or completed Bachelor's degree + major/GPA (grad), plus optional `test_scores_summary` (SAT/ACT/GRE/IELTS/TOEFL/Duolingo).
   - **Target U.S. program & intake season:** e.g., `B.S. Computer Science` or `MS Computer Science`, with `intake_season` = `auto`, `fall`, `spring`, `summer`, or `winter` (`target_term="auto"` resolves from today's date).
   - **Application route:**
     - **Undergraduate:** `common_app_direct` (Common App / official university portal; undergrads typically do NOT cold-email professors for RA roles before admission, though strong STEM applicants can highlight undergraduate research programs).
     - **Graduate:** `professor_ra_ta_ga` (thesis/research), `direct_university_rep` (coursework/professional), `hybrid_both`, or `auto_recommend`.
   - **Undergraduate Document Readiness (when `application_level == "undergraduate"`):** ask status (`ready` / `in_progress` / `missing` / `not_applicable`) for all 8 checklist items:
     `high_school_transcripts`, `board_exam_certificate`, `english_proficiency`, `sat_act_status`, `personal_essay`, `counselor_teacher_lors`, `financial_support_docs`, `valid_passport`.
   Save via `manage_applications(profile=..., force_reset_quickstart=true)`.

1. **Discover Live Seasons, Universities & Faculty**
   Call `discover_universities_and_faculty` with `mode` (`"all"`, `"seasons"`, `"universities"`, `"professors"`), `application_level`, `query`, `major_or_topic`, `university_for_professors`, `season`, and optional `state`.
   - Always check the live date-aware `seasons` list (`open_now`, `closing_soon`, `upcoming`, `closed`) before committing deadlines.
   - Always verify professor emails on official `.edu` department pages; never fabricate email addresses.
   - Add chosen universities via `manage_applications(universities=[...])`.

2. **Manage the Application Workspace (Batched)**
   Use `manage_applications` to update universities, documents (`bucket="admissions"` or `"visa"`), and tasks in a single call. Seeded undergraduate checklists automatically reflect the 8 `undergrad_doc_readiness` statuses.

3. **Gate Every Outbound Email Behind Review and Approval**
   Use `manage_communications` to create drafts, edit drafts (editing resets approval), approve drafts (`sent=false` — never sends externally), and log incoming replies. Follow up manually after sending with a 7–10 day task.

4. **Run Structured F-1 Visa Mock Interviews**
   Use `practice_visa_interview` to draw timed 30–45 second questions (`program_fit`, `funding`, `home_ties`, `academic_history`, `general`) and save refined answers, critiques, and 1–5 readiness scores.

## 5 Grouped MCP Tools

1. `open_copilot_dashboard` (read-only) — Hydrate the 9-tab interactive Command Center UI and onboarding questions.
2. `manage_applications` — Save profile (undergrad or grad + doc readiness), seed/re-tailor quickstart, and batch-upsert universities, documents, and tasks.
3. `manage_communications` — Batch-create/edit/approve email drafts (`sent=false`) and log replies.
4. `practice_visa_interview` — Save mock answers and draw timed F-1 visa interview questions.
5. `discover_universities_and_faculty` (read-only, open-world) — Live date-aware seasonal intake calendar + U.S. university & professor/lab scanner.

## Gotchas

- **Verify deadlines live:** Priority funding/EA deadlines often close 4–8 weeks before regular admission deadlines.
- **No fabricated professor emails:** Use OpenAlex/ORCID links from `discover_universities_and_faculty` to locate the official `.edu` faculty directory page.
- **Keep SOP/Personal Essay and F-1 visa stories aligned:** Goals and funding plans must match across essays, I-20/sponsor docs, and mock answers.
- **Protect sensitive identifiers:** Never store passport numbers, bank account numbers, or raw credentials in notes or templates.
