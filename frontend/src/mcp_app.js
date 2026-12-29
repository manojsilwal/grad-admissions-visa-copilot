import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "discover", label: "Discover (Live Scan)" },
  { id: "universities", label: "Universities" },
  { id: "drafts", label: "Email Drafts" },
  { id: "documents", label: "Documents" },
  { id: "replies", label: "Replies" },
  { id: "tasks", label: "Tasks" },
  { id: "visa", label: "F-1 Visa Prep" },
  { id: "history", label: "History" },
];

const PHASES = ["prep", "outreach", "replies", "decision", "visa"];
const DOC_STATUSES = ["missing", "in_progress", "ready", "submitted"];
const TASK_STATUSES = ["open", "in_progress", "done", "blocked"];
const INTAKE_SEASONS = ["auto", "fall", "spring", "summer", "winter"];
const UNDERGRAD_DOC_STATUSES = ["ready", "in_progress", "missing", "not_applicable"];

const UNDERGRAD_DOC_FIELDS = [
  { key: "high_school_transcripts", label: "High School Transcripts (9–12)" },
  { key: "board_exam_certificate", label: "Board Exam / +2 / A-Level / IB Certificate" },
  { key: "english_proficiency", label: "English Proficiency (IELTS / TOEFL / Duolingo)" },
  { key: "sat_act_status", label: "SAT / ACT Score Plan" },
  { key: "personal_essay", label: "Common App / Personal Essay" },
  { key: "counselor_teacher_lors", label: "Counselor & Teacher LORs" },
  { key: "financial_support_docs", label: "Financial Support / Sponsor Docs" },
  { key: "valid_passport", label: "Valid Passport (6+ mo validity)" },
];

const UNDERGRAD_DOC_LABELS = Object.fromEntries(
  UNDERGRAD_DOC_FIELDS.map((f) => [f.key, f.label])
);

const state = {
  tab: "overview",
  workspace: null,
  drawnQuestion: null,
  editingDraftId: null,
  editingProfile: false,
  taskFilter: "open",
  busy: false,
  canCallTools: true,
  canSendMessage: false,
  draftPrefill: null,
  profileLevelSynced: false,
  discover: {
    today: "",
    recommended_next_term: "",
    seasons: [],
    universities: [],
    professors: [],
    sources: {},
    query: "",
    major_or_topic: "",
    level: "graduate",
    season: "auto",
    state: "",
    university_for_professors: "",
    prof_topic: "",
    prof_note: "",
    hasScanned: false,
  },
};

const app = new App({ name: "Grad & Visa Command Center", version: "0.5.0" }, {});

function injectExtraStyles() {
  if (document.getElementById("gv-v05-styles")) return;
  const style = document.createElement("style");
  style.id = "gv-v05-styles";
  style.textContent = `
    .pill.open_now, .pill.undergraduate, .pill.graduate { background: var(--accent-bg); color: var(--accent); }
    .pill.closing_soon { background: var(--warn-bg); color: var(--warn); }
    .pill.upcoming { background: var(--surface-alt); color: var(--text); }
    .pill.closed { background: var(--bad-bg); color: var(--bad); }
    .pill.not_applicable { background: var(--surface-alt); color: var(--muted); }
    .season-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 8px;
      margin-top: 8px;
    }
    .season-card {
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 10px;
      background: var(--bg);
    }
    .discover-list { display: grid; gap: 8px; margin-top: 8px; }
    .doc-readiness-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 7px;
      margin-top: 6px;
    }
    .doc-readiness-item {
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 6px 8px;
      background: var(--bg);
    }
    .doc-readiness-item label {
      display: block;
      font-size: 11px;
      color: var(--muted);
      margin-bottom: 4px;
      font-weight: 600;
    }
    .paper-list {
      margin: 6px 0 0;
      padding-left: 16px;
      font-size: 11px;
      color: var(--text);
    }
    .paper-list li { margin-bottom: 3px; }
    .ext-link { color: var(--accent); text-decoration: none; font-weight: 600; }
    .ext-link:hover { text-decoration: underline; }
    .note-box {
      margin-top: 6px;
      padding: 6px 8px;
      border-radius: 6px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      font-size: 11px;
      color: var(--muted);
    }
    .sub-box {
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 10px;
      background: var(--surface);
      margin: 8px 0;
    }
  `;
  document.head.appendChild(style);
}

function esc(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function safeUrl(val) {
  if (!val) return "";
  const s = String(val).trim();
  if (/^https?:\/\//i.test(s)) return s;
  if (/^10\.\d{4,9}\//i.test(s)) return `https://doi.org/${s}`;
  return "";
}

function pill(val) {
  const raw = String(val || "unknown").toLowerCase();
  const safe = esc(raw);
  return `<span class="pill ${safe}">${safe.replaceAll("_", " ")}</span>`;
}

function seasonLabel(s) {
  const map = {
    auto: "Auto (Next Open)",
    fall: "Fall",
    spring: "Spring",
    summer: "Summer",
    winter: "Winter",
  };
  return map[s] || s || "Auto";
}

function levelLabel(lvl) {
  return lvl === "undergraduate"
    ? "Undergraduate (Bachelor's)"
    : "Graduate (Master's / PhD)";
}

function routeLabel(route) {
  const map = {
    direct_university_rep: "Direct via University Representative",
    professor_ra_ta_ga: "Through Professors (RA/TA/GA)",
    hybrid_both: "Hybrid (Both Rep & Professors)",
    common_app_direct: "Common App / Direct University Portal",
    auto_recommend: "Auto-Recommend",
  };
  return map[route] || route || "—";
}

function showToast(msg, kind = "info") {
  const el = document.getElementById("toastBox");
  if (!el) return;
  el.textContent = msg;
  el.className = `toast show ${kind}`;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    el.className = "toast";
  }, 4400);
}

function setBusy(flag, label) {
  state.busy = flag;
  const sub = document.getElementById("statusSub");
  if (sub && label) sub.textContent = label;
  const qBtn = document.getElementById("btnQuickstart");
  const rBtn = document.getElementById("btnRefresh");
  if (qBtn) qBtn.disabled = flag || !state.canCallTools;
  if (rBtn) rBtn.disabled = flag || !state.canCallTools;
}

function parseProfileObject(raw) {
  if (!raw) return null;
  let readiness = raw.undergrad_doc_readiness;
  if (!readiness || typeof readiness !== "object") {
    readiness = {};
    if (raw.undergrad_doc_readiness_json) {
      try {
        readiness = JSON.parse(raw.undergrad_doc_readiness_json);
      } catch {
        readiness = {};
      }
    }
  }
  let roles = raw.eligible_roles || [];
  if (!roles.length && raw.eligible_roles_json) {
    try {
      roles = JSON.parse(raw.eligible_roles_json);
    } catch {
      roles = [];
    }
  }
  return {
    ...raw,
    application_level: raw.application_level === "undergraduate" ? "undergraduate" : "graduate",
    intake_season: raw.intake_season || "auto",
    prior_education: raw.prior_education || raw.bachelor_degree || "",
    target_us_program: raw.target_us_program || raw.target_us_master_program || "",
    undergrad_doc_readiness: readiness,
    eligible_roles: Array.isArray(roles) ? roles : [],
  };
}

function getProfile() {
  const raw =
    state.workspace?.student_profile ||
    state.workspace?.overview?.student_profile ||
    null;
  return parseProfileObject(raw);
}

function applyDiscoveryPayload(sc) {
  if (!sc) return;
  const rawSeasons = sc.seasons;
  if (Array.isArray(rawSeasons)) {
    state.discover.seasons = rawSeasons;
    state.discover.hasScanned = true;
  } else if (rawSeasons && Array.isArray(rawSeasons.seasons)) {
    state.discover.seasons = rawSeasons.seasons;
    state.discover.recommended_next_term =
      rawSeasons.recommended_next_term || state.discover.recommended_next_term;
    state.discover.today = rawSeasons.today || state.discover.today;
    state.discover.hasScanned = true;
  }
  if (sc.today) state.discover.today = sc.today;
  if (sc.recommended_next_term) {
    state.discover.recommended_next_term = sc.recommended_next_term;
  }
  if (Array.isArray(sc.universities_found)) {
    state.discover.universities = sc.universities_found;
    state.discover.hasScanned = true;
  } else if (Array.isArray(sc.universities_found?.universities)) {
    state.discover.universities = sc.universities_found.universities;
    state.discover.hasScanned = true;
  }
  if (Array.isArray(sc.professors_found)) {
    state.discover.professors = sc.professors_found;
    state.discover.hasScanned = true;
  } else if (Array.isArray(sc.professors_found?.professors)) {
    state.discover.professors = sc.professors_found.professors;
    if (sc.professors_found.note) {
      state.discover.prof_note = sc.professors_found.note;
    }
    state.discover.hasScanned = true;
  }
  if (sc.sources && typeof sc.sources === "object") {
    state.discover.sources = { ...state.discover.sources, ...sc.sources };
    if (sc.sources.professors_note) {
      state.discover.prof_note = sc.sources.professors_note;
    }
  }
  if (sc.note && !state.discover.prof_note) {
    state.discover.prof_note = sc.note;
  }
}

function applyToolPayload(result) {
  const sc = result?.structuredContent || null;
  if (!sc) return;
  if (sc.ui_tab && TABS.some((t) => t.id === sc.ui_tab)) {
    state.tab = sc.ui_tab;
  }
  if (sc.next_question) {
    state.drawnQuestion = sc.next_question;
  }
  if (sc.workspace && sc.workspace.tables) {
    state.workspace = sc.workspace;
  } else if (sc.tables && sc.overview) {
    state.workspace = sc;
  }
  applyDiscoveryPayload(sc);

  if (!state.profileLevelSynced) {
    const prof = getProfile();
    if (prof) {
      state.discover.level = prof.application_level;
      if (prof.intake_season && prof.intake_season !== "auto") {
        state.discover.season = prof.intake_season;
      }
      if (!state.discover.major_or_topic && prof.target_us_program) {
        state.discover.major_or_topic = prof.target_us_program;
      }
      state.profileLevelSynced = true;
    }
  }

  const totals = state.workspace?.overview?.totals;
  const sub = document.getElementById("statusSub");
  if (sub && totals) {
    sub.textContent = `${totals.universities} schools · ${totals.drafts_awaiting_approval} drafts to review · ${totals.open_tasks} open tasks`;
  }
  render();
}

async function callGroupedTool(name, args, loadingMsg) {
  if (!state.canCallTools) {
    showToast("This surface is read-only; server tools are unavailable.", "error");
    return null;
  }
  setBusy(true, loadingMsg || "Updating...");
  try {
    const res = await app.callServerTool({ name, arguments: args });
    if (res?.isError) {
      const errTxt = res?.content?.[0]?.text || "Action failed.";
      showToast(errTxt, "error");
      return null;
    }
    applyToolPayload(res);
    return res;
  } catch (err) {
    showToast(`Tool call failed: ${err?.message || err}`, "error");
    return null;
  } finally {
    setBusy(false);
  }
}

function tables() {
  return (
    state.workspace?.tables || {
      universities: [],
      email_drafts: [],
      documents: [],
      incoming_replies: [],
      future_tasks: [],
      visa_qa_sessions: [],
      activity_history: [],
    }
  );
}

function renderTabs() {
  const t = tables();
  const counts = {
    universities: t.universities.length,
    drafts: t.email_drafts.length,
    documents: t.documents.length,
    replies: t.incoming_replies.length,
    tasks: t.future_tasks.filter((x) => x.status !== "done").length,
    visa: t.visa_qa_sessions.length,
  };
  document.getElementById("tabBar").innerHTML = TABS.map((tab) => {
    const c = counts[tab.id];
    const badge = c !== undefined ? ` (${c})` : "";
    return `<button type="button" class="tab ${state.tab === tab.id ? "active" : ""}" data-tab="${tab.id}">${esc(tab.label)}${badge}</button>`;
  }).join("");
}

function renderUndergradDocBadges(readiness) {
  if (!readiness || typeof readiness !== "object") return "";
  const entries = UNDERGRAD_DOC_FIELDS.filter(
    (f) => readiness[f.key] !== undefined && readiness[f.key] !== ""
  );
  if (!entries.length) return "";
  const readyCount = entries.filter((f) => readiness[f.key] === "ready").length;
  return `
    <div style="margin-top:8px">
      <div class="muted" style="margin-bottom:4px"><strong>Undergrad Document Readiness (${readyCount}/${entries.length} ready):</strong></div>
      <div class="actions">
        ${entries
          .map(
            (f) =>
              `<span class="pill ${esc(readiness[f.key])}" title="${esc(f.label)}">${esc(f.key.replaceAll("_", " "))}: ${esc(readiness[f.key].replaceAll("_", " "))}</span>`
          )
          .join("")}
      </div>
    </div>
  `;
}

function renderProfileSetupCard() {
  const prof = getProfile();
  const needSetup = state.workspace?.onboarding_required ?? !prof?.onboarding_completed;
  if (!needSetup && !state.editingProfile && prof) {
    const isUndergrad = prof.application_level === "undergraduate";
    return `
      <div class="card">
        <div class="item-head">
          <div>
            <div class="actions" style="margin-bottom:4px">
              ${pill(prof.application_level)}
              <span class="pill upcoming">intake: ${esc(seasonLabel(prof.intake_season))}</span>
              ${prof.target_term ? `<span class="pill upcoming">${esc(prof.target_term)}</span>` : ""}
            </div>
            <strong>Student Setup Profile:</strong> ${esc(prof.prior_education)} &rarr; ${esc(prof.target_us_program)}
            <div class="muted">
              ${isUndergrad ? "Pathway: Undergraduate Admissions" : `Course type: ${esc(prof.course_type)}`} ·
              Route: <strong>${esc(routeLabel(prof.application_route))}</strong> ·
              Recommended: ${esc(routeLabel(prof.recommended_route))}
              ${prof.test_scores_summary ? ` · Tests: ${esc(prof.test_scores_summary)}` : ""}
            </div>
          </div>
          ${state.canCallTools ? `<button type="button" class="btn btn-ghost" data-action="profile-edit-open">Edit Setup Profile</button>` : ""}
        </div>
        ${prof.eligible_roles.length ? `<div class="actions" style="margin-top:6px"><span class="muted">${isUndergrad ? "Funding options:" : "Eligible roles:"}</span> ${prof.eligible_roles.map((r) => `<span class="pill ready">${esc(r)}</span>`).join("")}</div>` : ""}
        ${isUndergrad ? renderUndergradDocBadges(prof.undergrad_doc_readiness) : ""}
        ${prof.route_guidance ? `<div class="muted" style="margin-top:6px">${esc(prof.route_guidance)}</div>` : ""}
      </div>
    `;
  }

  const p = prof || {};
  const level = p.application_level || "graduate";
  const isUndergrad = level === "undergraduate";
  const readiness = p.undergrad_doc_readiness || {};

  return `
    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Initial Setup &amp; Route Eligibility</h2>
        ${!needSetup ? `<button type="button" class="btn btn-ghost" data-action="profile-edit-cancel">Cancel</button>` : ""}
      </div>
      <p class="muted" style="margin:0 0 8px">Choose Graduate (Master's/PhD) or Undergraduate (Bachelor's), select your intake season, and tailor your document checklist, school list, and funding/application route.</p>
      <form id="profileForm">
        <div class="form-grid">
          <select name="application_level" id="profLevelSelect">
            <option value="graduate" ${!isUndergrad ? "selected" : ""}>Graduate (Master's / PhD)</option>
            <option value="undergraduate" ${isUndergrad ? "selected" : ""}>Undergraduate (Bachelor's)</option>
          </select>
          <select name="intake_season" id="profSeasonSelect">
            ${INTAKE_SEASONS.map((s) => `<option value="${s}" ${(p.intake_season || "auto") === s ? "selected" : ""}>Intake Season: ${esc(seasonLabel(s))}</option>`).join("")}
          </select>
          <input name="prior_education" id="profPriorInput" list="mcpPriorList" value="${esc(p.prior_education || "")}" placeholder="${isUndergrad ? "High School / +2 / A-Levels / IB" : "Completed Bachelor's degree (e.g. B.Tech Food Technology, B.Sc. CS)"}" required />
          <datalist id="mcpPriorList">
            <option value="B.Tech Food Technology"></option>
            <option value="B.Sc. Food Science & Nutrition"></option>
            <option value="B.Sc. Agriculture"></option>
            <option value="B.Sc. Biotechnology"></option>
            <option value="B.Sc. Microbiology"></option>
            <option value="B.Sc. Computer Science"></option>
            <option value="B.E. / B.Tech Civil Engineering"></option>
            <option value="B.E. / B.Tech Electrical Engineering"></option>
            <option value="BBA (Business Administration)"></option>
            <option value="+2 Science (NEB / HSEB)"></option>
            <option value="A-Levels (Cambridge / Edexcel)"></option>
            <option value="IB Diploma"></option>
          </datalist>
          <input name="bachelor_major" id="profMajorInput" list="mcpMajorList" value="${esc(p.bachelor_major || "")}" placeholder="Major / stream / specialization (optional)" />
          <datalist id="mcpMajorList">
            <option value="Food Processing & Preservation"></option>
            <option value="Food Microbiology & Safety"></option>
            <option value="Food Chemistry & Analysis"></option>
            <option value="Human Nutrition & Dietetics"></option>
            <option value="Machine Learning / AI"></option>
            <option value="Data Science & Analytics"></option>
            <option value="Cybersecurity"></option>
            <option value="Finance & Quantitative Analytics"></option>
          </datalist>
          <input name="target_us_program" id="profTargetInput" list="mcpTargetList" value="${esc(p.target_us_program || "")}" placeholder="${isUndergrad ? "Target U.S. Bachelor's (e.g. B.S. Food Science)" : "Target U.S. Master's course (e.g. MS Food Science & Technology)"}" required />
          <datalist id="mcpTargetList">
            <option value="MS Food Science"></option>
            <option value="MS Food Science & Technology"></option>
            <option value="MS Nutrition & Food Science"></option>
            <option value="MS Agricultural & Biological Engineering"></option>
            <option value="MS Biotechnology"></option>
            <option value="MPH Public Health"></option>
            <option value="MS Computer Science"></option>
            <option value="MS Data Science"></option>
            <option value="MS Artificial Intelligence"></option>
            <option value="MBA"></option>
            <option value="B.S. Food Science"></option>
            <option value="B.S. Computer Science"></option>
          </datalist>
          <input name="target_term" id="profTermInput" value="${esc(p.target_term || "")}" placeholder="Target term (blank = auto next open, e.g. Fall 2027)" />
          <select name="course_type" id="profCourseTypeSelect">
            <option value="thesis_research" ${p.course_type === "thesis_research" ? "selected" : ""}>Thesis / Research track</option>
            <option value="coursework_professional" ${p.course_type === "coursework_professional" ? "selected" : ""}>Coursework / Professional track</option>
            <option value="undergrad_major" ${p.course_type === "undergrad_major" ? "selected" : ""}>Undergraduate Major (Bachelor's)</option>
            <option value="either_unsure" ${!p.course_type || p.course_type === "either_unsure" ? "selected" : ""}>Open / Unsure</option>
          </select>
          <select name="application_route" id="profRouteSelect">
            <option value="auto_recommend" ${(!p.application_route || p.application_route === "auto_recommend") && !isUndergrad ? "selected" : ""}>Auto-recommend based on eligibility</option>
            <option value="common_app_direct" ${p.application_route === "common_app_direct" || (!p.application_route && isUndergrad) ? "selected" : ""}>Common App / Direct University Portal</option>
            <option value="direct_university_rep" ${p.application_route === "direct_university_rep" ? "selected" : ""}>Direct with university representative</option>
            <option value="professor_ra_ta_ga" ${p.application_route === "professor_ra_ta_ga" ? "selected" : ""}>Through professors (RA/TA/GA)</option>
            <option value="hybrid_both" ${p.application_route === "hybrid_both" ? "selected" : ""}>Hybrid (both)</option>
          </select>
          <input name="gpa_or_percentage" value="${esc(p.gpa_or_percentage || "")}" placeholder="GPA or % (optional)" />
          <input name="test_scores_summary" value="${esc(p.test_scores_summary || "")}" placeholder="Test scores (optional: SAT/ACT/GRE/IELTS/TOEFL/Duolingo)" />
        </div>
        <input name="research_or_work_experience" value="${esc(p.research_or_work_experience || "")}" placeholder="Research / extracurricular / work experience (optional)" style="margin-bottom:8px" />

        <div id="undergradDocSection" class="sub-box" style="display:${isUndergrad ? "block" : "none"}">
          <div style="font-weight:700;font-size:12px;margin-bottom:2px">Undergraduate Document Readiness Questionnaire</div>
          <div class="muted">Select the current status of each item — these statuses sync directly into your Admissions checklist when tailoring quickstart defaults.</div>
          <div class="doc-readiness-grid">
            ${UNDERGRAD_DOC_FIELDS.map(
              (f) => `
              <div class="doc-readiness-item">
                <label for="ugdoc_${f.key}">${esc(f.label)}</label>
                <select id="ugdoc_${f.key}" name="ugdoc_${f.key}">
                  ${UNDERGRAD_DOC_STATUSES.map(
                    (st) =>
                      `<option value="${st}" ${(readiness[f.key] || "missing") === st ? "selected" : ""}>${esc(st.replaceAll("_", " "))}</option>`
                  ).join("")}
                </select>
              </div>`
            ).join("")}
          </div>
        </div>

        <label class="muted" style="display:flex;align-items:center;gap:6px;margin:8px 0">
          <input type="checkbox" name="reseed_quickstart" style="width:auto" ${needSetup ? "checked" : ""} />
          Tailor the quickstart schools, checklist documents, drafts, tasks &amp; visa Q&amp;A to this profile
        </label>
        <button type="submit" class="btn">Save Setup &amp; Compute Route</button>
      </form>
    </div>
  `;
}

function renderOverview() {
  const t = tables();
  const ov = state.workspace?.overview || {};
  const totals = ov.totals || {};
  const byPhase = ov.universities_by_phase || {};
  const cutoffSchools = t.universities.filter(
    (u) => u.priority_deadline && u.priority_deadline <= "2026-12-01"
  );
  const upcoming = t.future_tasks
    .filter((x) => x.status !== "done")
    .slice()
    .sort((a, b) => (a.due_date || "9999").localeCompare(b.due_date || "9999"))
    .slice(0, 5);
  const recent = t.activity_history
    .slice()
    .sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""))
    .slice(0, 6);

  const banner = cutoffSchools.length
    ? `<div class="banner"><strong>Priority Funding Cutoff Alert:</strong> ${cutoffSchools.map((u) => esc(u.name)).join(", ")} — confirm funding &amp; LOR deadlines early.</div>`
    : "";

  const emptyCta =
    t.universities.length === 0
      ? `<div class="card"><h2>Get Started Quickly</h2><p class="muted">Load tailored target schools, starter email drafts, Admissions &amp; F-1 Visa checklists, prioritized tasks, and mock visa Q&amp;As — or scan live intakes first.</p><div class="actions"><button type="button" class="btn" data-action="seed-quickstart">Load Quickstart Defaults</button><button type="button" class="btn btn-ghost" data-tab-jump="discover">Discover (Live Scan) →</button></div></div>`
      : "";

  return `
    ${renderProfileSetupCard()}
    ${banner}
    ${emptyCta}
    <div class="kpis">
      <div class="kpi"><div class="label">Universities</div><div class="val">${esc(totals.universities ?? t.universities.length)}</div></div>
      <div class="kpi"><div class="label">Drafts to Review</div><div class="val">${esc(totals.drafts_awaiting_approval ?? 0)}</div></div>
      <div class="kpi"><div class="label">Approved Ready</div><div class="val">${esc(totals.drafts_approved_ready ?? 0)}</div></div>
      <div class="kpi"><div class="label">Incoming Replies</div><div class="val">${esc(totals.incoming_replies ?? t.incoming_replies.length)}</div></div>
      <div class="kpi"><div class="label">Open Tasks</div><div class="val">${esc(totals.open_tasks ?? 0)}</div></div>
      <div class="kpi"><div class="label">Visa Readiness</div><div class="val">${totals.visa_avg_readiness != null ? `${esc(totals.visa_avg_readiness)}/5` : "—"}</div></div>
    </div>
    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Progress by Phase</h2>
        <button type="button" class="btn btn-ghost" data-tab-jump="discover">Scan Live Intakes &amp; Labs →</button>
      </div>
      <div class="phase-bars">
        ${PHASES.map((ph) => `<div class="phase-chip"><div class="pname">${esc(ph)}</div><div class="pcount">${esc(byPhase[ph] || 0)}</div></div>`).join("")}
      </div>
    </div>
    <div class="grid-2">
      <div class="card">
        <h2>Next Up Tasks</h2>
        ${upcoming.length ? upcoming.map((x) => `
          <div class="item-card">
            <div class="item-head"><strong>${esc(x.title)}</strong>${pill(x.priority)}</div>
            <div class="muted">Phase: ${esc(x.phase)} · Due: ${esc(x.due_date || "TBD")} · ${esc(x.status)}</div>
            ${state.canCallTools ? `<div class="row-actions"><button type="button" class="btn btn-ghost" data-action="task-done" data-id="${esc(x.id)}">Mark Done</button></div>` : ""}
          </div>
        `).join("") : `<p class="empty">No open tasks yet.</p>`}
      </div>
      <div class="card">
        <h2>Recent History</h2>
        ${recent.length ? recent.map((h) => `
          <div class="item-card">
            <div>${esc(h.summary)}</div>
            <div class="muted">${esc((h.created_at || "").replace("T", " ").slice(0, 16))} · ${esc(h.entity_type)}</div>
          </div>
        `).join("") : `<p class="empty">No activity logged yet.</p>`}
      </div>
    </div>
  `;
}

function formatDaysLabel(days, kind) {
  if (days === undefined || days === null || Number.isNaN(Number(days))) return "";
  const n = Number(days);
  if (n < 0) return `${kind}: ${Math.abs(n)}d ago`;
  if (n === 0) return `${kind}: today`;
  return `${kind}: in ${n}d`;
}

function renderDiscover() {
  const d = state.discover;
  const seasonCards = d.seasons.length
    ? `<div class="season-grid">
        ${d.seasons
          .map(
            (s) => `
          <div class="season-card">
            <div class="item-head" style="margin-bottom:4px">
              <strong>${esc(s.term || `${s.season} ${s.year}`)}</strong>
              ${pill(s.status || "upcoming")}
            </div>
            <div class="muted">Priority: <strong>${esc(s.priority_deadline || "—")}</strong>${s.days_until_priority !== undefined ? ` (${esc(formatDaysLabel(s.days_until_priority, "p"))})` : ""}</div>
            <div class="muted">Regular: <strong>${esc(s.regular_deadline || "—")}</strong>${s.days_until_regular !== undefined ? ` (${esc(formatDaysLabel(s.days_until_regular, "r"))})` : ""}</div>
            ${s.notes ? `<div class="muted" style="margin-top:4px">${esc(s.notes)}</div>` : ""}
          </div>`
          )
          .join("")}
      </div>`
    : `<p class="empty">Click "Scan Seasons" or "Scan Universities &amp; Seasons" to load upcoming Fall, Winter, Spring, and Summer deadlines from today's date.</p>`;

  const uniSource = d.sources?.universities || "";
  const uniCards = d.universities.length
    ? `<div class="discover-list">
        ${d.universities
          .map((u, idx) => {
            const href = safeUrl(u.homepage_url);
            return `
            <div class="item-card">
              <div class="item-head">
                <div>
                  <strong>${esc(u.name)}</strong>${u.state ? ` <span class="muted">(${esc(u.state)})</span>` : ""}
                  <div class="muted">
                    ${esc(u.suggested_program || "Program TBD")} · ${esc(u.suggested_term || "Term TBD")}
                    ${href ? ` · <a class="ext-link" href="${esc(href)}" target="_blank" rel="noopener noreferrer">Official site ↗</a>` : ""}
                  </div>
                </div>
                <div class="actions">
                  ${pill(u.intake_status || "upcoming")}
                  ${state.canCallTools ? `<button type="button" class="btn btn-ok" data-action="discover-add-uni" data-idx="${idx}">+ Add to My List</button>` : ""}
                </div>
              </div>
              <div class="muted">
                Priority: <strong>${esc(u.priority_deadline || "—")}</strong> · Final: <strong>${esc(u.final_deadline || "—")}</strong>
                ${u.suggested_route ? ` · Route: ${esc(routeLabel(u.suggested_route))}` : ""}
              </div>
              ${u.funding_signal ? `<div class="muted" style="margin-top:3px"><strong>Funding:</strong> ${esc(u.funding_signal)}</div>` : ""}
            </div>`;
          })
          .join("")}
      </div>`
    : d.hasScanned
      ? `<p class="empty">No universities returned for the last scan. Try a broader keyword or clear the state filter.</p>`
      : `<p class="empty">Run a live university scan above to discover matching U.S. schools and attach seasonal deadlines.</p>`;

  const profSource = d.sources?.professors || "";
  const profCards = d.professors.length
    ? `<div class="discover-list">
        ${d.professors
          .map((p, idx) => {
            const orcidHref = safeUrl(p.orcid || p.orcid_url);
            const openalexHref = safeUrl(p.openalex_url || p.author_url || p.id);
            const papers = Array.isArray(p.recent_papers)
              ? p.recent_papers
              : Array.isArray(p.top_papers)
                ? p.top_papers
                : Array.isArray(p.papers)
                  ? p.papers
                  : [];
            return `
            <div class="item-card">
              <div class="item-head">
                <div>
                  <strong>${esc(p.name || p.display_name || "Faculty Researcher")}</strong>
                  <div class="muted">
                    ${p.cited_by_count !== undefined ? `Citations: <strong>${esc(p.cited_by_count)}</strong>` : ""}
                    ${p.works_count !== undefined ? ` · Works: <strong>${esc(p.works_count)}</strong>` : ""}
                    ${orcidHref ? ` · <a class="ext-link" href="${esc(orcidHref)}" target="_blank" rel="noopener noreferrer">ORCID ↗</a>` : ""}
                    ${openalexHref ? ` · <a class="ext-link" href="${esc(openalexHref)}" target="_blank" rel="noopener noreferrer">OpenAlex ↗</a>` : ""}
                  </div>
                </div>
                <button type="button" class="btn btn-ghost" data-action="discover-draft-prof" data-idx="${idx}">Draft Email →</button>
              </div>
              ${p.outreach_hook ? `<div style="margin-top:4px;font-size:12px"><strong>Outreach hook:</strong> ${esc(p.outreach_hook)}</div>` : ""}
              ${
                papers.length
                  ? `<ul class="paper-list">${papers
                      .slice(0, 3)
                      .map((paper) => {
                        const pHref = safeUrl(paper.url || paper.doi);
                        const title = esc(paper.title || "Untitled paper");
                        const year = paper.year ? ` (${esc(paper.year)})` : "";
                        return `<li>${pHref ? `<a class="ext-link" href="${esc(pHref)}" target="_blank" rel="noopener noreferrer">${title}</a>` : title}${year}</li>`;
                      })
                      .join("")}</ul>`
                  : ""
              }
              <div class="note-box">${esc(p.email_verification_note || "Verify official .edu faculty email on the university department directory before sending.")}</div>
            </div>`;
          })
          .join("")}
      </div>`
    : d.prof_note
      ? `<div class="note-box">${esc(d.prof_note)}</div>`
      : `<p class="empty">Enter a university name and research topic to discover real faculty researchers via OpenAlex (zero fabricated email addresses).</p>`;

  return `
    <div class="card">
      <div class="item-head">
        <div>
          <h2 style="margin:0">Live Seasonal Intake Calendar</h2>
          <div class="muted">
            ${d.today ? `Today: <strong>${esc(d.today)}</strong>` : "Date-aware Fall / Winter / Spring / Summer deadlines"}
            ${d.recommended_next_term ? ` · Recommended next term: <strong>${esc(d.recommended_next_term)}</strong>` : ""}
          </div>
        </div>
        ${state.canCallTools ? `<button type="button" class="btn btn-ghost" id="btnScanSeasons">Scan Upcoming Seasons</button>` : ""}
      </div>
      ${seasonCards}
    </div>

    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Live University Scanner</h2>
        ${uniSource ? `<span class="pill upcoming">source: ${esc(uniSource)}</span>` : ""}
      </div>
      <form id="discoverUniForm">
        <div class="form-grid">
          <input name="query" value="${esc(d.query)}" placeholder="Keyword / university name (e.g. Purdue, robotics)" />
          <input name="major_or_topic" value="${esc(d.major_or_topic)}" placeholder="Major / topic (e.g. Computer Science)" />
          <select name="application_level">
            <option value="graduate" ${d.level !== "undergraduate" ? "selected" : ""}>Graduate (Master's / PhD)</option>
            <option value="undergraduate" ${d.level === "undergraduate" ? "selected" : ""}>Undergraduate (Bachelor's)</option>
          </select>
          <select name="season">
            ${INTAKE_SEASONS.map((s) => `<option value="${s}" ${d.season === s ? "selected" : ""}>Season: ${esc(seasonLabel(s))}</option>`).join("")}
          </select>
          <input name="state" value="${esc(d.state)}" placeholder="State (optional, e.g. TX, Indiana)" />
        </div>
        <div class="actions">
          <button type="submit" class="btn" data-scan-mode="all">Scan Universities &amp; Seasons</button>
          <button type="button" class="btn btn-ghost" id="btnScanUnisOnly">Universities Only</button>
        </div>
      </form>
      ${uniCards}
    </div>

    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Live Professor / Lab Scanner (OpenAlex)</h2>
        ${profSource ? `<span class="pill upcoming">source: ${esc(profSource)}</span>` : ""}
      </div>
      <div class="muted" style="margin-bottom:6px">Finds real faculty authors and recent papers. Always verify official <code>.edu</code> addresses on the department directory — no emails are fabricated.</div>
      <form id="discoverProfForm">
        <div class="form-grid">
          <input name="university_for_professors" value="${esc(d.university_for_professors)}" placeholder="University name (e.g. Purdue University)" required />
          <input name="major_or_topic" value="${esc(d.prof_topic || d.major_or_topic)}" placeholder="Research topic (e.g. machine learning, NLP)" required />
        </div>
        <button type="submit" class="btn">Scan Professors / Labs</button>
      </form>
      ${profCards}
    </div>
  `;
}

function renderUniversities() {
  const unis = tables().universities;
  const rows = unis.map((u) => {
    const idx = PHASES.indexOf(u.phase);
    const nextPhase = idx >= 0 && idx < PHASES.length - 1 ? PHASES[idx + 1] : null;
    return `
      <tr>
        <td><strong>${esc(u.name)}</strong><div class="muted">${esc(u.program)} · ${esc(u.term)}</div></td>
        <td>${pill(u.phase)}<div class="muted">${esc(u.status)}</div></td>
        <td>${esc(u.priority_deadline || "—")}<div class="muted">Final: ${esc(u.final_deadline || "—")}</div></td>
        <td>${esc(u.funding_signal || "—")}</td>
        <td>${state.canCallTools && nextPhase ? `<button type="button" class="btn btn-ghost" data-action="uni-advance" data-id="${esc(u.id)}" data-phase="${nextPhase}">→ ${nextPhase}</button>` : "—"}</td>
      </tr>
    `;
  }).join("");

  return `
    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Target Universities (${unis.length})</h2>
        <button type="button" class="btn btn-ghost" data-tab-jump="discover">+ Discover More Schools</button>
      </div>
      ${unis.length ? `<table><thead><tr><th>School &amp; Program</th><th>Phase</th><th>Deadlines</th><th>Funding</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table>` : `<p class="empty">No universities yet. Click "Load Quickstart", scan live in Discover, or add one below.</p>`}
    </div>
    ${state.canCallTools ? `
    <div class="card">
      <h2>Add / Update University</h2>
      <form id="uniForm">
        <div class="form-grid">
          <input name="name" placeholder="University name" required />
          <input name="program" placeholder="Program (e.g. MS Computer Science)" required />
          <select name="phase">${PHASES.map((p) => `<option value="${p}">${p}</option>`).join("")}</select>
          <input name="priority_deadline" placeholder="Priority deadline (YYYY-MM-DD)" />
          <input name="final_deadline" placeholder="Final deadline (YYYY-MM-DD)" />
          <input name="funding_signal" placeholder="Funding note" />
        </div>
        <button type="submit" class="btn">Save University</button>
      </form>
    </div>` : ""}
  `;
}

function renderDrafts() {
  const drafts = tables().email_drafts;
  const pf = state.draftPrefill || {};
  const cards = drafts.map((d) => {
    const isEditing = state.editingDraftId === d.id;
    if (isEditing) {
      return `
        <div class="item-card">
          <form class="draftEditForm" data-id="${esc(d.id)}">
            <div class="form-grid">
              <input name="recipient_name" value="${esc(d.recipient_name)}" required />
              <input name="subject" value="${esc(d.subject)}" required />
            </div>
            <textarea name="body" required>${esc(d.body)}</textarea>
            <input name="attachment_reminder" value="${esc(d.attachment_reminder || "")}" placeholder="Attachment reminder" style="margin-top:6px" />
            <div class="row-actions">
              <button type="submit" class="btn">Save Changes (resets approval)</button>
              <button type="button" class="btn btn-ghost" data-action="draft-cancel">Cancel</button>
            </div>
          </form>
        </div>
      `;
    }
    return `
      <div class="item-card">
        <div class="item-head">
          <div><strong>${esc(d.subject)}</strong><div class="muted">To: ${esc(d.recipient_name)} (${esc(d.recipient_role)})</div></div>
          ${pill(d.status)}
        </div>
        <pre class="draft-body">${esc(d.body)}</pre>
        ${d.attachment_reminder ? `<div class="muted">Attachment reminder: ${esc(d.attachment_reminder)}</div>` : ""}
        <div class="row-actions">
          ${state.canCallTools ? `<button type="button" class="btn btn-ghost" data-action="draft-edit-open" data-id="${esc(d.id)}">Edit</button>` : ""}
          ${state.canCallTools && d.status !== "approved" ? `<button type="button" class="btn btn-ok" data-action="draft-approve" data-id="${esc(d.id)}">Approve (Ready to Send Manually)</button>` : ""}
          <button type="button" class="btn btn-ghost" data-action="draft-copy" data-id="${esc(d.id)}">Copy Email</button>
        </div>
      </div>
    `;
  }).join("");

  return `
    <div class="banner"><strong>Human-in-the-Loop Gate:</strong> Approving a draft marks it ready only (<code>sent: false</code>). Nothing is ever emailed automatically.</div>
    <div class="card">
      <h2>Email Drafts (${drafts.length})</h2>
      ${cards || `<p class="empty">No email drafts yet.</p>`}
    </div>
    ${state.canCallTools ? `
    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">New Email Draft</h2>
        ${state.draftPrefill ? `<button type="button" class="btn btn-ghost" id="btnClearDraftPrefill">Clear Prefill</button>` : ""}
      </div>
      ${state.draftPrefill ? `<div class="note-box" style="margin-bottom:8px">Pre-filled from Discover Professor Scanner. Review carefully and verify the official <code>.edu</code> email address before sending externally.</div>` : ""}
      <form id="draftCreateForm">
        <div class="form-grid">
          <input name="recipient_name" value="${esc(pf.recipient_name || "")}" placeholder="Recipient name" required />
          <select name="recipient_role">
            <option value="professor" ${!pf.recipient_role || pf.recipient_role === "professor" ? "selected" : ""}>professor</option>
            <option value="recommender" ${pf.recipient_role === "recommender" ? "selected" : ""}>recommender</option>
            <option value="admissions" ${pf.recipient_role === "admissions" ? "selected" : ""}>admissions</option>
          </select>
          <input name="subject" value="${esc(pf.subject || "")}" placeholder="Email subject" required />
          <input name="attachment_reminder" value="${esc(pf.attachment_reminder || "")}" placeholder="Attachment reminder" />
        </div>
        <textarea name="body" placeholder="Write concise draft (120–180 words for cold outreach)..." required>${esc(pf.body || "")}</textarea>
        <div class="row-actions"><button type="submit" class="btn">Create Draft</button></div>
      </form>
    </div>` : ""}
  `;
}

function renderDocuments() {
  const docs = tables().documents;
  const uploaded = state.workspace?.uploaded_files || [];
  const fmtBytes = (b) => {
    const n = Number(b || 0);
    return n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
  };
  const filesCard = `
    <div class="card">
      <h2>Files Uploaded from Web Dashboard (${uploaded.length})</h2>
      <p class="muted" style="margin-bottom:8px">Upload or manage files in your Grad &amp; Visa web dashboard. Files with extracted text are readable directly in Gemini chat.</p>
      ${uploaded.length ? uploaded.map((f) => `
        <div class="item-card">
          <div class="item-head">
            <div><strong>${esc(f.filename)}</strong><div class="muted">${esc(fmtBytes(f.size_bytes))} · ID: ${esc(f.id)}</div></div>
            ${pill(f.has_text ? "ready" : "in_progress", f.has_text ? "Readable by Gemini" : "Stored binary")}
          </div>
        </div>
      `).join("") : `<p class="empty">No uploaded files yet.</p>`}
    </div>
  `;
  const reqPill = (lvl) => {
    const map = {
      required: ["missing", "Compulsory"],
      conditional: ["in_progress", "Conditional"],
      optional: ["neutral", "Optional"],
      not_required: ["ready", "Not needed"],
    };
    const [tone, label] = map[lvl || "required"] || ["neutral", lvl || "Required"];
    return pill(tone, label);
  };
  const unis = tables().universities;
  const renderDocRow = (d) => `
    <div class="item-card">
      <div class="item-head">
        <div>
          <strong>${esc(d.title)}</strong>
          <div style="margin-top:4px;display:flex;gap:6px;flex-wrap:wrap">${reqPill(d.requirement_level)}${d.category && d.category !== "general" ? pill("neutral", d.category) : ""}</div>
          ${d.notes ? `<div class="muted" style="margin-top:4px">${esc(d.notes)}</div>` : ""}
        </div>
        ${state.canCallTools
          ? `<select style="width:auto" data-action="doc-status" data-id="${esc(d.id)}">${DOC_STATUSES.map((s) => `<option value="${s}" ${d.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>`
          : pill(d.status)}
      </div>
    </div>
  `;
  const renderBucket = (bucket, title) => {
    const items = docs.filter((d) => d.bucket === bucket && !d.university_id);
    return `
      <div class="card">
        <h2>${esc(title)} (${items.length})</h2>
        ${items.length ? items.map(renderDocRow).join("") : `<p class="empty">No documents in this packet yet.</p>`}
      </div>
    `;
  };
  const uniSection = unis.map((u) => {
    const items = docs.filter((d) => d.university_id === u.id);
    if (!items.length) return "";
    return `
      <div class="card">
        <h2>${esc(u.name)} — Specific Requirements (${items.length})</h2>
        ${items.map(renderDocRow).join("")}
      </div>
    `;
  }).join("");

  return `
    ${filesCard}
    <div class="grid-2">
      ${renderBucket("admissions", "Shared Admissions Packet")}
      ${renderBucket("visa", "F-1 Visa Packet")}
    </div>
    ${uniSection}
    ${state.canCallTools ? `
    <div class="card">
      <h2>Add Document</h2>
      <form id="docForm">
        <div class="form-grid">
          <input name="title" placeholder="Document title" required />
          <select name="bucket"><option value="admissions">admissions</option><option value="visa">visa</option></select>
          <select name="status">${DOC_STATUSES.map((s) => `<option value="${s}">${s}</option>`).join("")}</select>
          <input name="notes" placeholder="Notes (no passport/bank numbers)" />
        </div>
        <button type="submit" class="btn">Save Document</button>
      </form>
    </div>` : ""}
  `;
}

function renderReplies() {
  const replies = tables().incoming_replies;
  return `
    <div class="card">
      <h2>Incoming Replies Triage (${replies.length})</h2>
      ${replies.length ? replies.map((r) => `
        <div class="item-card">
          <div class="item-head">
            <div><strong>${esc(r.sender_name)}</strong> <span class="muted">(${esc(r.sender_role)})</span>${r.subject ? `<div class="muted">${esc(r.subject)}</div>` : ""}</div>
            ${pill(r.sentiment)}
          </div>
          <div>${esc(r.summary)}</div>
          ${r.next_step ? `<div class="muted" style="margin-top:4px"><strong>Next step:</strong> ${esc(r.next_step)}</div>` : ""}
          <div class="row-actions"><button type="button" class="btn btn-ghost" data-tab-jump="drafts">Draft Follow-Up →</button></div>
        </div>
      `).join("") : `<p class="empty">No incoming replies logged yet.</p>`}
    </div>
    ${state.canCallTools ? `
    <div class="card">
      <h2>Log Incoming Reply</h2>
      <form id="replyForm">
        <div class="form-grid">
          <input name="sender_name" placeholder="Sender name" required />
          <select name="sender_role"><option value="professor">professor</option><option value="admissions">admissions</option><option value="recommender">recommender</option></select>
          <select name="sentiment"><option value="positive">positive</option><option value="action_required">action_required</option><option value="neutral">neutral</option><option value="negative">negative</option></select>
          <input name="subject" placeholder="Subject" />
        </div>
        <textarea name="summary" placeholder="1–2 line summary of the reply..." required></textarea>
        <input name="next_step" placeholder="Proposed next step" style="margin-top:6px" />
        <div class="row-actions"><button type="submit" class="btn">Log Reply</button></div>
      </form>
    </div>` : ""}
  `;
}

function renderTasks() {
  const all = tables().future_tasks;
  const filtered = state.taskFilter === "all"
    ? all
    : state.taskFilter === "done"
      ? all.filter((x) => x.status === "done")
      : all.filter((x) => x.status !== "done");

  return `
    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Future Tasks (${filtered.length}/${all.length})</h2>
        <div class="actions">
          ${["open", "all", "done"].map((f) => `<button type="button" class="btn ${state.taskFilter === f ? "" : "btn-ghost"}" data-task-filter="${f}">${f}</button>`).join("")}
        </div>
      </div>
      ${filtered.length ? filtered.map((x) => `
        <div class="item-card">
          <div class="item-head">
            <div><strong>${esc(x.title)}</strong><div class="muted">Phase: ${esc(x.phase)} · Due: ${esc(x.due_date || "TBD")}</div></div>
            <div class="actions">
              ${pill(x.priority)}
              ${state.canCallTools
                ? `<select style="width:auto" data-action="task-status" data-id="${esc(x.id)}">${TASK_STATUSES.map((s) => `<option value="${s}" ${x.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>`
                : pill(x.status)}
            </div>
          </div>
          ${x.notes ? `<div class="muted">${esc(x.notes)}</div>` : ""}
        </div>
      `).join("") : `<p class="empty">No tasks match this filter.</p>`}
    </div>
    ${state.canCallTools ? `
    <div class="card">
      <h2>Add Future Task</h2>
      <form id="taskForm">
        <div class="form-grid">
          <input name="title" placeholder="Task title" required />
          <select name="phase">${PHASES.map((p) => `<option value="${p}">${p}</option>`).join("")}</select>
          <input name="due_date" placeholder="Due date (YYYY-MM-DD)" />
          <select name="priority"><option value="high">high</option><option value="medium" selected>medium</option><option value="low">low</option></select>
        </div>
        <button type="submit" class="btn">Add Task</button>
      </form>
    </div>` : ""}
  `;
}

function renderVisa() {
  const sessions = tables().visa_qa_sessions;
  const q = state.drawnQuestion;
  return `
    <div class="card">
      <h2>F-1 Visa Mock Interview Drill</h2>
      <div class="actions" style="margin-bottom:8px">
        <select id="visaCategory" style="width:auto">
          <option value="program_fit">program_fit</option>
          <option value="funding">funding</option>
          <option value="home_ties">home_ties</option>
          <option value="academic_history">academic_history</option>
          <option value="general">general</option>
        </select>
        ${state.canCallTools ? `<button type="button" class="btn" id="btnDrawQuestion">Draw Mock Question</button>` : ""}
      </div>
      ${q ? `
        <div class="item-card">
          <div><strong>${esc(q.question)}</strong></div>
          <div class="muted">Category: ${esc(q.category)} · Target: ${esc(q.target_duration_seconds || "30-45")}s · Tip: ${esc(q.coaching_tip || "")}</div>
          ${state.canCallTools ? `
            <form id="visaSaveForm" style="margin-top:8px">
              <textarea name="user_answer" placeholder="Write your 30–45 second answer..." required></textarea>
              <div class="form-grid" style="margin-top:6px">
                <input name="refined_answer" placeholder="Refined phrasing (optional)" />
                <select name="readiness_score">
                  <option value="1">1 - Needs work</option>
                  <option value="2">2 - Basic</option>
                  <option value="3" selected>3 - Okay</option>
                  <option value="4">4 - Strong</option>
                  <option value="5">5 - Ready</option>
                </select>
              </div>
              <div class="row-actions">
                <button type="submit" class="btn">Save Answer</button>
                ${state.canSendMessage ? `<button type="button" class="btn btn-ghost" id="btnCoachChat">Coach Me in Chat</button>` : ""}
              </div>
            </form>
          ` : ""}
        </div>
      ` : `<p class="empty">Click "Draw Mock Question" to start a timed 30–45s drill.</p>`}
    </div>
    <div class="card">
      <h2>Saved Visa Q&amp;A Sessions (${sessions.length})</h2>
      ${sessions.length ? sessions.map((s) => `
        <div class="item-card">
          <div class="item-head"><strong>${esc(s.question)}</strong><span class="pill ready">${esc(s.readiness_score)}/5</span></div>
          <div class="muted">Category: ${esc(s.category)}</div>
          <div style="margin-top:4px">${esc(s.user_answer)}</div>
          ${s.refined_answer ? `<div class="muted" style="margin-top:4px"><strong>Refined:</strong> ${esc(s.refined_answer)}</div>` : ""}
        </div>
      `).join("") : `<p class="empty">No saved Q&amp;As yet.</p>`}
    </div>
  `;
}

function renderHistory() {
  const hist = tables().activity_history
    .slice()
    .sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
  return `
    <div class="card">
      <h2>Activity History (${hist.length})</h2>
      ${hist.length ? `<table><thead><tr><th>Timestamp</th><th>Entity</th><th>Action</th><th>Summary</th></tr></thead><tbody>${hist.map((h) => `
        <tr>
          <td class="muted">${esc((h.created_at || "").replace("T", " ").slice(0, 19))}</td>
          <td>${pill(h.entity_type)}</td>
          <td>${esc(h.action)}</td>
          <td>${esc(h.summary)}</td>
        </tr>
      `).join("")}</tbody></table>` : `<p class="empty">No activity history yet.</p>`}
    </div>
  `;
}

function render() {
  renderTabs();
  const root = document.getElementById("viewRoot");
  if (!root) return;
  if (!state.workspace) {
    root.innerHTML = `<div class="card"><p class="empty">Loading your Grad &amp; Visa workspace...</p></div>`;
    return;
  }
  const views = {
    overview: renderOverview,
    discover: renderDiscover,
    universities: renderUniversities,
    drafts: renderDrafts,
    documents: renderDocuments,
    replies: renderReplies,
    tasks: renderTasks,
    visa: renderVisa,
    history: renderHistory,
  };
  root.innerHTML = (views[state.tab] || renderOverview)();
  bindDynamicEvents();
}

function updateProfileFormForLevel(level) {
  const isUg = level === "undergraduate";
  const prior = document.getElementById("profPriorInput");
  const target = document.getElementById("profTargetInput");
  const ugSection = document.getElementById("undergradDocSection");
  const routeSel = document.getElementById("profRouteSelect");
  const courseSel = document.getElementById("profCourseTypeSelect");
  if (prior) {
    prior.placeholder = isUg
      ? "High School / +2 / A-Levels / IB"
      : "Completed Bachelor's degree (e.g. B.Sc. CS, BBA)";
  }
  if (target) {
    target.placeholder = isUg
      ? "Target U.S. Bachelor's (e.g. B.S. Computer Science)"
      : "Target U.S. Master's course (e.g. MS Data Science)";
  }
  if (ugSection) ugSection.style.display = isUg ? "block" : "none";
  if (routeSel) {
    if (isUg && routeSel.value === "auto_recommend") {
      routeSel.value = "common_app_direct";
    } else if (!isUg && routeSel.value === "common_app_direct") {
      routeSel.value = "auto_recommend";
    }
  }
  if (courseSel) {
    if (isUg && courseSel.value === "either_unsure") {
      courseSel.value = "undergrad_major";
    } else if (!isUg && courseSel.value === "undergrad_major") {
      courseSel.value = "either_unsure";
    }
  }
}

function bindDynamicEvents() {
  document.querySelectorAll("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = btn.dataset.tab;
      render();
    });
  });
  document.querySelectorAll("[data-tab-jump]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = btn.dataset.tabJump;
      render();
    });
  });
  document.querySelectorAll("[data-task-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.taskFilter = btn.dataset.taskFilter;
      render();
    });
  });

  const seedBtn = document.querySelector("[data-action='seed-quickstart']");
  if (seedBtn) seedBtn.addEventListener("click", () => handleSeedQuickstart());

  const profEditOpen = document.querySelector("[data-action='profile-edit-open']");
  if (profEditOpen) profEditOpen.addEventListener("click", () => { state.editingProfile = true; render(); });
  const profEditCancel = document.querySelector("[data-action='profile-edit-cancel']");
  if (profEditCancel) profEditCancel.addEventListener("click", () => { state.editingProfile = false; render(); });

  const profLevelSel = document.getElementById("profLevelSelect");
  if (profLevelSel) {
    profLevelSel.addEventListener("change", () => {
      updateProfileFormForLevel(profLevelSel.value);
    });
  }

  const profileForm = document.getElementById("profileForm");
  if (profileForm) profileForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(profileForm);
    const level = String(fd.get("application_level") || "graduate");
    const isUg = level === "undergraduate";
    const prior = String(fd.get("prior_education") || "").trim();
    const target = String(fd.get("target_us_program") || "").trim();
    const reseed = Boolean(fd.get("reseed_quickstart"));
    const ugDocs = {};
    if (isUg) {
      UNDERGRAD_DOC_FIELDS.forEach((f) => {
        ugDocs[f.key] = String(fd.get(`ugdoc_${f.key}`) || "missing");
      });
    }
    const res = await callGroupedTool("manage_applications", {
      profile: {
        application_level: level,
        prior_education: prior,
        bachelor_degree: prior,
        bachelor_major: String(fd.get("bachelor_major") || "").trim(),
        target_us_program: target,
        target_us_master_program: target,
        target_term: String(fd.get("target_term") || "").trim(),
        intake_season: String(fd.get("intake_season") || "auto"),
        course_type: String(fd.get("course_type") || (isUg ? "undergrad_major" : "either_unsure")),
        application_route: String(fd.get("application_route") || (isUg ? "common_app_direct" : "auto_recommend")),
        gpa_or_percentage: String(fd.get("gpa_or_percentage") || "").trim(),
        test_scores_summary: String(fd.get("test_scores_summary") || "").trim(),
        research_or_work_experience: String(fd.get("research_or_work_experience") || "").trim(),
        undergrad_doc_readiness: isUg ? ugDocs : {},
      },
      force_reset_quickstart: reseed,
    }, "Saving setup profile...");
    if (res) {
      state.editingProfile = false;
      state.discover.level = level;
      const intakeSeason = String(fd.get("intake_season") || "auto");
      state.discover.season = intakeSeason;
      if (target) state.discover.major_or_topic = target;
      showToast(`Setup profile saved (${levelLabel(level)}).`, "ok");
      render();
    }
  });

  // Discover tab handlers
  const scanSeasonsBtn = document.getElementById("btnScanSeasons");
  if (scanSeasonsBtn) {
    scanSeasonsBtn.addEventListener("click", async () => {
      const res = await callGroupedTool("discover_universities_and_faculty", {
        mode: "seasons",
        application_level: state.discover.level || "graduate",
      }, "Scanning upcoming intakes...");
      if (res) showToast("Updated seasonal intake calendar.", "ok");
    });
  }

  const discoverUniForm = document.getElementById("discoverUniForm");
  const runUniScan = async (mode) => {
    if (!discoverUniForm) return;
    const fd = new FormData(discoverUniForm);
    const query = String(fd.get("query") || "").trim();
    const major_or_topic = String(fd.get("major_or_topic") || "").trim();
    const application_level = String(fd.get("application_level") || "graduate");
    const seasonRaw = String(fd.get("season") || "auto");
    const st = String(fd.get("state") || "").trim();
    state.discover.query = query;
    state.discover.major_or_topic = major_or_topic;
    state.discover.level = application_level;
    state.discover.season = seasonRaw;
    state.discover.state = st;
    const args = {
      mode,
      application_level,
      query,
      major_or_topic,
      state: st,
      limit: 8,
    };
    if (seasonRaw && seasonRaw !== "auto") args.season = seasonRaw;
    const res = await callGroupedTool(
      "discover_universities_and_faculty",
      args,
      "Scanning U.S. universities..."
    );
    if (res) {
      showToast(`Found ${state.discover.universities.length} matching universities.`, "ok");
    }
  };
  if (discoverUniForm) {
    discoverUniForm.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      await runUniScan("all");
    });
  }
  const unisOnlyBtn = document.getElementById("btnScanUnisOnly");
  if (unisOnlyBtn) {
    unisOnlyBtn.addEventListener("click", () => runUniScan("universities"));
  }

  const discoverProfForm = document.getElementById("discoverProfForm");
  if (discoverProfForm) {
    discoverProfForm.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(discoverProfForm);
      const univ = String(fd.get("university_for_professors") || "").trim();
      const topic = String(fd.get("major_or_topic") || "").trim();
      state.discover.university_for_professors = univ;
      state.discover.prof_topic = topic;
      state.discover.prof_note = "";
      const res = await callGroupedTool(
        "discover_universities_and_faculty",
        {
          mode: "professors",
          application_level: state.discover.level || "graduate",
          university_for_professors: univ,
          major_or_topic: topic,
          limit: 6,
        },
        "Scanning faculty & labs via OpenAlex..."
      );
      if (res) {
        showToast(
          state.discover.professors.length
            ? `Found ${state.discover.professors.length} faculty researchers.`
            : "No matching authors found; check the note below.",
          state.discover.professors.length ? "ok" : "info"
        );
      }
    });
  }

  document.querySelectorAll("[data-action='discover-add-uni']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.dataset.idx);
      const u = state.discover.universities[idx];
      if (!u) return;
      const res = await callGroupedTool(
        "manage_applications",
        {
          universities: [
            {
              name: u.name,
              program: u.suggested_program || "Target Program",
              term: u.suggested_term || state.discover.recommended_next_term || "Fall 2027",
              phase: "prep",
              status: "researching",
              priority_deadline: u.priority_deadline || null,
              final_deadline: u.final_deadline || null,
              funding_signal: u.funding_signal || null,
              portal_url: u.homepage_url || null,
              notes: [u.state ? `State: ${u.state}` : "", u.ror_or_id ? `ID: ${u.ror_or_id}` : ""]
                .filter(Boolean)
                .join(" · "),
            },
          ],
        },
        `Adding ${u.name}...`
      );
      if (res) {
        state.tab = "discover";
        showToast(`Added ${u.name} to your target list.`, "ok");
        render();
      }
    });
  });

  document.querySelectorAll("[data-action='discover-draft-prof']").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.idx);
      const p = state.discover.professors[idx];
      if (!p) return;
      const profName = p.name || p.display_name || "Professor";
      const univ = p.institution || state.discover.university_for_professors || "your university";
      const topic = state.discover.prof_topic || state.discover.major_or_topic || "your research area";
      const topPaper = Array.isArray(p.recent_papers) && p.recent_papers[0] ? p.recent_papers[0] : null;
      const openingRef = topPaper?.title
        ? `I recently read your paper "${topPaper.title}"${topPaper.year ? ` (${topPaper.year})` : ""} and was very excited by your work in ${topic}.`
        : `I have been following your recent research in ${topic}.`;
      const myProf = getProfile();
      const targetProg = myProf?.target_us_program || "the graduate program";
      const targetTerm = myProf?.target_term || state.discover.recommended_next_term || "Fall 2027";
      state.draftPrefill = {
        recipient_name: profName,
        recipient_role: "professor",
        subject: `Prospective ${targetTerm} Applicant — Interest in ${topic}`,
        body: [
          `Dear Professor ${profName},`,
          "",
          `I am planning to apply to ${targetProg} at ${univ} for ${targetTerm}. ${openingRef}`,
          "",
          `My background aligns closely with this direction, and I would be grateful to know whether you plan to advise new students for ${targetTerm}. I have attached my concise CV and unofficial transcript for your reference.`,
          "",
          `Thank you for your time and consideration.`,
          "",
          `Best regards,`,
          `[Your Name]`,
        ].join("\n"),
        attachment_reminder: [
          "Attach CV + unofficial transcript (verify official .edu email first)",
          p.outreach_hook ? `Hook: ${p.outreach_hook}` : "",
        ]
          .filter(Boolean)
          .join(" | "),
      };
      state.tab = "drafts";
      showToast(`Draft pre-filled for ${profName} — review before saving/sending.`, "ok");
      render();
    });
  });

  const clearPrefillBtn = document.getElementById("btnClearDraftPrefill");
  if (clearPrefillBtn) {
    clearPrefillBtn.addEventListener("click", () => {
      state.draftPrefill = null;
      render();
    });
  }

  document.querySelectorAll("[data-action='task-done']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const task = tables().future_tasks.find((t) => t.id === btn.dataset.id);
      if (!task) return;
      const res = await callGroupedTool("manage_applications", {
        tasks: [{ id: task.id, title: task.title, phase: task.phase, due_date: task.due_date, priority: task.priority, status: "done", notes: task.notes || "" }],
      }, "Completing task...");
      if (res) showToast("Task marked done.", "ok");
    });
  });

  document.querySelectorAll("[data-action='task-status']").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const task = tables().future_tasks.find((t) => t.id === sel.dataset.id);
      if (!task) return;
      const res = await callGroupedTool("manage_applications", {
        tasks: [{ id: task.id, title: task.title, phase: task.phase, due_date: task.due_date, priority: task.priority, status: sel.value, notes: task.notes || "" }],
      }, "Updating task...");
      if (res) showToast(`Task updated to ${sel.value}.`, "ok");
    });
  });

  document.querySelectorAll("[data-action='uni-advance']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const u = tables().universities.find((x) => x.id === btn.dataset.id);
      if (!u) return;
      const res = await callGroupedTool("manage_applications", {
        universities: [{
          id: u.id, name: u.name, program: u.program, term: u.term,
          phase: btn.dataset.phase, status: u.status,
          priority_deadline: u.priority_deadline, final_deadline: u.final_deadline,
          funding_signal: u.funding_signal, portal_url: u.portal_url, notes: u.notes || "",
        }],
      }, "Updating phase...");
      if (res) showToast(`Moved ${u.name} to ${btn.dataset.phase}.`, "ok");
    });
  });

  document.querySelectorAll("[data-action='doc-status']").forEach((sel) => {
    sel.addEventListener("change", async () => {
      const d = tables().documents.find((x) => x.id === sel.dataset.id);
      if (!d) return;
      const res = await callGroupedTool("manage_applications", {
        documents: [{
          id: d.id, title: d.title, bucket: d.bucket, status: sel.value,
          university_id: d.university_id, file_ref: d.file_ref || "", notes: d.notes || "",
        }],
      }, "Updating document...");
      if (res) showToast(`${d.title} → ${sel.value}.`, "ok");
    });
  });

  document.querySelectorAll("[data-action='draft-edit-open']").forEach((btn) => {
    btn.addEventListener("click", () => { state.editingDraftId = btn.dataset.id; render(); });
  });
  document.querySelectorAll("[data-action='draft-cancel']").forEach((btn) => {
    btn.addEventListener("click", () => { state.editingDraftId = null; render(); });
  });
  document.querySelectorAll("[data-action='draft-approve']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const res = await callGroupedTool("manage_communications", {
        approve_drafts: [{ id: btn.dataset.id, reviewer_note: "Approved via interactive command center (not sent externally)." }],
      }, "Approving draft...");
      if (res) showToast("Draft marked approved & ready for manual send (sent: false).", "ok");
    });
  });
  document.querySelectorAll("[data-action='draft-copy']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const d = tables().email_drafts.find((x) => x.id === btn.dataset.id);
      if (!d) return;
      try {
        await navigator.clipboard.writeText(`Subject: ${d.subject}\n\n${d.body}`);
        showToast("Draft copied to clipboard.", "ok");
      } catch {
        showToast("Clipboard unavailable in this sandbox; select text manually.", "error");
      }
    });
  });

  document.querySelectorAll(".draftEditForm").forEach((form) => {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(form);
      const res = await callGroupedTool("manage_communications", {
        edit_drafts: [{
          id: form.dataset.id,
          recipient_name: String(fd.get("recipient_name") || ""),
          subject: String(fd.get("subject") || ""),
          body: String(fd.get("body") || ""),
          attachment_reminder: String(fd.get("attachment_reminder") || ""),
        }],
      }, "Saving draft...");
      if (res) {
        state.editingDraftId = null;
        showToast("Draft saved (approval reset for human review).", "ok");
        render();
      }
    });
  });

  const uniForm = document.getElementById("uniForm");
  if (uniForm) uniForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(uniForm);
    const res = await callGroupedTool("manage_applications", {
      universities: [{
        name: String(fd.get("name") || ""),
        program: String(fd.get("program") || ""),
        phase: String(fd.get("phase") || "prep"),
        priority_deadline: String(fd.get("priority_deadline") || "") || null,
        final_deadline: String(fd.get("final_deadline") || "") || null,
        funding_signal: String(fd.get("funding_signal") || "") || null,
      }],
    }, "Saving university...");
    if (res) showToast("University saved.", "ok");
  });

  const draftCreateForm = document.getElementById("draftCreateForm");
  if (draftCreateForm) draftCreateForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(draftCreateForm);
    const res = await callGroupedTool("manage_communications", {
      create_drafts: [{
        recipient_name: String(fd.get("recipient_name") || ""),
        recipient_role: String(fd.get("recipient_role") || "professor"),
        subject: String(fd.get("subject") || ""),
        body: String(fd.get("body") || ""),
        attachment_reminder: String(fd.get("attachment_reminder") || ""),
      }],
    }, "Creating draft...");
    if (res) {
      state.draftPrefill = null;
      showToast("Draft created (awaiting approval).", "ok");
      render();
    }
  });

  const docForm = document.getElementById("docForm");
  if (docForm) docForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(docForm);
    const res = await callGroupedTool("manage_applications", {
      documents: [{
        title: String(fd.get("title") || ""),
        bucket: String(fd.get("bucket") || "admissions"),
        status: String(fd.get("status") || "missing"),
        notes: String(fd.get("notes") || ""),
      }],
    }, "Saving document...");
    if (res) showToast("Document saved.", "ok");
  });

  const replyForm = document.getElementById("replyForm");
  if (replyForm) replyForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(replyForm);
    const res = await callGroupedTool("manage_communications", {
      log_replies: [{
        sender_name: String(fd.get("sender_name") || ""),
        sender_role: String(fd.get("sender_role") || "professor"),
        sentiment: String(fd.get("sentiment") || "neutral"),
        subject: String(fd.get("subject") || ""),
        summary: String(fd.get("summary") || ""),
        next_step: String(fd.get("next_step") || ""),
      }],
    }, "Logging reply...");
    if (res) showToast("Incoming reply logged.", "ok");
  });

  const taskForm = document.getElementById("taskForm");
  if (taskForm) taskForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(taskForm);
    const res = await callGroupedTool("manage_applications", {
      tasks: [{
        title: String(fd.get("title") || ""),
        phase: String(fd.get("phase") || "prep"),
        due_date: String(fd.get("due_date") || "") || null,
        priority: String(fd.get("priority") || "medium"),
        status: "open",
      }],
    }, "Adding task...");
    if (res) showToast("Task added.", "ok");
  });

  const drawBtn = document.getElementById("btnDrawQuestion");
  if (drawBtn) drawBtn.addEventListener("click", async () => {
    const cat = document.getElementById("visaCategory")?.value || "program_fit";
    await callGroupedTool("practice_visa_interview", {
      draw_next_question: true,
      category: cat,
    }, "Drawing question...");
  });

  const visaSaveForm = document.getElementById("visaSaveForm");
  if (visaSaveForm) visaSaveForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(visaSaveForm);
    const q = state.drawnQuestion;
    if (!q) return;
    const res = await callGroupedTool("practice_visa_interview", {
      save_answers: [{
        category: q.category,
        question: q.question,
        user_answer: String(fd.get("user_answer") || ""),
        refined_answer: String(fd.get("refined_answer") || ""),
        readiness_score: Number(fd.get("readiness_score") || 3),
      }],
      draw_next_question: false,
    }, "Saving visa answer...");
    if (res) showToast("Visa answer saved.", "ok");
  });

  const coachBtn = document.getElementById("btnCoachChat");
  if (coachBtn) coachBtn.addEventListener("click", async () => {
    const q = state.drawnQuestion;
    const ans = visaSaveForm?.querySelector("textarea[name='user_answer']")?.value || "";
    if (!q) return;
    try {
      await app.sendMessage({
        role: "user",
        content: [{ type: "text", text: `Critique my 30-45s F-1 visa answer for "${q.question}": ${ans}` }],
      });
    } catch (err) {
      showToast(`Could not send message: ${err?.message || err}`, "error");
    }
  });
}

async function handleSeedQuickstart() {
  const hasData = tables().universities.length > 0;
  const res = await callGroupedTool("manage_applications", {
    seed_quickstart: true,
    force_reset_quickstart: false,
  }, "Loading quickstart defaults...");
  if (res) {
    const seeded = res?.structuredContent?.quickstart?.seeded;
    showToast(
      seeded
        ? "Loaded tailored quickstart defaults."
        : hasData
          ? "Workspace already has data; nothing overwritten."
          : "Quickstart ready.",
      "ok"
    );
  }
}

document.getElementById("btnQuickstart").addEventListener("click", handleSeedQuickstart);
document.getElementById("btnRefresh").addEventListener("click", async () => {
  await callGroupedTool("open_copilot_dashboard", { tab: state.tab }, "Refreshing...");
});

// Register handlers BEFORE connect() so no initial notification is missed.
app.ontoolinput = ({ arguments: args }) => {
  if (args?.tab && TABS.some((t) => t.id === args.tab)) {
    state.tab = args.tab;
  }
  const sub = document.getElementById("statusSub");
  if (sub && !state.workspace) sub.textContent = "Loading workspace...";
};
app.ontoolresult = (result) => applyToolPayload(result);
app.onhostcontextchanged = (ctx) => {
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function init() {
  injectExtraStyles();
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  const caps = app.getHostCapabilities() || {};
  state.canCallTools = caps.serverTools !== undefined ? Boolean(caps.serverTools) : true;
  state.canSendMessage = Boolean(caps.message);
  if (!state.workspace && state.canCallTools) {
    await callGroupedTool("open_copilot_dashboard", { tab: state.tab }, "Hydrating dashboard...");
  } else {
    render();
  }
}

init().catch((err) => {
  const sub = document.getElementById("statusSub");
  if (sub) sub.textContent = `Host bridge error: ${err?.message || err}`;
});
