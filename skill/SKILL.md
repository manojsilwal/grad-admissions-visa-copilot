---
name: grad-admissions-visa-copilot
description: End-to-end graduate school admissions and F-1 visa preparation copilot. Use when managing U.S. Master's or PhD applications, tracking university deadlines, drafting/approving/editing professor cold emails and recommender outreach, organizing academic documents, logging admissions replies, updating an application dashboard, persisting history and future tasks, or running F-1 visa interview preparation and mock Q&A.
---
# Grad Admissions & Visa Copilot

Manages the full graduate admissions lifecycle in one repeatable workflow: target list tracking, document readiness, email drafting with human approval before sending, incoming reply triage, admission decision/I-20 tracking, persistent history and future-work tracking, and F-1 visa interview preparation.

## When to Use

- Building or updating a graduate school application dashboard or tracker.
- Drafting, editing, reviewing, or preparing approval cards for professor outreach, recommender follow-ups, or admissions inquiries.
- Triaging incoming email replies from universities, faculty, or recommenders and proposing concrete next steps.
- Checking document readiness across CVs, Statements of Purpose, transcripts, test scores, LORs, and financial proofs.
- Saving, restoring, or auditing application history, decisions, and upcoming tasks across sessions.
- Preparing for I-20 issuance, SEVIS/DS-160 milestones, and F-1 visa mock interviews.

## Core Workflow

0. **Complete Initial Student Setup & Application Route Assessment**
   Before seeding or customizing a new student's dashboard, ask for:
   - **Bachelor's degree completed** (degree, major, optional GPA/percentage, and any research or work experience).
   - **Target U.S. Master's course & intake term** (e.g., MS Computer Science, MS Data Science, MBA — Fall 2027).
   - **Course type:** thesis/research track, coursework/professional track, or open to both.
   - **Application route:** directly via university representative/admissions portal, through professors for eligible RA/TA/GA assistantship roles, hybrid (both), or auto-recommend based on eligibility & course type.
   Save the profile via `manage_applications(profile=..., force_reset_quickstart=true)` (using the recommended route: `professor_ra_ta_ga` for research/thesis tracks, `direct_university_rep` for coursework/professional tracks, or `hybrid_both` when exploring both).

1. **Maintain one status dashboard**
   Track four sequential phases for every target program:
   - Phase 1 (Prep & Docs): Academic CV, Statement of Purpose, combined transcript/academic PDF, English test scores, and passport validity.
   - Phase 2 (Outreach & Submission): Professor cold emails, recommender outreach, portal submissions, and application fee status.
   - Phase 3 (Replies & Decisions): Faculty responses, interviews, admission offers, assistantship/funding terms, and I-20 requests.
   - Phase 4 (Visa & Departure): SEVIS fee, DS-160 submission, visa appointment booking, financial packet, and mock interview readiness.

2. **Persist history and future work across sessions**
   Keep one durable state snapshot (via the remote MCP server, JSON backup, workspace doc/sheet, or dashboard export/import) containing:
   - Activity history log: timestamped entries for every status change, draft edit/approval, sent email, logged reply, document update, and visa drill rating.
   - Future tasks queue: open, in-progress, and completed follow-ups with linked university/phase, due date, and priority.
   - Always call `dashboard_get_overview` (or read the latest state snapshot) before starting a session and persist updates after every completed action.

3. **Gate every outbound email behind review and approval**
   Never send an email silently. For every outreach or follow-up message:
   - Create or edit the draft via `draft_create` / `draft_edit` with recipient, subject line, concise body (120 to 180 words for cold emails), and exact attachment reminder.
   - Support inline editing and explicit human approval via `draft_approve`, which marks the draft ready without sending externally.
   - Log sent date after manual sending and create a 7 to 10 day follow-up task via `task_upsert`.

4. **Triage incoming responses accurately**
   When checking inbox updates for faculty, admissions, or recommenders:
   - Summarize the reply in one or two lines (interest level, requested materials, funding signal, or next deadline).
   - Call `reply_log` with the summary, sentiment, and proposed next step, and create a short reply draft ready for approval.
   - Update the program status via `university_upsert` and add any follow-up task.

5. **Track documents separately by audience**
   Keep one checklist split into:
   - Admissions packet (`bucket="admissions"`): CV, tailored SOP, combined academic PDF, LORs, official scores, and writing/project links.
   - Post-admission and visa packet (`bucket="visa"`): Admission letter, I-20, SEVIS I-901 receipt, DS-160 confirmation, passport, financial sponsorship/bank letters, and academic originals.

6. **Run structured F-1 visa interview prep**
   Cover concise, honest, 30 to 45 second answers for the core visa areas:
   - Why this degree, why this university, and why now (consistent with undergraduate background and career goals).
   - Who is funding the program and how living plus tuition expenses are covered.
   - Clear post-graduation plans and strong home-country ties.
   - Mock drill mode: call `visa_mock_question` for one question at a time, critique clarity/brevity/confidence, save the refined answer and readiness score (1-5) via `visa_answer_save`, and suggest a tighter phrasing.

## Gotchas

- **Verify deadlines live before committing:** Priority funding deadlines often close 4 to 8 weeks before general admission deadlines.
- **Avoid generic mass cold emails:** Reference one specific paper, lab focus, or recent project of each professor.
- **Keep SOP and visa stories aligned:** Any career goal or research shift mentioned in the SOP should match the student's visa interview answers.
- **Protect sensitive identifiers:** Never put passport numbers, bank account numbers, or raw credentials inside portable prompts, shared templates, or database notes.
