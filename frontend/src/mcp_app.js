import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

/* ================= icons & constants ================= */
const ICONS = {
  home: '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
  sliders: '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>',
  compass: '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
  landmark: '<path d="M3 21h18"/><path d="M5 21V10l7-5 7 5v11"/><path d="M9 21v-6h6v6"/>',
  mail: '<path d="M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/><polyline points="22,6 12,13 2,6"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
  tasks: '<polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
  plane: '<path d="M17.8 19.2L16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>',
  clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  refresh: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  ext: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>',
  cap: '<path d="M22 10L12 5 2 10l10 5 10-5z"/><path d="M6 12v5c3 2 9 2 12 0v-5"/>',
  book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
  flask: '<path d="M9 3h6"/><path d="M10 3v6L4 20a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1l-6-11V3"/>',
  brief: '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
  help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>',
  shuffle: '<polyline points="16 3 21 3 21 8"/><line x1="4" y1="20" x2="21" y2="3"/>',
  globe: '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  dollar: '<line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
  target: '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
  arrow: '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
  back: '<line x1="19" y1="12" x2="5" y2="12"/><polyline points="12 19 5 12 12 5"/>',
  play: '<polygon points="5 3 19 12 5 21 5 3"/>',
  square: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  search: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
  paperclip: '<path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
  award: '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
};
const ic = (n, c = "") =>
  `<svg class="ic ${c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n] || ""}</svg>`;

const NAV = [
  ["home", "Home", "home"],
  ["setup", "Preferences", "sliders"],
  ["discover", "Discover", "compass"],
  ["schools", "Schools", "landmark"],
  ["emails", "Emails", "mail"],
  ["docs", "Documents", "file"],
  ["tasks", "Tasks", "tasks"],
  ["visa", "Visa Prep", "plane"],
  ["history", "Activity", "clock"],
];
const TAB_MAP = {
  overview: "home", home: "home", setup: "setup", discover: "discover",
  universities: "schools", schools: "schools", drafts: "emails", replies: "emails", emails: "emails",
  documents: "docs", docs: "docs", tasks: "tasks", visa: "visa", history: "history",
};
const PHASES = ["prep", "outreach", "replies", "visa", "decision"];
const PHASE_LABEL = { prep: "Prep", outreach: "Outreach", replies: "Replies", visa: "Visa", decision: "Decision" };
const ROUTES = {
  auto_recommend: ["Let Copilot decide", "sparkles", "Best route for your level & track"],
  direct_university_rep: ["Direct with university", "landmark", "Admissions office or portal"],
  professor_ra_ta_ga: ["Through professors", "users", "RA / TA / GA assistantships"],
  hybrid_both: ["Hybrid", "shuffle", "Both routes in parallel"],
  common_app_direct: ["Common App / portal", "landmark", "Apply directly online"],
  direct_host_plus_sponsor: ["Direct host + J-1 sponsor", "landmark", "Saves $1,200–$2,000 in fees"],
  j1_sponsor_placement: ["Full J-1 sponsor placement", "users", "Sponsor matches host + DS-2019"],
};
const COURSE = {
  thesis_research: ["Research / Thesis", "flask", "Lab work, publications, RA roles"],
  coursework_professional: ["Coursework / Professional", "brief", "Industry-focused, no thesis"],
  either_unsure: ["Open to both", "help", "I'm not sure yet"],
  undergrad_major: ["Undergraduate major", "book", "Bachelor's degree"],
  j1_internship: ["J-1 Internship / Trainee", "brief", "Paid U.S. training placement (DS-7002)"],
};
const FUNDING_OPTIONS = [
  ["", "Select funding source…"],
  ["paid_stipend", "Paid stipend / wages"],
  ["assistantship_scholarship", "Assistantship / scholarship"],
  ["family_savings", "Family savings"],
  ["education_loan", "Education loan"],
  ["mixed", "Mixed sources"],
];
const FUNDING_LABEL = Object.fromEntries(FUNDING_OPTIONS.filter(([k]) => k));
const HOUSING_OPTIONS = [
  ["", "Select housing…"],
  ["included", "Included"],
  ["subsidized", "Subsidized"],
  ["self_paid", "Self-paid"],
];
const HOUSING_LABEL = { included: "Housing included", subsidized: "Subsidized housing", self_paid: "Self-paid housing" };
const levelLabel = (l) => (l === "internship" ? "U.S. Internship (J-1)" : l === "undergraduate" ? "Undergraduate" : "Graduate");
const fmtUsd = (n) => {
  const v = Math.round(Number(n || 0));
  return (v < 0 ? "-$" : "$") + Math.abs(v).toLocaleString("en-US");
};
const probColor = (pct) => (pct >= 75 ? "var(--ok)" : pct >= 60 ? "var(--info)" : pct >= 45 ? "var(--warn)" : "var(--bad)");
const bandTone = (b) => (b === "Strong" ? "ok" : b === "Moderate-High" ? "info" : b === "Moderate" ? "warn" : "bad");
const affordTone = (v) => {
  const s = String(v || "").toLowerCase();
  if (s.includes("self-sustaining")) return "ok";
  if (s.includes("manageable")) return "info";
  if (s.includes("tight")) return "warn";
  return "bad";
};
const tierTone = (t) => (t === "affordable" ? "ok" : t === "moderate" ? "warn" : "bad");
const toOptInt = (v) => {
  const s = String(v ?? "").trim();
  if (!s) return null;
  const n = parseInt(s, 10);
  return Number.isFinite(n) && n >= 0 ? n : null;
};
const UG_DOCS = [
  ["high_school_transcripts", "High school transcripts", "file"],
  ["board_exam_certificate", "Board / +2 certificate", "award"],
  ["english_proficiency", "English test (IELTS/TOEFL/Duolingo)", "globe"],
  ["sat_act_status", "SAT / ACT plan", "target"],
  ["personal_essay", "Personal essay", "edit"],
  ["counselor_teacher_lors", "Counselor & teacher letters", "users"],
  ["financial_support_docs", "Financial support documents", "dollar"],
  ["valid_passport", "Valid passport (6+ months)", "book"],
];
const SEG = [["missing", "Missing"], ["in_progress", "Working"], ["ready", "Ready"], ["not_applicable", "N/A"]];
const DOC_SEG = [["missing", "Missing"], ["in_progress", "Working"], ["ready", "Ready"], ["submitted", "Sent"]];
const CAT_LABEL = { academic: "Academic", english: "English", testing: "Testing", portfolio: "Portfolio", financial: "Financial", visa: "Visa", general: "General" };

const PRIOR_GROUPS = {
  graduate: [
    ["Food, Agriculture & Life Sciences", ["B.Tech Food Technology", "B.Sc. Food Science & Nutrition", "B.Sc. Agriculture", "B.Sc. Biotechnology", "B.Sc. Microbiology", "B.Sc. Biology / Life Sciences", "B.Pharm Pharmacy", "B.Sc. Nursing (BSN)"]],
    ["Computer Science & IT", ["B.Sc. Computer Science", "B.Tech / B.E. Computer Engineering", "B.Tech IT / Information Systems", "BCA / B.Sc. Software Engineering", "B.Sc. Data Science"]],
    ["Engineering & Architecture", ["B.E. / B.Tech Civil Engineering", "B.E. / B.Tech Electrical Engineering", "B.E. / B.Tech Mechanical Engineering", "B.E. / B.Tech Chemical Engineering", "B.E. / B.Tech Biomedical Engineering", "B.Arch Architecture"]],
    ["Business, Finance & Economics", ["BBA (Business Administration)", "B.Com / B.Sc. Accounting & Finance", "B.A. / B.Sc. Economics"]],
    ["Sciences, Design & Law", ["B.Sc. Chemistry", "B.Sc. Physics", "B.Sc. Mathematics / Statistics", "B.Des / BFA Design & Fine Arts", "LL.B. Law", "B.A. Humanities / Social Sciences"]],
  ],
  undergraduate: [
    ["Secondary / High School", ["+2 Science (NEB / HSEB)", "+2 Management / Commerce", "+2 Humanities", "High School Diploma (US / International)", "A-Levels (Cambridge / Edexcel)", "IB Diploma", "CBSE / ICSE 12th", "Diploma / Associate Degree"]],
  ],
  internship: [
    ["Hospitality & Tourism", ["Bachelor in Hotel Management (BHM) — Final Year", "B.Sc. Hospitality & Tourism — Final Year", "Bachelor of Culinary Arts — Final Year", "BBA Tourism & Events — Final Year"]],
    ["Other Fields (Pre-Grad / Final Year)", ["B.Tech Food Technology — Final Year", "B.Sc. Computer Science — Final Year", "B.E. / B.Tech Engineering — Final Year", "BBA / Business — Final Year", "B.Des / Design — Final Year"]],
  ],
};
const GOAL_GROUPS = {
  graduate: [
    ["Food, Agriculture & Life Sciences", ["MS Food Science", "MS Food Science & Technology", "MS Nutrition & Food Science", "MS Agricultural & Biological Engineering", "MS Biotechnology", "MS Microbiology", "MS Biology / Biomedical Sciences", "MPH Public Health", "MSN Nursing", "MS Pharmaceutical Sciences"]],
    ["Computer Science & Data", ["MS Computer Science", "MS Data Science", "MS Artificial Intelligence", "MS Software Engineering", "MS Cybersecurity", "MS Information Systems"]],
    ["Engineering", ["MS Electrical Engineering", "MS Mechanical Engineering", "MS Civil / Structural Engineering", "MS Chemical Engineering", "MS Industrial Engineering", "M.Eng. Engineering"]],
    ["Business & Management", ["MBA", "MS Business Analytics", "MS Finance", "MS Supply Chain Management", "MS Accounting"]],
    ["Design, Law & Policy", ["M.Arch Architecture", "MS UX / HCI Design", "LL.M. Law", "MPA / MPP Public Policy", "MS Economics", "M.Ed. Education"]],
  ],
  undergraduate: [
    ["Food, Health & Life Sciences", ["B.S. Food Science", "B.S. Nutrition & Dietetics", "B.S. Biology", "B.S. Biotechnology", "B.S. Nursing (BSN)", "B.S. Public Health"]],
    ["Computer Science & Engineering", ["B.S. Computer Science", "B.S. Data Science", "B.S. Electrical Engineering", "B.S. Mechanical Engineering", "B.S. Civil Engineering", "B.S. Chemical Engineering"]],
    ["Business, Design & Liberal Arts", ["B.S. Business Administration", "B.S. Finance / Accounting", "B.A. Economics", "B.Arch Architecture", "B.F.A. / B.Des Design", "B.A. Psychology", "Undecided / Exploratory"]],
  ],
  internship: [
    ["Hospitality & Hotel Management", ["Hotel Management / Hospitality J-1 Internship", "Culinary Arts & F&B J-1 Internship", "Resort Operations & Front Office Internship", "Tourism & Event Management Internship"]],
    ["Other International Internships", ["Food Science & QA/QC Internship", "Software Engineering / IT Internship", "Engineering Co-op / J-1 Internship", "Business / Marketing / Finance Internship", "Design / UX J-1 Internship"]],
  ],
};
const MAJOR_GROUPS = [
  ["Hospitality & Tourism", ["Hotel & Resort Operations", "Food & Beverage (F&B) Service", "Culinary Arts & Kitchen Management", "Front Office & Guest Relations", "Housekeeping & Revenue Management"]],
  ["Food & Life Sciences", ["Food Processing & Preservation", "Food Microbiology & Safety", "Food Chemistry & Analysis", "Dairy / Meat / Cereal Technology", "Human Nutrition & Dietetics", "Biotechnology / Genetics", "Epidemiology / Public Health"]],
  ["CS & Data", ["Machine Learning / AI", "Data Science & Analytics", "Systems & Cloud Computing", "Cybersecurity", "Software Engineering"]],
  ["Engineering & Business", ["Power / VLSI / Embedded Systems", "Robotics & Controls", "Structural / Geotechnical Engineering", "Process / Chemical Engineering", "Finance & Quantitative Analytics", "Supply Chain & Operations"]],
];
const GPA_GROUPS = [
  ["GPA / Percentage Scale", ["3.8 – 4.0 GPA (90%+ / Distinction)", "3.5 – 3.79 GPA (80% – 89% / First Division)", "3.2 – 3.49 GPA (75% – 79%)", "3.0 – 3.19 GPA (70% – 74%)", "2.7 – 2.99 GPA (65% – 69%)", "Below 2.7 GPA (< 65%)"]],
];
const flatOpts = (g) => g.flatMap(([, items]) => items);
const isInGroups = (g, v) => !v || flatOpts(g).includes(v);
const CUSTOM_SENTINEL = "__custom__";

/* ================= state ================= */
const S = {
  view: "home",
  ws: null,
  dashboardUrl: "",
  wizard: null,
  wizardDismissed: false,
  docPane: "admissions",
  draftId: null,
  question: null,
  cat: "program_fit",
  score: 4,
  timer: null,
  busy: false,
  status: "Connecting to host…",
  toast: null,
  canCallTools: true,
  canSendMessage: false,
  canOpenLinks: false,
  schoolPhase: "all",
  addSchoolOpen: false,
  disc: {
    today: "",
    recommended_next_term: "",
    seasons: [],
    unis: null,
    profs: null,
    srcU: "",
    srcP: "",
    query: "",
    major: "",
    season: "",
    state: "",
    uni: "",
    topic: "",
    noteP: "",
    busyU: false,
    busyP: false,
    init: false,
  },
};

const T = () =>
  S.ws?.tables || {
    universities: [],
    email_drafts: [],
    documents: [],
    incoming_replies: [],
    future_tasks: [],
    visa_qa_sessions: [],
    activity_history: [],
  };
const P = () => S.ws?.student_profile || null;
const filesList = () => S.ws?.uploaded_files || [];
const level = () => S.wizard?.data?.application_level || P()?.application_level || "graduate";

/* ================= helpers ================= */
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safeUrl = (u) => {
  try {
    const x = new URL(u);
    return x.protocol === "https:" || x.protocol === "http:" ? x.href : "";
  } catch {
    return "";
  }
};
const fmtSize = (b) => {
  const n = Number(b || 0);
  return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
};
const ago = (iso) => {
  if (!iso) return "";
  const d = (Date.now() - new Date(iso).getTime()) / 1000;
  if (d < 45) return "just now";
  if (d < 3600) return Math.round(d / 60) + "m ago";
  if (d < 86400) return Math.round(d / 3600) + "h ago";
  return Math.round(d / 86400) + "d ago";
};
const todayStr = () => S.disc.today || new Date().toISOString().slice(0, 10);
const daysUntil = (iso) => {
  if (!iso) return null;
  const a = Date.parse(iso + "T00:00:00Z");
  const b = Date.parse(todayStr() + "T00:00:00Z");
  return isNaN(a) ? null : Math.round((a - b) / 864e5);
};
const tone = (s) =>
  ({
    ready: "ok", submitted: "ok", done: "ok", approved: "ok", positive: "ok", open_now: "ok",
    in_progress: "warn", draft: "warn", medium: "warn", closing_soon: "warn", action_required: "warn", priority_cutoff_alert: "warn",
    missing: "bad", blocked: "bad", negative: "bad", high: "bad", closed: "bad",
  }[s] || "info");
const pill = (s, label) => `<span class="pill ${tone(s)}">${esc(label || String(s || "").replace(/_/g, " "))}</span>`;
const reqPill = (l) =>
  ({
    required: '<span class="pill bad">Compulsory</span>',
    conditional: '<span class="pill warn">Conditional</span>',
    optional: '<span class="pill info">Optional</span>',
    not_required: '<span class="pill">Not needed</span>',
  }[l || "required"] || pill(l || "required"));
const daysBadge = (d) =>
  d === null ? "" : `<div class="days ${d < 0 || d <= 14 ? "bad" : d <= 45 ? "warn" : ""}">${d < 0 ? Math.abs(d) : d}<small>${d < 0 ? "ago" : "left"}</small></div>`;
const profileTarget = (p) => p?.target_us_program || p?.target_us_master_program || "";
const profilePrior = (p) => p?.prior_education || p?.bachelor_degree || "";
const docsReady = () => {
  const d = T().documents.filter((x) => x.bucket === "admissions" && !x.university_id && (x.requirement_level || "required") === "required");
  return d.length ? Math.round((100 * d.filter((x) => x.status === "ready" || x.status === "submitted").length) / d.length) : 0;
};
const ring = (pct, size = 92, color = "#fff", track = "rgba(255,255,255,.25)") => {
  const r = size / 2 - 8;
  const c = 2 * Math.PI * r;
  return `<svg width="${size}" height="${size}"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${track}" stroke-width="8"/><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${color}" stroke-width="8" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - pct / 100)}"/></svg>`;
};
const ROUTE_READABLE = { common_app_direct: "Common App / portal", professor_ra_ta_ga: "Professor RA/TA/GA", direct_university_rep: "Direct with university", hybrid_both: "Hybrid", direct_host_plus_sponsor: "Direct host + J-1 sponsor", j1_sponsor_placement: "Full J-1 sponsor placement" };
const formatActivity = (s) =>
  String(s || "")
    .replace(/route=([a-z_]+)/g, (_, r) => ROUTE_READABLE[r] || r.replace(/_/g, " "))
    .replace(/\[admissions\]\s*->\s*([a-z_]+)/gi, (_, st) => `(Admissions → ${st.replace(/_/g, " ")})`)
    .replace(/\[visa\]\s*->\s*([a-z_]+)/gi, (_, st) => `(Visa → ${st.replace(/_/g, " ")})`)
    .replace(/\(([a-z_]+),\s*priority=([a-z_]+)\)/gi, (_, st, pr) => `(${st.replace(/_/g, " ")} · ${pr} priority)`)
    .replace(/\(score=(\d+\/5)\)/gi, "($1 readiness)");

let toastTimer = null;
function showToast(msg, kind = "") {
  S.toast = { msg, kind };
  render();
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    S.toast = null;
    render();
  }, 3200);
}
async function copyText(t) {
  try {
    await navigator.clipboard.writeText(t);
    showToast("Copied to clipboard", "ok");
  } catch {
    showToast("Copy blocked here — select text manually", "error");
  }
}

/* ================= MCP Apps SDK ================= */
const app = new App({ name: "Grad & Visa Copilot", version: "0.8.0" }, {});

function applyHostContext(ctx) {
  if (!ctx) return;
  if (ctx.theme) {
    applyDocumentTheme(ctx.theme);
    document.documentElement.dataset.theme = ctx.theme === "dark" ? "dark" : "light";
  }
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
}

function hydrateFromStructured(sc) {
  if (!sc || typeof sc !== "object") return;
  if (sc.dashboard_url) S.dashboardUrl = String(sc.dashboard_url).replace(/\/+$/, "");
  if (sc.workspace) S.ws = sc.workspace;
  if (sc.ui_tab && TAB_MAP[sc.ui_tab]) S.view = TAB_MAP[sc.ui_tab];
  if (sc.next_question) S.question = sc.next_question;
  if (sc.today) S.disc.today = sc.today;
  if (sc.recommended_next_term) S.disc.recommended_next_term = sc.recommended_next_term;
  if (Array.isArray(sc.seasons)) S.disc.seasons = sc.seasons;
  if ((sc.sources && "universities" in sc.sources) || (Array.isArray(sc.universities_found) && sc.universities_found.length > 0)) {
    S.disc.unis = Array.isArray(sc.universities_found) ? sc.universities_found : [];
    S.disc.srcU = sc.sources?.universities || "";
  }
  if ((sc.sources && "professors" in sc.sources) || (Array.isArray(sc.professors_found) && sc.professors_found.length > 0)) {
    S.disc.profs = Array.isArray(sc.professors_found) ? sc.professors_found : [];
    S.disc.srcP = sc.sources?.professors || "";
    S.disc.noteP = sc.sources?.professors_note || "";
  }
  if (S.ws?.onboarding_required && !S.wizardDismissed && !S.wizard && S.view === "home") {
    S.view = "setup";
    startWizard(0);
  }
}

app.ontoolinput = () => {
  S.busy = true;
  S.status = "Loading workspace…";
  render();
};
app.ontoolresult = (result) => {
  S.busy = false;
  if (result?.isError) {
    const errText = result?.content?.[0]?.text || "Tool call failed.";
    S.status = "Error";
    showToast(errText, "error");
    return;
  }
  hydrateFromStructured(result?.structuredContent);
  S.status = "Synced with server";
  render();
};
app.ontoolcancelled = () => {
  S.busy = false;
  S.status = "Cancelled";
  render();
};
app.onhostcontextchanged = (ctx) => {
  applyHostContext(ctx);
};

async function callTool(name, args = {}, okMsg = "") {
  if (!S.canCallTools) {
    showToast("Host does not allow direct tool calls from this view.", "error");
    return null;
  }
  S.busy = true;
  S.status = "Saving…";
  render();
  try {
    const res = await app.callServerTool({ name, arguments: args });
    if (res?.isError) {
      throw new Error(res?.content?.[0]?.text || "Action failed.");
    }
    const sc = res?.structuredContent;
    hydrateFromStructured(sc);
    S.status = "Synced with server";
    if (okMsg) showToast(okMsg, "ok");
    return sc;
  } catch (err) {
    S.status = "Ready";
    showToast(err?.message || String(err), "error");
    return null;
  } finally {
    S.busy = false;
    render();
  }
}

async function openExternal(url) {
  const safe = safeUrl(url);
  if (!safe) return;
  if (S.canOpenLinks) {
    try {
      await app.openLink({ url: safe });
      return;
    } catch {
      /* fallback */
    }
  }
  window.open(safe, "_blank", "noopener,noreferrer");
}

async function sendToChat(text) {
  if (S.canSendMessage) {
    try {
      await app.sendMessage({ role: "user", content: [{ type: "text", text }] });
      showToast("Sent to chat", "ok");
      return;
    } catch {
      /* fallback */
    }
  }
  await copyText(text);
}

/* ================= wizard ================= */
const WSTEPS = ["Level", "Background", "Plan", "Readiness", "Review"];
function syncWizardCustomFlags(d, customObj) {
  const lvl = d.application_level || "graduate";
  customObj.prior_education = !!d.prior_education && !isInGroups(PRIOR_GROUPS[lvl] || PRIOR_GROUPS.graduate, d.prior_education);
  customObj.target_us_program = !!d.target_us_program && !isInGroups(GOAL_GROUPS[lvl] || GOAL_GROUPS.graduate, d.target_us_program);
  customObj.bachelor_major = !!d.bachelor_major && !isInGroups(MAJOR_GROUPS, d.bachelor_major);
  customObj.gpa_or_percentage = !!d.gpa_or_percentage && !isInGroups(GPA_GROUPS, d.gpa_or_percentage);
}
function startWizard(step = 0) {
  const p = P() || {};
  const lvl = p.application_level || "graduate";
  const ug = {};
  UG_DOCS.forEach(([k]) => {
    ug[k] = p.undergrad_doc_readiness?.[k] || "missing";
  });
  const data = {
    application_level: lvl,
    prior_education: profilePrior(p),
    bachelor_major: p.bachelor_major || "",
    target_us_program: profileTarget(p),
    gpa_or_percentage: p.gpa_or_percentage || "",
    test_scores_summary: p.test_scores_summary || "",
    research_or_work_experience: p.research_or_work_experience || "",
    intake_season: p.intake_season || "auto",
    course_type: p.course_type || (lvl === "undergraduate" ? "undergrad_major" : lvl === "internship" ? "j1_internship" : "either_unsure"),
    application_route: p.application_route || "auto_recommend",
    undergrad_doc_readiness: ug,
    funding_source: p.funding_source || "",
    annual_budget_usd: p.annual_budget_usd ?? "",
    expected_stipend_monthly_usd: p.expected_stipend_monthly_usd ?? "",
    internship_duration_months: p.internship_duration_months ?? (lvl === "internship" ? 12 : ""),
    housing_provided: p.housing_provided || "",
    home_ties_summary: p.home_ties_summary || "",
    tailor: T().universities.length === 0,
  };
  const custom = {};
  syncWizardCustomFlags(data, custom);
  S.wizard = { step, saved: null, data, custom };
}
const dropdownField = (field, groups, curVal, { blankLabel, customPlaceholder }) => {
  const isCustom = !!S.wizard?.custom?.[field];
  const selVal = isCustom ? CUSTOM_SENTINEL : curVal || "";
  const opts = groups
    .map(([label, items]) => `<optgroup label="${esc(label)}">${items.map((item) => `<option value="${esc(item)}" ${selVal === item ? "selected" : ""}>${esc(item)}</option>`).join("")}</optgroup>`)
    .join("");
  return `<select data-bind-select="${field}" aria-label="${esc(blankLabel)}"><option value="">${esc(blankLabel)}</option>${opts}<option value="${CUSTOM_SENTINEL}" ${isCustom ? "selected" : ""}>Other (type my own)…</option></select>${isCustom ? `<input data-bind="${field}" value="${esc(curVal)}" placeholder="${esc(customPlaceholder)}" style="margin-top:6px" />` : ""}`;
};
const choice = (k, v, icon, title, sub, sel) =>
  `<button type="button" class="choice ${sel ? "sel" : ""}" data-a="wiz-pick" data-k="${k}" data-val="${v}"><span class="ico">${ic(icon, "sm")}</span><span class="t">${esc(title)}</span><span class="s">${esc(sub)}</span></button>`;

function wizardView() {
  const w = S.wizard;
  const d = w.data;
  const ug = d.application_level === "undergraduate";
  const intern = d.application_level === "internship";
  if (w.step === 5) {
    const p = w.saved || P() || {};
    return `<div class="card" style="text-align:center;padding:24px">
      <div class="ico" style="width:48px;height:48px;margin:0 auto 10px;background:var(--ok-soft);color:var(--ok)">${ic("check", "lg")}</div>
      <h2 style="font-size:18px">Preferences saved &amp; synced!</h2>
      <p class="muted" style="margin:6px 0 12px">Your tailored checklist and deadlines are ready inside chat and on the web dashboard.</p>
      <div class="chips" style="justify-content:center;margin-bottom:14px">${pill("info", levelLabel(p.application_level))}${pill("info", profileTarget(p))}${pill("info", p.target_term)}${pill("ok", (ROUTES[p.application_route] || [p.application_route])[0])}</div>
      <div class="row" style="justify-content:center"><button type="button" class="btn" data-a="wiz-done" data-v="home">Open dashboard</button><button type="button" class="btn ghost" data-a="wiz-done" data-v="docs">View tailored docs</button></div>
    </div>`;
  }
  const prog = `<div class="prog">${WSTEPS.map((s, i) => `<div class="pstep ${i === w.step ? "now" : i < w.step ? "done" : ""}"><i>${i < w.step ? ic("check", "sm") : i + 1}</i>${s}</div>`).join("")}</div>`;
  let body = "";
  if (w.step === 0) {
    body = `<h2>What are you applying for?</h2><p class="muted small" style="margin:3px 0 12px">Tailors deadlines, documents, visa readiness, and outreach strategy.</p>
      <div class="choices">${choice("application_level", "undergraduate", "book", "Undergraduate", "Bachelor's degree in the USA", ug)}${choice("application_level", "graduate", "cap", "Graduate", "Master's or PhD in the USA", !ug && !intern)}${choice("application_level", "internship", "brief", "U.S. Internship (J-1)", "Hotel mgmt or any field", intern)}</div>`;
  }
  if (w.step === 1) {
    body = `<h2>Your background &amp; goal</h2><p class="muted small" style="margin:3px 0 10px">Select from the dropdowns — or choose Other to enter your own.</p>
      <div class="sec"><div class="lab">${ug ? "Education so far" : intern ? "Current degree / pre-grad status" : "Bachelor's degree completed"}</div>${dropdownField("prior_education", PRIOR_GROUPS[d.application_level] || PRIOR_GROUPS.graduate, d.prior_education, { blankLabel: ug ? "Select education level…" : intern ? "Select degree / final year…" : "Select bachelor's degree…", customPlaceholder: ug ? "e.g. +2 Science" : intern ? "e.g. BHM — Final Year" : "e.g. B.Tech Food Technology" })}</div>
      <div class="sec"><div class="lab">${ug ? "Bachelor's program in the USA" : intern ? "Target U.S. internship track" : "Master's program in the USA"}</div>${dropdownField("target_us_program", GOAL_GROUPS[d.application_level] || GOAL_GROUPS.graduate, d.target_us_program, { blankLabel: ug ? "Select target bachelor's…" : intern ? "Select internship field…" : "Select target master's…", customPlaceholder: ug ? "e.g. B.S. Food Science" : intern ? "e.g. Hotel Management J-1" : "e.g. MS Food Science & Technology" })}</div>
      <div class="fgrid sec">${ug ? "" : `<label class="f">${intern ? "Specialization (optional)" : "Major / specialization (optional)"}${dropdownField("bachelor_major", MAJOR_GROUPS, d.bachelor_major, { blankLabel: "Select specialization…", customPlaceholder: intern ? "e.g. Hotel & Resort Operations" : "e.g. Food Processing" })}</label>`}<label class="f">GPA or percentage (optional)${dropdownField("gpa_or_percentage", GPA_GROUPS, d.gpa_or_percentage, { blankLabel: "Select GPA / % range…", customPlaceholder: "e.g. 3.6/4.0 or 82%" })}</label></div>`;
  }
  if (w.step === 2) {
    const seasons = ["auto", "fall", "spring", "summer", "winter"]
      .map((s) => `<button type="button" class="choice ${d.intake_season === s ? "sel" : ""}" data-a="wiz-pick" data-k="intake_season" data-val="${s}"><span class="t" style="text-transform:capitalize">${s === "auto" ? "Auto" : s}</span><span class="s">${s === "auto" ? "Recommended next open" : "Target " + s + " intake"}</span></button>`)
      .join("");
    const routeKeys = ug ? ["auto_recommend", "common_app_direct"] : intern ? ["auto_recommend", "direct_host_plus_sponsor", "j1_sponsor_placement"] : ["auto_recommend", "direct_university_rep", "professor_ra_ta_ga", "hybrid_both"];
    const routes = routeKeys.map((r) => choice("application_route", r, ROUTES[r][1], ROUTES[r][0], ROUTES[r][2], d.application_route === r)).join("");
    body = `<h2>When &amp; how will you apply?</h2>
      <div class="sec"><div class="lab">${intern ? "Target start window" : "Intake season"}</div><div class="choices">${seasons}</div></div>
      ${ug || intern ? "" : `<div class="sec"><div class="lab">Program type</div><div class="choices">${["thesis_research", "coursework_professional", "either_unsure"].map((c) => choice("course_type", c, COURSE[c][1], COURSE[c][0], COURSE[c][2], d.course_type === c)).join("")}</div></div>`}
      <div class="sec"><div class="lab">Application route</div><div class="choices">${routes}</div></div>`;
  }
  if (w.step === 3) {
    const fin = `<div class="sec" style="padding-top:12px;border-top:1px solid var(--border)"><div class="lab">Financials &amp; Home Ties</div>
      <div class="fgrid">
        <label class="f">Funding source<select data-bind-val="funding_source">${FUNDING_OPTIONS.map(([v, l]) => `<option value="${esc(v)}" ${d.funding_source === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
        <label class="f">${intern ? "Upfront budget (USD)" : "Annual budget (USD)"}<input type="number" min="0" data-bind="annual_budget_usd" value="${esc(d.annual_budget_usd)}" placeholder="${intern ? "4500" : "30000"}" /></label>
        ${intern ? `<label class="f">Monthly stipend (USD)<input type="number" min="0" data-bind="expected_stipend_monthly_usd" value="${esc(d.expected_stipend_monthly_usd)}" placeholder="2800" /></label>
        <label class="f">Duration (months)<input type="number" min="1" max="24" data-bind="internship_duration_months" value="${esc(d.internship_duration_months || 12)}" /></label>
        <label class="f">Housing<select data-bind-val="housing_provided">${HOUSING_OPTIONS.map(([v, l]) => `<option value="${esc(v)}" ${d.housing_provided === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>` : ""}
      </div>
      <label class="f sec">Home-country ties<textarea data-bind="home_ties_summary" style="min-height:66px" placeholder="${intern ? "Returning to complete final year of BHM degree…" : "Family ties, return career plans…"}">${esc(d.home_ties_summary)}</textarea></label></div>`;
    body = ug
      ? `<h2>Document readiness &amp; financials</h2><div class="tiles mt">${UG_DOCS.map(([k, label, icon]) => `<div class="tile"><div class="tile-head"><span class="ico" style="width:26px;height:26px">${ic(icon, "sm")}</span><strong style="font-size:12px">${esc(label)}</strong></div><div class="seg">${SEG.map(([v, l]) => `<button type="button" class="${d.undergrad_doc_readiness[k] === v ? "on " + v : ""}" data-a="wiz-ug" data-k="${k}" data-val="${v}">${l}</button>`).join("")}</div></div>`).join("")}</div>
         <label class="f sec">Test scores so far (optional)<input data-bind="test_scores_summary" value="${esc(d.test_scores_summary)}" placeholder="e.g. SAT 1380, IELTS 7.0" /></label>${fin}`
      : `<h2>${intern ? "Experience &amp; financials" : "Experience, tests &amp; financials"}</h2>
         <label class="f sec">${intern ? "Practical experience (optional)" : "Research or work experience (optional)"}<textarea data-bind="research_or_work_experience" style="min-height:74px" placeholder="${intern ? "e.g. Hotel front office training, F&B service" : "e.g. Food lab internship, ML research lab"}">${esc(d.research_or_work_experience)}</textarea></label>
         <label class="f sec">${intern ? "English / test scores (optional)" : "Test scores (optional)"}<input data-bind="test_scores_summary" value="${esc(d.test_scores_summary)}" placeholder="${intern ? "e.g. IELTS 7.0" : "e.g. GRE 320, IELTS 7.5"}" /></label>${fin}`;
  }
  if (w.step === 4) {
    body = `<h2>Review &amp; save</h2>
      <div class="sumgrid mt">${[
        ["Level", levelLabel(d.application_level), intern ? "brief" : "cap", 0],
        ["Background", d.prior_education || "—", "book", 1],
        ["Goal", d.target_us_program || "—", "target", 1],
        ["Intake", d.intake_season === "auto" ? "Auto" : d.intake_season[0].toUpperCase() + d.intake_season.slice(1), "clock", 2],
        ["Route", (ROUTES[d.application_route] || [d.application_route])[0], "users", 2],
        ug ? ["Docs ready", Object.values(d.undergrad_doc_readiness).filter((v) => v === "ready").length + " / 8", "file", 3] : intern ? ["Budget / stipend", (d.annual_budget_usd !== "" ? fmtUsd(d.annual_budget_usd) : "—") + " · " + (d.expected_stipend_monthly_usd !== "" ? fmtUsd(d.expected_stipend_monthly_usd) + "/mo" : "—"), "dollar", 3] : ["Program type", (COURSE[d.course_type] || [d.course_type])[0], "flask", 2],
      ].map(([k, v, i, st]) => `<div class="sumtile"><div class="k">${ic(i, "sm")} ${k}</div><div class="v">${esc(v)}</div><button type="button" class="btn ghost sm ed" data-a="wiz-go" data-step="${st}">${ic("edit", "sm")}</button></div>`).join("")}</div>
      <label class="item mt" style="cursor:pointer"><input type="checkbox" data-bind-check="tailor" ${d.tailor ? "checked" : ""} style="width:18px;height:18px"/><span class="grow"><span class="t">Build my tailored starter plan</span><span class="s" style="display:block">${T().universities.length ? "Replaces current list, drafts, docs & tasks." : intern ? "Hosts & J-1 sponsors, DS-7002/NOC docs, drafts & tasks." : "9 schools, subject + per-university docs, drafts & tasks."}</span></span></label>`;
  }
  const last = w.step === 4;
  return `<div class="card">${prog}${body}<div class="wiz-foot">${w.step === 0 ? (P() ? `<button type="button" class="btn ghost" data-a="wiz-cancel">Cancel</button>` : "<span></span>") : `<button type="button" class="btn ghost" data-a="wiz-back">${ic("back", "sm")} Back</button>`}
    <button type="button" class="btn" data-a="${last ? "wiz-save" : "wiz-next"}" ${S.busy ? "disabled" : ""}>${last ? ic("check", "sm") + " Save preferences" : "Continue " + ic("arrow", "sm")}</button></div></div>`;
}

/* ================= views ================= */
const promptList = () => {
  const first = T().universities[0]?.name || "Purdue University";
  const topic = profileTarget(P()) || "machine learning";
  const lvl = P()?.application_level;
  if (lvl === "internship") {
    return ["Compare upfront fees for Marriott vs HRC International", "How can I make my hotel internship affordable?", "Check my J-1 DS-7002 & Enrollment/NOC checklist", "Start a J-1 visa mock interview"];
  }
  if (lvl === "undergraduate") {
    return ["Check my upcoming undergraduate deadlines", "Review my uploaded documents", `Draft an inquiry to ${first} admissions`, "Start an F-1 mock interview"];
  }
  return [`Find professors at ${first} working on ${topic}`, "Review my uploaded CV or SOP", `Draft an email to a professor at ${first}`, "Start an F-1 mock interview"];
};

function visaMiniCard(detailed = false) {
  const vp = S.ws?.visa_probability;
  if (!vp) return "";
  const pct = Number(vp.probability_pct ?? 0);
  const col = probColor(pct);
  const r = 21;
  const c = 2 * Math.PI * r;
  const fb = vp.financial_breakdown || {};
  const verdict = fb.affordability_verdict || "";
  const isInternFin = fb.mode === "internship";
  const net = Number(fb.net_outcome_usd ?? 0);
  const finHtml = detailed ? `<div class="fin-mini">
    ${isInternFin
      ? `<div class="fin-tile"><div class="k">Upfront</div><div class="v">${fmtUsd(fb.upfront_cost_usd)}</div></div>
         <div class="fin-tile"><div class="k">Stipend/mo</div><div class="v ok">${fmtUsd(fb.monthly_stipend_usd)}</div></div>
         <div class="fin-tile"><div class="k">Living/mo</div><div class="v">${fmtUsd(fb.monthly_living_usd)}</div></div>
         <div class="fin-tile"><div class="k">Net (${esc(fb.duration_months || 12)}m)</div><div class="v ${net >= 0 ? "ok" : "bad"}">${net >= 0 ? "+" : ""}${fmtUsd(net)}</div></div>`
      : `<div class="fin-tile"><div class="k">Annual cost</div><div class="v">${fmtUsd(fb.annual_cost_estimate_usd)}</div></div>
         <div class="fin-tile"><div class="k">Budget</div><div class="v ok">${fmtUsd(fb.available_budget_usd)}</div></div>`}
  </div>` : "";
  const barsHtml = detailed ? `<div class="vp-bars">${(vp.factors || []).map((f) => {
    const max = Math.max(1, Number(f.max_score || 1));
    const sc = Number(f.score || 0);
    return `<div class="vp-frow"><div class="vp-fhead"><b>${esc(f.label)}</b><span class="muted">${sc}/${max}</span></div><div class="vp-fbar"><i class="${esc(f.status || "warn")}" style="width:${Math.min(100, Math.round((100 * sc) / max))}%"></i></div></div>`;
  }).join("")}</div>` : "";
  return `<div class="card vp-mini" style="border-left-color:${col};margin-bottom:12px">
    <div class="vp-ring"><svg width="54" height="54"><circle cx="27" cy="27" r="${r}" fill="none" stroke="var(--surface2)" stroke-width="6"/><circle cx="27" cy="27" r="${r}" fill="none" stroke="${col}" stroke-width="6" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - pct / 100)}"/></svg><div class="num" style="color:${col}">${pct}%</div></div>
    <div style="flex:1;min-width:170px">
      <div class="row" style="gap:6px"><strong style="font-size:13px">Visa Approval Probability</strong><span class="pill brand">${esc(vp.visa_type || "F-1")}</span><span class="pill ${bandTone(vp.band)}">${esc(vp.band || "")}</span></div>
      ${detailed ? `<div class="small muted" style="margin-top:3px">${esc(vp.disclaimer || "")}</div>` : ""}
      ${finHtml}${barsHtml}
    </div>
    ${!detailed ? `<button type="button" class="btn sm" data-a="nav" data-v="visa">Details ${ic("arrow", "sm")}</button>` : ""}
  </div>`;
}

function heroMetaChips(p) {
  const chip = (k, v) => `<span class="pill"><span style="opacity:.75;font-weight:500">${esc(k)}:</span> ${esc(v)}</span>`;
  const out = [
    chip("Level", levelLabel(p?.application_level)),
    chip("Route", (ROUTES[p?.application_route] || [p?.application_route || "—"])[0]),
  ];
  if (p?.application_level === "internship") {
    if (p?.expected_stipend_monthly_usd) out.push(chip("Stipend", `${fmtUsd(p.expected_stipend_monthly_usd)}/mo`));
  } else if ((p?.eligible_roles || []).length) {
    const abbr = { "Research Assistant": "RA", "Teaching Assistant": "TA", "Graduate Assistant": "GA" };
    const seen = new Set();
    const roles = [];
    for (const raw of p.eligible_roles) {
      const cleaned = String(raw || "").replace(/\s*\(.*/, "").trim();
      if (!cleaned) continue;
      const short = abbr[cleaned] || cleaned;
      if (!seen.has(short)) { seen.add(short); roles.push(short); }
      if (roles.length >= 3) break;
    }
    if (roles.length) out.push(chip("Eligible", roles.join(" / ")));
  }
  return out.join("");
}

function homeView() {
  const p = P();
  const t = T();
  const tot = S.ws?.overview?.totals || {};
  if (S.ws?.onboarding_required) {
    return `<div class="card hero"><div><h2>Welcome to Grad &amp; Visa Copilot</h2><p>Answer a few quick dropdown questions to build your tailored schools or internship hosts, per-host documents, and email drafts right here in chat.</p>
      <div class="row" style="margin-top:12px"><button type="button" class="btn" data-a="wiz-start">${ic("sliders", "sm")} Start setup · 2 min</button></div></div></div>`;
  }
  const pct = docsReady();
  const intern = p?.application_level === "internship";
  const vp = S.ws?.visa_probability;
  const upc = t.universities.filter((u) => u.priority_deadline).map((u) => ({ u, d: daysUntil(u.priority_deadline) })).filter((x) => x.d !== null && x.d >= -3).sort((a, b) => a.d - b.d).slice(0, 4);
  const tasks = t.future_tasks.filter((x) => x.status !== "done").sort((a, b) => (a.due_date || "9").localeCompare(b.due_date || "9")).slice(0, 4);
  const review = t.email_drafts.filter((d) => d.status === "draft").slice(0, 3);
  return `<div class="card hero">
    <div><h2>Your ${esc(p?.target_term || "")} plan</h2><p>${esc(profilePrior(p))} → <b>${esc(profileTarget(p))}</b></p>
      <div class="chips" style="margin-top:9px">${heroMetaChips(p)}</div>
      <div class="row" style="margin-top:11px"><button type="button" class="btn" data-a="nav" data-v="discover">${ic("compass", "sm")} ${intern ? "Hosts & Sponsors" : "Discover"}</button><button type="button" class="btn ghost" data-a="nav" data-v="docs">${ic("file", "sm")} Documents</button><button type="button" class="btn ghost" data-a="nav" data-v="setup">${ic("sliders", "sm")} Preferences</button></div></div>
    <div class="ring">${ring(pct)}<div class="num"><div>${pct}%<small>${intern ? "packet" : "admissions"}</small></div></div></div></div>
  <div class="kpis">
    <div class="card kpi" data-a="nav" data-v="schools"><span class="badge">${ic("landmark")}</span><div><div class="v">${t.universities.length}</div><div class="l">${intern ? "Hosts" : "Schools"}</div></div></div>
    <div class="card kpi warn" data-a="nav" data-v="emails"><span class="badge">${ic("mail")}</span><div><div class="v">${tot.drafts_awaiting_approval ?? 0}</div><div class="l">To review</div></div></div>
    <div class="card kpi ok" data-a="nav" data-v="docs"><span class="badge">${ic("file")}</span><div><div class="v">${t.documents.filter((d) => d.status === "ready" || d.status === "submitted").length}/${t.documents.length}</div><div class="l">All docs</div></div></div>
    <div class="card kpi info" data-a="nav" data-v="tasks"><span class="badge">${ic("tasks")}</span><div><div class="v">${tot.open_tasks ?? 0}</div><div class="l">Open tasks</div></div></div>
    <div class="card kpi" data-a="nav" data-v="visa"><span class="badge">${ic("plane")}</span><div><div class="v">${vp ? vp.probability_pct + "%" : (tot.visa_avg_readiness ? tot.visa_avg_readiness + "/5" : "—")}</div><div class="l">${vp ? "Visa chance" : "Visa ready"}</div></div></div>
  </div>
  ${visaMiniCard(false)}
  <div class="grid g2">
    <div class="card"><div class="card-h">${ic("clock")}<h2>Upcoming deadlines</h2></div>${upc.map(({ u, d }) => `<div class="item"><div class="grow"><div class="t">${esc(u.name)}</div><div class="s">Priority ${esc(u.priority_deadline)}</div></div>${daysBadge(d)}</div>`).join("") || `<div class="empty">No upcoming deadlines</div>`}</div>
    <div class="card"><div class="card-h">${ic("tasks")}<h2>Next actions</h2></div>${tasks.map((x) => `<div class="item"><button type="button" class="check" data-a="task-set" data-id="${esc(x.id)}" data-status="done" aria-label="Mark done">${ic("check", "sm")}</button><div class="grow"><div class="t">${esc(x.title)}</div><div class="s">${x.due_date ? "Due " + esc(x.due_date) : "No date"}</div></div>${pill(x.priority)}</div>`).join("") || `<div class="empty">All caught up!</div>`}</div>
    <div class="card"><div class="card-h">${ic("mail")}<h2>Needs your review</h2></div>${review.map((d) => `<div class="item"><div class="grow"><div class="t">${esc(d.subject)}</div><div class="s">To ${esc(d.recipient_name)}</div></div><button type="button" class="btn sm" data-a="open-draft" data-id="${esc(d.id)}">Review</button></div>`).join("") || `<div class="empty">No drafts waiting</div>`}</div>
    <div class="card"><div class="card-h">${ic("sparkles")}<h2>Ask in chat</h2></div>${promptList().map((pr) => `<button type="button" class="prompt" data-a="chat" data-t="${esc(pr)}">${ic(S.canSendMessage ? "sparkles" : "copy", "sm")}<span>${esc(pr)}</span></button>`).join("")}</div>
  </div>`;
}

function setupView() {
  if (S.wizard) return wizardView();
  const p = P();
  if (!p) return `<div class="card"><div class="empty">No preferences saved yet.<br><br><button type="button" class="btn" data-a="wiz-start">Start setup</button></div></div>`;
  const ug = p.application_level === "undergraduate";
  const intern = p.application_level === "internship";
  const tile = (k, v, i, st) => `<div class="sumtile"><div class="k">${ic(i, "sm")} ${k}</div><div class="v">${esc(v || "—")}</div><button type="button" class="btn ghost sm ed" data-a="wiz-start" data-step="${st}" aria-label="Edit ${esc(k)}">${ic("edit", "sm")}</button></div>`;
  return `<div class="card"><div class="sumgrid">${tile("Level", levelLabel(p.application_level), intern ? "brief" : "cap", 0)}${tile("Background", profilePrior(p), "book", 1)}${tile("Goal", profileTarget(p), "target", 1)}${tile("Intake", p.target_term, "clock", 2)}${tile("Route", (ROUTES[p.application_route] || [p.application_route])[0], "users", 2)}${ug || intern ? "" : tile("Program type", (COURSE[p.course_type] || [p.course_type])[0], "flask", 2)}${tile("GPA", p.gpa_or_percentage, "award", 1)}${tile("Tests", p.test_scores_summary, "edit", 3)}${tile("Funding", FUNDING_LABEL[p.funding_source] || "—", "dollar", 3)}${tile(intern ? "Upfront budget" : "Annual budget", p.annual_budget_usd != null ? fmtUsd(p.annual_budget_usd) : "—", "dollar", 3)}${intern ? tile("Stipend/mo", p.expected_stipend_monthly_usd != null ? fmtUsd(p.expected_stipend_monthly_usd) + "/mo" : "—", "dollar", 3) + tile("Housing", HOUSING_LABEL[p.housing_provided] || "—", "home", 3) : ""}</div>
    <div class="chips mt">${(p.eligible_roles || []).map((r) => `<span class="pill brand">${esc(r)}</span>`).join("")}</div>
    ${p.route_guidance ? `<p class="small muted mt">${esc(p.route_guidance)}</p>` : ""}</div>`;
}

function sourceBadge(src) {
  if (src === "deepseek_web_search") return '<span class="pill ok">Live: DeepSeek Web</span>';
  if (src === "deepseek_web_search+curated_j1") return '<span class="pill ok">Live: DeepSeek Web + J-1</span>';
  if (src === "openalex") return '<span class="pill ok">Live: OpenAlex</span>';
  if (src === "hipolabs") return '<span class="pill ok">Live: Hipolabs</span>';
  if (src === "live_web_tavily" || src === "live_web_tavily+curated_j1") return '<span class="pill ok">Live Web + J-1 Directory</span>';
  if (src === "curated_j1_directory") return '<span class="pill info">Curated J-1 Directory</span>';
  if (src === "curated_fallback") return '<span class="pill warn">Offline Fallback · Curated</span>';
  if (src === "fallback") return '<span class="pill warn">Live Lookup Unavailable</span>';
  return "";
}

function discoverView() {
  const d = S.disc;
  const lvl = level();
  const intern = lvl === "internship";
  if (!d.init) {
    if (!d.major) d.major = profileTarget(P()) || "";
    if (!d.uni) d.uni = T().universities[0]?.name || "";
    if (!d.topic) d.topic = profileTarget(P()) || "";
    d.init = true;
  }
  const have = new Set(T().universities.map((u) => u.name.toLowerCase()));
  const seasonHtml = d.seasons.length
    ? `<div class="seasons">${d.seasons.slice(0, 6).map((s) => `<div class="season ${s.term === d.recommended_next_term ? "rec" : ""} ${s.status === "closed" ? "closed" : ""}"><div class="row between">${pill(s.status)}${s.term === d.recommended_next_term ? '<span class="pill brand">Recommended</span>' : ""}</div><div class="tt">${esc(s.term)}</div>${s.course_start_date ? `<div class="small" style="font-weight:700;margin:2px 0 4px">${intern ? "Starts" : "Classes start"} ~${esc(s.course_start_date)}</div>` : ""}<div class="small muted">Priority ${esc(s.priority_deadline)}</div><div class="small muted">Final ${esc(s.regular_deadline)}</div></div>`).join("")}</div>`
    : `<div class="row"><button type="button" class="btn sm ghost" data-a="scan-seasons">${ic("clock", "sm")} Load intake calendar</button></div>`;
  return `<div class="card"><div class="card-h">${ic("clock")}<h2>${intern ? "J-1 internship windows" : "Intake calendar (UTC)"}</h2><span class="spacer"></span><span class="small muted">Estimated deadlines · verify on official site</span><span class="pill brand">${levelLabel(lvl)}</span></div>${seasonHtml}</div>
    <div class="card mt"><div class="card-h">${ic(intern ? "brief" : "landmark")}<h2>${intern ? "Find Internship Hosts &amp; J-1 Sponsors" : "Find universities"}</h2><span class="spacer"></span>${d.unis !== null ? sourceBadge(d.srcU) : ""}</div>
      <form data-form="scan-unis"><div class="fgrid"><label class="f">Keyword<input name="query" value="${esc(d.query)}" placeholder="${intern ? "e.g. Marriott, HRC" : "e.g. Purdue"}" /></label><label class="f">${intern ? "Field" : "Target program"}<input name="major" list="mcpDiscoverMajors" value="${esc(d.major)}" /><datalist id="mcpDiscoverMajors">${flatOpts(GOAL_GROUPS[lvl] || GOAL_GROUPS.graduate).map((m) => `<option value="${esc(m)}"></option>`).join("")}</datalist></label><label class="f">Season<select name="season"><option value="">Any</option>${["fall", "spring", "summer", "winter"].map((s) => `<option value="${s}" ${d.season === s ? "selected" : ""}>${s[0].toUpperCase() + s.slice(1)}</option>`).join("")}</select></label><label class="f">State<input name="state" value="${esc(d.state)}" placeholder="${intern ? "e.g. FL, CO" : "e.g. IN"}" /></label></div>
      <div class="row mt"><button type="submit" class="btn" ${d.busyU ? "disabled" : ""}>${ic("search", "sm")} ${intern ? "Scan hosts & sponsors" : "Scan universities"}</button></div></form>
      ${d.unis ? `<div class="schools mt">${d.unis.map((u, i) => { const added = have.has(u.name.toLowerCase()); const fin = intern ? `<div class="row">${u.affordability_tier ? `<span class="pill ${tierTone(u.affordability_tier)}">${esc(u.affordability_tier)}</span>` : ""}${u.estimated_monthly_stipend_usd ? `<span class="pill ok">${fmtUsd(u.estimated_monthly_stipend_usd)}/mo</span>` : ""}${u.estimated_upfront_usd ? `<span class="pill warn">${fmtUsd(u.estimated_upfront_usd)} upfront</span>` : ""}${u.housing_option ? `<span class="pill">${esc(HOUSING_LABEL[u.housing_option] || u.housing_option)}</span>` : ""}</div>` : ""; return `<div class="card school"><div class="row between"><div class="nm">${esc(u.name)}</div>${pill(u.intake_status || "upcoming")}</div><div class="small muted">${esc(u.state || "USA")} · ${esc(u.suggested_program || "")}</div>${fin}<div class="row">${u.priority_deadline ? `<span class="pill info">Priority ${esc(u.priority_deadline)}</span>` : ""}</div><div class="row between" style="margin-top:auto">${safeUrl(u.homepage_url) ? `<button type="button" class="btn ghost sm" data-a="ext" data-url="${esc(safeUrl(u.homepage_url))}">Site ${ic("ext", "sm")}</button>` : "<span></span>"}${added ? `<span class="pill ok">Added</span>` : `<button type="button" class="btn sm" data-a="add-uni" data-i="${i}">${ic("plus", "sm")} Add</button>`}</div></div>`; }).join("") || `<div class="empty">No matches</div>`}</div>` : ""}</div>
    ${lvl === "graduate" ? `<div class="card mt"><div class="card-h">${ic("users")}<h2>Find professors &amp; labs</h2><span class="spacer"></span>${d.profs !== null ? sourceBadge(d.srcP) : ""}</div>
      <form data-form="scan-profs"><div class="fgrid"><label class="f">University<input name="uni" value="${esc(d.uni)}" required /></label><label class="f">Topic<input name="topic" value="${esc(d.topic)}" required /></label></div><div class="row mt"><button type="submit" class="btn" ${d.busyP ? "disabled" : ""}>${ic("search", "sm")} Find researchers</button></div></form>
      ${d.profs ? `<div class="schools mt">${d.profs.map((f, i) => `<div class="card school"><div class="nm">${esc(f.name)}</div><div class="row"><span class="pill info">${esc(f.cited_by_count ?? 0)} citations</span><span class="pill">${esc(f.works_count ?? 0)} works</span></div><div class="small muted">${esc(f.email_verification_note || "Verify .edu email before sending.")}</div><div class="row between" style="margin-top:auto">${safeUrl(f.openalex_url) ? `<button type="button" class="btn ghost sm" data-a="ext" data-url="${esc(safeUrl(f.openalex_url))}">Profile ${ic("ext", "sm")}</button>` : "<span></span>"}<button type="button" class="btn sm" data-a="prof-draft" data-i="${i}">${ic("mail", "sm")} Draft email</button></div></div>`).join("") || `<div class="empty">${esc(d.noteP || "No matching researchers.")}</div>`}</div>` : ""}</div>` : ""}`;
}

function schoolsView() {
  const unis = T().universities;
  const intern = level() === "internship";
  const allDocs = T().documents;
  const noun = intern ? "Hosts & Sponsors" : "Schools";
  const nounOne = intern ? "host" : "school";
  const counts = {};
  for (const ph of PHASES) counts[ph] = 0;
  for (const s of unis) counts[s.phase] = (counts[s.phase] || 0) + 1;
  const filtered = S.schoolPhase === "all" ? unis : unis.filter((s) => s.phase === S.schoolPhase);
  const stageTone = (ph) => (ph === "decision" ? "ok" : ph === "visa" ? "info" : ph === "replies" ? "warn" : "brand");
  const tabs = [["all", "All", unis.length], ...PHASES.map((ph) => [ph, PHASE_LABEL[ph], counts[ph] || 0])];
  const bar = `<div class="row between" style="margin-bottom:10px;gap:8px">
    <div class="sch-seg">${tabs.map(([id, lbl, cnt]) => `<button type="button" class="${S.schoolPhase === id ? "on" : ""}" data-a="sch-phase" data-val="${id}">${lbl} ${cnt}</button>`).join("")}</div>
    <button type="button" class="btn sm" data-a="toggle-add-school">${ic("plus", "sm")} Add ${nounOne}</button>
  </div>`;
  const addBox = S.addSchoolOpen ? `<div class="card" style="margin-bottom:10px"><form data-form="add-school"><div class="fgrid"><label class="f">Name<input name="name" required /></label><label class="f">${intern ? "Track" : "Program"}<input name="program" value="${esc(profileTarget(P()))}" required /></label><label class="f">Priority<input name="priority_deadline" type="date" /></label><label class="f">Final<input name="final_deadline" type="date" /></label></div><div class="row mt"><button type="submit" class="btn sm">Save ${nounOne}</button><button type="button" class="btn ghost sm" data-a="close-add-school">Cancel</button></div></form></div>` : "";
  const rows = filtered.map((s) => {
    const idx = PHASES.indexOf(s.phase);
    const next = PHASES[idx + 1];
    const uDocs = allDocs.filter((x) => x.university_id === s.id);
    const reqDocs = uDocs.filter((x) => (x.requirement_level || "required") === "required");
    const reqDone = reqDocs.filter((x) => x.status === "ready" || x.status === "submitted").length;
    const pct = reqDocs.length ? Math.round((reqDone / reqDocs.length) * 100) : 0;
    const dTone = reqDocs.length && reqDone >= reqDocs.length ? "ok" : reqDone === 0 && reqDocs.length ? "warn" : "info";
    const d = daysUntil(s.priority_deadline);
    return `<div class="sch-row">
      <div style="flex:1;min-width:170px"><div style="font-weight:800;font-size:13px">${esc(s.name)}</div><div class="small muted">${esc(s.program)} · ${esc(s.term)}</div>${s.priority_deadline ? `<div class="small muted" style="margin-top:2px">Priority ${esc(s.priority_deadline)}${d !== null && d >= 0 && d <= 21 ? ` · <b style="color:var(--warn)">${d}d left</b>` : ""}</div>` : ""}</div>
      <div style="display:grid;gap:4px;min-width:92px"><span class="pill ${stageTone(s.phase)}" style="width:fit-content">${PHASE_LABEL[s.phase] || esc(s.phase)}</span><div class="sch-bars">${PHASES.map((ph, k) => `<button type="button" class="${k < idx ? "done" : k === idx ? "now" : ""}" data-a="uni-advance" data-id="${esc(s.id)}" data-phase="${ph}" aria-label="${PHASE_LABEL[ph]}"></button>`).join("")}</div></div>
      ${uDocs.length ? `<button type="button" class="chip" style="padding:4px 9px;font-size:11px;display:grid;gap:3px;border-radius:10px" data-a="open-school-docs" data-id="${esc(s.id)}"><span>${reqDone}/${reqDocs.length} compulsory</span><span class="sch-doc-track"><i class="${dTone}" style="width:${pct}%"></i></span></button>` : ""}
      <div class="row" style="gap:6px">${safeUrl(s.portal_url) ? `<button type="button" class="btn ghost sm" data-a="ext" data-url="${esc(safeUrl(s.portal_url))}">${ic("ext", "sm")}</button>` : ""}${next ? `<button type="button" class="btn sm ghost" data-a="uni-advance" data-id="${esc(s.id)}" data-phase="${next}">${PHASE_LABEL[next]} ${ic("arrow", "sm")}</button>` : pill("ok", "Done")}</div>
    </div>`;
  }).join("");
  return `${bar}${addBox}${filtered.length ? `<div class="sch-tbl-card">${rows}</div>` : `<div class="sch-tbl-card"><div class="empty">No ${noun.toLowerCase()} in this stage.</div></div>`}`;
}

function emailsView() {
  const dr = T().email_drafts;
  if (!S.draftId || !dr.find((x) => x.id === S.draftId)) S.draftId = dr[0]?.id || null;
  const cur = dr.find((x) => x.id === S.draftId);
  const reps = T().incoming_replies;
  const editor = cur
    ? `<div class="gate">${ic("check", "sm")} Nothing is sent automatically — you review &amp; send from your own email.</div>
       <div class="row between" style="margin-bottom:9px"><h2>${esc(cur.recipient_role)} outreach</h2>${pill(cur.status)}</div>
       <form data-form="save-draft" data-id="${esc(cur.id)}" style="display:grid;gap:9px">
         <label class="f">To<input name="recipient_name" value="${esc(cur.recipient_name)}" /></label>
         <label class="f">Subject<input name="subject" value="${esc(cur.subject)}" /></label>
         <label class="f">Message<textarea name="body">${esc(cur.body)}</textarea></label>
         <div class="row"><button type="submit" class="btn ghost sm">Save changes</button>${cur.status !== "approved" ? `<button type="button" class="btn ok sm" data-a="draft-approve" data-id="${esc(cur.id)}">${ic("check", "sm")} Approve (not sent)</button>` : pill("ok", "Approved")}<button type="button" class="btn ghost sm" data-a="draft-copy" data-id="${esc(cur.id)}">${ic("copy", "sm")} Copy</button></div>
       </form>`
    : `<div class="empty">No drafts yet.</div>`;
  return `<div class="split"><div class="card"><div class="card-h">${ic("mail")}<h2>Drafts</h2></div><div class="dl">${dr.map((x) => `<button type="button" class="${x.id === S.draftId ? "on" : ""}" data-a="draft-select" data-id="${esc(x.id)}"><strong style="display:block;font-size:12px;margin-bottom:3px">${esc(x.subject)}</strong><span class="row small muted">${esc(x.recipient_name)} ${pill(x.status)}</span></button>`).join("") || `<div class="empty">None</div>`}</div></div><div class="card">${editor}</div></div>
    <div class="card mt"><div class="card-h">${ic("users")}<h2>Replies (${reps.length})</h2></div>${reps.map((r) => `<div class="item" style="flex-direction:column;align-items:flex-start;gap:4px"><div class="row between" style="width:100%"><b>${esc(r.sender_name)}</b>${pill(r.sentiment)}</div><div class="small">${esc(r.summary)}</div>${r.next_step ? `<div class="small muted">Next: ${esc(r.next_step)}</div>` : ""}</div>`).join("") || `<div class="empty">No replies logged yet</div>`}</div>`;
}

function docsView() {
  const docs = T().documents;
  const unis = T().universities;
  const files = filesList();
  const uniById = Object.fromEntries(unis.map((u) => [u.id, u]));
  const fileById = Object.fromEntries(files.map((f) => [f.id, f]));
  if (!new Set(["admissions", "visa", "files", "compare"]).has(S.docPane) && !uniById[S.docPane]) S.docPane = "admissions";
  const subj = S.ws?.subject_profile || { label: profileTarget(P()) || "General", test_type: "GRE" };
  const webDocsUrl = S.dashboardUrl ? `${S.dashboardUrl}/#docs` : "";
  const isDone = (d) => d.status === "ready" || d.status === "submitted";
  const countSt = (arr) => { const req = arr.filter((d) => (d.requirement_level || "required") === "required"); return { req: req.length, done: req.filter(isDone).length }; };
  const admDocs = docs.filter((d) => d.bucket === "admissions" && !d.university_id);
  const visaDocs = docs.filter((d) => d.bucket === "visa" && !d.university_id);
  const admSt = countSt(admDocs);
  const visaSt = countSt(visaDocs);
  const ov = countSt(docs);
  const reqLabel = (l) => ({ required: "Compulsory", conditional: "Conditional", optional: "Optional", not_required: "Not needed" }[l || "required"] || l);

  const intern = level() === "internship";
  const bar = `<div class="doc-bar"><span class="pill brand">${ic("target", "sm")} ${esc(subj.label)} · ${esc(subj.test_type || "GRE")}</span><span class="small muted">${ov.done}/${ov.req} compulsory ready</span><span class="spacer"></span><button type="button" class="btn ghost sm" data-a="sync-uni-docs" ${S.busy ? "disabled" : ""}>${ic("refresh", "sm")} ${intern ? "Sync hosts" : "Sync schools"}</button>${webDocsUrl ? `<button type="button" class="btn sm" data-a="ext" data-url="${esc(webDocsUrl)}">${ic("upload", "sm")} Upload file</button>` : ""}</div>`;
  const rail = `<aside class="doc-rail">
    <div class="doc-rail-label">Core packets</div>
    <button type="button" class="doc-nav ${S.docPane === "admissions" ? "on" : ""}" data-a="doc-pane" data-val="admissions"><span class="lbl">${intern ? "Application Packet" : "Admissions Core"}</span><span class="cnt">${admSt.done}/${admSt.req}</span></button>
    <button type="button" class="doc-nav ${S.docPane === "visa" ? "on" : ""}" data-a="doc-pane" data-val="visa"><span class="lbl">${intern ? "J-1 Visa Packet" : "F-1 Visa Packet"}</span><span class="cnt">${visaSt.done}/${visaSt.req}</span></button>
    <button type="button" class="doc-nav ${S.docPane === "files" ? "on" : ""}" data-a="doc-pane" data-val="files"><span class="lbl">Uploaded Files</span><span class="cnt">${files.length}</span></button>
    <button type="button" class="doc-nav ${S.docPane === "compare" ? "on" : ""}" data-a="doc-pane" data-val="compare"><span class="lbl">${intern ? "Compare Hosts" : "Compare Schools"}</span></button>
    ${unis.length ? `<div class="doc-rail-sep"></div><div class="doc-rail-label">${intern ? "By host / sponsor" : "By university"} (${unis.length})</div>${unis.map((u) => { const st = countSt(docs.filter((d) => d.university_id === u.id)); return `<button type="button" class="doc-nav ${S.docPane === u.id ? "on" : ""}" data-a="doc-pane" data-val="${esc(u.id)}"><span class="lbl">${esc(u.name.split(" (")[0].replace("University of ", "U. "))}</span><span class="cnt ${st.done === st.req ? "done" : ""}">${st.done}/${st.req}</span></button>`; }).join("")}` : ""}
  </aside>`;

  const renderRow = (d) => {
    const att = d.file_ref && fileById[d.file_ref];
    const req = d.requirement_level || "required";
    const cat = d.category && d.category !== "general" ? (CAT_LABEL[d.category] || d.category) : "";
    return `<div class="doc-row"><span class="doc-dot ${isDone(d) ? "is-ready" : esc(req)}"></span><div class="doc-row-body"><div class="doc-row-title"><span>${esc(d.title)}</span>${att ? `<span class="pill brand">${ic("paperclip", "sm")} ${esc(att.filename)}</span>` : ""}</div><div class="doc-row-sub">${esc(reqLabel(req))}${cat ? " · " + esc(cat) : ""}${d.notes ? " — " + esc(d.notes) : ""}</div></div><select class="status-sel ${esc(d.status)}" data-doc-status="${esc(d.id)}" aria-label="Status">${DOC_SEG.map(([v, l]) => `<option value="${v}" ${d.status === v ? "selected" : ""}>${l}</option>`).join("")}</select></div>`;
  };

  let mainHtml = "";
  if (S.docPane === "files") {
    mainHtml = `<div class="doc-head"><div><h2>Files shared with chat</h2><div class="sub">Uploaded on web dashboard — readable directly inside chat</div></div>${webDocsUrl ? `<button type="button" class="btn sm ghost" data-a="ext" data-url="${esc(webDocsUrl)}">${ic("upload", "sm")} Upload in Web</button>` : ""}</div>
      <div style="padding:12px 16px">${files.length ? files.map((f) => `<div class="item"><span class="ico" style="width:28px;height:28px">${ic("paperclip", "sm")}</span><div class="grow"><div class="t">${esc(f.filename)}</div><div class="s">${fmtSize(f.size_bytes)} · ${esc(f.id)}</div></div>${pill(f.has_text ? "ok" : "info", f.has_text ? "Readable" : "Binary")}<button type="button" class="btn sm ghost" data-a="chat" data-t="${esc(`Read my uploaded file "${f.filename}" (file ID: ${f.id}) and give me specific feedback`)}">${ic("sparkles", "sm")} Review</button></div>`).join("") : `<div class="empty">No uploaded files yet.</div>`}</div>`;
  } else if (S.docPane === "compare") {
    const cell = (d) => (d ? `<span title="${esc(d.notes || "")}">${reqPill(d.requirement_level)}</span>` : "—");
    mainHtml = `<div class="doc-head"><div><h2>${intern ? "Host &amp; sponsor requirements" : "University-specific requirements"}</h2><div class="sub">${intern ? "Compare English, DS-7002 / sponsor route, financial &amp; rotation rules across all hosts" : `Compare English, ${esc(subj.test_type || "GRE")}, financial &amp; subject rules across all schools`}</div></div></div>
      <div class="cmp-wrap"><table class="cmp"><thead><tr><th>${intern ? "Host / Sponsor" : "University"}</th><th>English</th><th>${intern ? "DS-7002 / Sponsor" : esc(subj.test_type || "Test")}</th><th>Financial</th><th>${intern ? "Rotation / Check" : "Subject req"}</th></tr></thead><tbody>${unis.map((u) => { const ud = docs.filter((d) => d.university_id === u.id); return `<tr class="cmp-row" data-a="doc-pane" data-val="${esc(u.id)}"><td><b>${esc(u.name.split(" (")[0])}</b></td><td>${cell(ud.find((d) => d.category === "english"))}</td><td>${cell(ud.find((d) => d.category === (intern ? "visa" : "testing")))}</td><td>${cell(ud.find((d) => d.category === "financial"))}</td><td>${cell(ud.find((d) => d.category === "portfolio" || d.category === "academic"))}</td></tr>`; }).join("")}</tbody></table></div>`;
  } else {
    let title = intern ? "Application Packet" : "Admissions Core";
    let items = admDocs;
    if (S.docPane === "visa") { title = intern ? "J-1 Visa Packet" : "F-1 Visa Packet"; items = visaDocs; }
    else if (uniById[S.docPane]) { title = uniById[S.docPane].name; items = docs.filter((d) => d.university_id === S.docPane); }
    const st = countSt(items);
    mainHtml = `<div class="doc-head"><div><h2>${esc(title)}</h2><div class="sub">${st.done}/${st.req} compulsory ready</div></div><span class="pill brand">${st.req ? Math.round((100 * st.done) / st.req) + "% ready" : "Optional"}</span></div><div>${items.map(renderRow).join("") || `<div class="empty">No items yet.</div>`}</div>`;
  }
  return `${bar}<div class="doc-shell">${rail}<section class="doc-main">${mainHtml}</section></div>`;
}

function tasksView() {
  const t = T().future_tasks;
  const cols = [["open", "To do"], ["in_progress", "In progress"], ["done", "Done"]];
  const items = (s) => t.filter((x) => (s === "open" ? x.status === "open" || x.status === "blocked" : x.status === s)).sort((a, b) => (a.due_date || "9").localeCompare(b.due_date || "9"));
  return `<div class="board">${cols.map(([s, l]) => `<div class="col"><h3><span>${l}</span><span>${items(s).length}</span></h3>${items(s).map((x) => `<div class="tcard"><div style="font-weight:700;font-size:12px;margin-bottom:5px"><span class="pdot ${esc(x.priority)}"></span>${esc(x.title)}</div><div class="row between"><span class="small muted">${esc(x.due_date || "No date")}</span><span class="row" style="gap:4px">${s !== "in_progress" && s !== "done" ? `<button type="button" class="btn sm ghost" data-a="task-set" data-id="${esc(x.id)}" data-status="in_progress">Start</button>` : ""}${s !== "done" ? `<button type="button" class="btn sm ok" data-a="task-set" data-id="${esc(x.id)}" data-status="done" aria-label="Mark done">${ic("check", "sm")}</button>` : `<button type="button" class="btn sm ghost" data-a="task-set" data-id="${esc(x.id)}" data-status="open">Reopen</button>`}</span></div></div>`).join("") || `<div class="empty small">Empty</div>`}</div>`).join("")}</div>
    <details class="add"><summary>${ic("plus", "sm")} Add a task</summary><form data-form="add-task"><div class="fgrid"><label class="f">Task<input name="title" required /></label><label class="f">Due<input name="due_date" type="date" /></label><label class="f">Priority<select name="priority"><option value="high">High</option><option value="medium" selected>Medium</option><option value="low">Low</option></select></label></div><div><button type="submit" class="btn">Add task</button></div></form></details>`;
}

function stopTimer() {
  if (S.timer?.id) clearInterval(S.timer.id);
  S.timer = null;
}
function startTimer() {
  stopTimer();
  S.timer = {
    left: 45,
    id: setInterval(() => {
      if (!S.timer) return;
      S.timer.left--;
      const n = document.getElementById("tnum");
      const r = document.getElementById("tring");
      if (n) n.textContent = S.timer.left + "s";
      if (r) {
        const c = 2 * Math.PI * 42;
        r.setAttribute("stroke-dashoffset", c * (1 - S.timer.left / 45));
        if (S.timer.left <= 15) r.setAttribute("stroke", "var(--warn)");
      }
      if (S.timer.left <= 0) {
        stopTimer();
        showToast("Time's up — wrap up your answer.");
      }
    }, 1000),
  };
  render();
}
function interviewPrepStepsHtml() {
  const steps = S.ws?.visa_probability?.interview_prep_steps || [];
  if (!steps.length) return "";
  const doneCount = steps.filter((s) => s.status === "done").length;
  const stTone = (s) => (s === "done" ? "ok" : s === "in_progress" ? "warn" : "info");
  const stLabel = (s) => (s === "done" ? "Ready" : s === "in_progress" ? "In progress" : "Pending");
  const actBtn = (k) =>
    k === "home_ties"
      ? `<button type="button" class="btn ghost sm" data-a="wiz-start" data-step="3">${ic("edit", "sm")} Edit Home Ties</button>`
      : k === "mock_practice"
        ? `<button type="button" class="btn ghost sm" data-a="visa-draw">${ic("play", "sm")} Practice now</button>`
        : "";
  return `<div class="card" style="margin-bottom:12px">
    <div class="card-h">${ic("tasks")}<h2>Visa Interview Preparation Steps</h2><span class="spacer"></span><span class="pill ${doneCount === steps.length ? "ok" : "brand"}">${doneCount} / ${steps.length} steps ready</span></div>
    ${steps.map((s, idx) => `<div class="item" style="align-items:flex-start"><span class="ico" style="width:26px;height:26px;font-weight:800">${s.status === "done" ? ic("check", "sm") : idx + 1}</span><div class="grow"><div class="t">${esc(s.title)}</div><div class="s">${esc(s.detail)}</div></div><div class="row" style="gap:6px">${actBtn(s.key)}<span class="pill ${stTone(s.status)}">${stLabel(s.status)}</span></div></div>`).join("")}
  </div>`;
}
function visaView() {
  const q = S.question;
  const ses = T().visa_qa_sessions;
  const cats = [["program_fit", "Program fit"], ["funding", "Funding"], ["home_ties", "Home ties"], ["academic_history", "Academics"], ["general", "General"]];
  const left = S.timer ? S.timer.left : 45;
  const c = 2 * Math.PI * 42;
  const intern = level() === "internship";
  return `${visaMiniCard(true)}${interviewPrepStepsHtml()}<div class="card"><div class="card-h">${ic("plane")}<h2>${intern ? "J-1 mock interview" : "F-1 mock interview"}</h2></div><div class="chips" style="margin-bottom:10px">${cats.map(([v, l]) => `<button type="button" class="chip ${S.cat === v ? "on" : ""}" data-a="visa-cat" data-val="${v}">${l}</button>`).join("")}</div>
    ${q ? `<div class="qcard"><span class="pill brand">${esc(q.category.replace("_", " "))}</span><div class="q">${esc(q.question)}</div><div class="small muted">${esc(q.coaching_tip || "")}</div></div>
      <div class="row mt" style="align-items:flex-start;gap:14px"><div class="timer"><svg width="96" height="96"><circle cx="48" cy="48" r="42" fill="none" stroke="var(--surface2)" stroke-width="8"/><circle id="tring" cx="48" cy="48" r="42" fill="none" stroke="${left <= 15 ? "var(--warn)" : "var(--brand)"}" stroke-width="8" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - left / 45)}"/></svg><div class="tn" id="tnum">${left}s</div></div>
      <form data-form="save-visa" style="flex:1;min-width:220px;display:grid;gap:9px"><label class="f">Your answer (30–45s)<textarea name="user_answer" required placeholder="Speak it out loud, then summarize…"></textarea></label>
      <div class="row"><span class="small muted">Readiness:</span><span class="stars">${[1, 2, 3, 4, 5].map((n) => `<button type="button" class="${S.score === n ? "on" : ""}" data-a="visa-score" data-val="${n}">${n}</button>`).join("")}</span></div>
      <div class="row"><button type="submit" class="btn sm">${ic("check", "sm")} Save answer</button><button type="button" class="btn ghost sm" data-a="visa-timer">${ic("play", "sm")} ${S.timer ? "Restart" : "Start timer"}</button>${S.timer ? `<button type="button" class="btn danger sm" data-a="visa-stop">${ic("square", "sm")} Stop</button>` : ""}<button type="button" class="btn ghost sm" data-a="visa-draw">Next question</button></div></form></div>` : `<div class="empty"><button type="button" class="btn" data-a="visa-draw">${ic("play", "sm")} Draw a question</button></div>`}</div>
    <div class="card mt"><div class="card-h">${ic("award")}<h2>Saved practice (${ses.length})</h2></div>${ses.map((s) => `<div class="item" style="align-items:flex-start"><div class="grow"><div class="t">${esc(s.question)}</div><div class="s">${esc(s.user_answer)}</div></div><span class="scoredots">${[1, 2, 3, 4, 5].map((n) => `<i class="${n <= s.readiness_score ? "on" : ""}"></i>`).join("")}</span></div>`).join("") || `<div class="empty">Nothing saved yet</div>`}</div>`;
}

function historyView() {
  const h = T().activity_history.slice().sort((a, b) => (b.created_at || "").localeCompare(a.created_at || "")).slice(0, 40);
  const src = (x) => {
    try {
      return JSON.parse(x.metadata_json || "{}").source || "web";
    } catch {
      return "web";
    }
  };
  return `<div class="card"><div class="card-h">${ic("clock")}<h2>Activity</h2><span class="spacer"></span><span class="pill brand">Gemini</span><span class="pill info">Web</span></div><div class="tl">${h.map((x) => { const s = src(x); return `<div class="ev"><span class="pt ${s}">${ic(s === "gemini" ? "sparkles" : "globe", "sm")}</span><div style="font-weight:700;font-size:12.5px">${esc(formatActivity(x.summary))}</div><div class="small muted">${esc(ago(x.created_at))} · ${s === "gemini" ? "via chat" : "via web dashboard"}</div></div>`; }).join("") || `<div class="empty">No activity yet</div>`}</div></div>`;
}

/* ================= render ================= */
function counts() {
  const t = T();
  return { schools: t.universities.length, emails: t.email_drafts.filter((d) => d.status === "draft").length, docs: t.documents.filter((d) => d.status === "missing").length, tasks: t.future_tasks.filter((x) => x.status !== "done").length };
}
function render() {
  const root = document.getElementById("app");
  if (!root) return;
  const c = counts();
  const views = { home: homeView, setup: setupView, discover: discoverView, schools: schoolsView, emails: emailsView, docs: docsView, tasks: tasksView, visa: visaView, history: historyView };
  const webUrl = S.dashboardUrl ? `${S.dashboardUrl}/#${S.view}` : "";
  root.innerHTML = `<div class="shell">
    <div class="top">
      <div class="logo-mark">${ic("cap", "lg")}</div>
      <div><div class="brand-title">Grad &amp; Visa Copilot</div><div class="sub">${esc(S.status)}</div></div>
      <span class="spacer"></span>
      ${webUrl ? `<button type="button" class="btn ghost sm" data-a="ext" data-url="${esc(webUrl)}">Open full app ${ic("ext", "sm")}</button>` : ""}
      <button type="button" class="btn ghost sm" data-a="refresh" ${S.busy ? "disabled" : ""}>${ic("refresh", "sm")} Refresh</button>
    </div>
    <nav class="nav">${NAV.map(([id, label, icon]) => `<button type="button" class="${S.view === id ? "on" : ""}" data-a="nav" data-v="${id}">${ic(icon, "sm")}<span>${id === "schools" && level() === "internship" ? "Hosts" : label}</span>${c[id] ? `<span class="count ${id === "emails" || id === "docs" ? "alert" : ""}">${c[id]}</span>` : ""}</button>`).join("")}</nav>
    ${S.toast ? `<div class="toast show ${esc(S.toast.kind)}">${esc(S.toast.msg)}</div>` : ""}
    ${S.ws ? (views[S.view] || homeView)() : `<div class="card"><p class="empty">Waiting for workspace data from host…</p></div>`}
  </div>`;
}

/* ================= events ================= */
document.addEventListener("click", async (ev) => {
  const el = ev.target.closest("[data-a]");
  if (!el) return;
  const a = el.dataset.a;
  const d = el.dataset;
  const draft = (id) => T().email_drafts.find((x) => x.id === id);

  if (a === "nav") { if (d.v !== "visa") stopTimer(); S.view = d.v; if (d.v !== "setup") S.wizard = null; render(); return; }
  if (a === "refresh") return callTool("open_copilot_dashboard", { tab: S.view === "schools" ? "universities" : S.view === "docs" ? "documents" : S.view === "emails" ? "drafts" : S.view === "home" ? "overview" : S.view });
  if (a === "ext") return openExternal(d.url);
  if (a === "chat") return sendToChat(d.t);
  if (a === "copy") return copyText(d.t);
  if (a === "wiz-start") { S.view = "setup"; startWizard(Number(d.step || 0)); render(); return; }
  if (a === "wiz-pick") {
    const w = S.wizard;
    w.data[d.k] = d.val;
    if (d.k === "application_level") {
      w.data.course_type = d.val === "undergraduate" ? "undergrad_major" : d.val === "internship" ? "j1_internship" : (["undergrad_major", "j1_internship"].includes(w.data.course_type) ? "either_unsure" : w.data.course_type);
      if (d.val === "undergraduate" && !["auto_recommend", "common_app_direct"].includes(w.data.application_route)) w.data.application_route = "auto_recommend";
      if (d.val === "internship" && !["auto_recommend", "direct_host_plus_sponsor", "j1_sponsor_placement"].includes(w.data.application_route)) w.data.application_route = "auto_recommend";
      if (d.val === "graduate" && ["common_app_direct", "direct_host_plus_sponsor", "j1_sponsor_placement"].includes(w.data.application_route)) w.data.application_route = "auto_recommend";
      if (d.val === "internship" && !w.data.internship_duration_months) w.data.internship_duration_months = 12;
      syncWizardCustomFlags(w.data, w.custom);
    }
    render();
    return;
  }
  if (a === "wiz-ug") { S.wizard.data.undergrad_doc_readiness[d.k] = d.val; render(); return; }
  if (a === "wiz-go") { S.wizard.step = Number(d.step); render(); return; }
  if (a === "wiz-back") { S.wizard.step = Math.max(0, S.wizard.step - 1); render(); return; }
  if (a === "wiz-cancel") { S.wizard = null; S.wizardDismissed = true; render(); return; }
  if (a === "wiz-next") {
    const w = S.wizard.data;
    if (S.wizard.step === 1 && (w.prior_education.trim().length < 2 || w.target_us_program.trim().length < 2)) {
      return showToast("Please select or enter your background and target program.", "error");
    }
    S.wizard.step++;
    render();
    return;
  }
  if (a === "wiz-save") {
    const w = S.wizard.data;
    const ug = w.application_level === "undergraduate";
    const intern = w.application_level === "internship";
    const profile = {
      application_level: w.application_level,
      prior_education: w.prior_education.trim(),
      bachelor_major: w.bachelor_major.trim(),
      target_us_program: w.target_us_program.trim(),
      gpa_or_percentage: w.gpa_or_percentage.trim(),
      test_scores_summary: w.test_scores_summary.trim(),
      research_or_work_experience: w.research_or_work_experience.trim(),
      intake_season: w.intake_season,
      course_type: ug ? "undergrad_major" : intern ? "j1_internship" : w.course_type,
      application_route: w.application_route,
      funding_source: w.funding_source || "",
      annual_budget_usd: toOptInt(w.annual_budget_usd),
      expected_stipend_monthly_usd: intern ? toOptInt(w.expected_stipend_monthly_usd) : null,
      internship_duration_months: intern ? (toOptInt(w.internship_duration_months) || 12) : null,
      housing_provided: w.housing_provided || "",
      home_ties_summary: String(w.home_ties_summary || "").trim(),
    };
    if (ug) profile.undergrad_doc_readiness = w.undergrad_doc_readiness;
    const out = await callTool("manage_applications", { profile, force_reset_quickstart: !!w.tailor }, "Preferences saved");
    if (out) { S.wizard.saved = out.student_profile || P(); S.wizard.step = 5; render(); }
    return;
  }
  if (a === "wiz-done") { S.wizard = null; S.view = d.v; render(); return; }
  if (a === "doc-pane") { S.docPane = d.val; render(); return; }
  if (a === "open-school-docs") { S.docPane = d.id; S.view = "docs"; render(); return; }
  if (a === "sync-uni-docs") return callTool("manage_applications", { sync_university_documents: true }, "School requirements synced");
  if (a === "doc-set") {
    const x = T().documents.find((t) => t.id === d.id);
    if (x) await callTool("manage_applications", { documents: [{ id: x.id, title: x.title, bucket: x.bucket, status: d.status, university_id: x.university_id, file_ref: x.file_ref || "", notes: x.notes || "", requirement_level: x.requirement_level || "required", category: x.category || "general" }] });
    return;
  }
  if (a === "task-set") {
    const x = T().future_tasks.find((t) => t.id === d.id);
    if (x) await callTool("manage_applications", { tasks: [{ id: x.id, title: x.title, phase: x.phase, due_date: x.due_date, priority: x.priority, status: d.status, notes: x.notes || "", university_id: x.university_id }] }, d.status === "done" ? "Task completed" : "Task updated");
    return;
  }
  if (a === "sch-phase") { S.schoolPhase = d.val; render(); return; }
  if (a === "toggle-add-school") { S.addSchoolOpen = !S.addSchoolOpen; render(); return; }
  if (a === "close-add-school") { S.addSchoolOpen = false; render(); return; }
  if (a === "uni-advance") {
    const s = T().universities.find((t) => t.id === d.id);
    if (s) await callTool("manage_applications", { universities: [{ id: s.id, name: s.name, program: s.program, term: s.term, phase: d.phase, status: s.status, priority_deadline: s.priority_deadline, final_deadline: s.final_deadline, funding_signal: s.funding_signal, portal_url: s.portal_url, notes: s.notes || "" }] }, `Moved to ${PHASE_LABEL[d.phase]}`);
    return;
  }
  if (a === "open-draft") { S.draftId = d.id; S.view = "emails"; render(); return; }
  if (a === "draft-select") { S.draftId = d.id; render(); return; }
  if (a === "draft-approve") return callTool("manage_communications", { approve_drafts: [{ id: d.id, reviewer_note: "Approved in chat UI (not sent)." }] }, "Approved (not sent externally)");
  if (a === "draft-copy") { const x = draft(d.id); if (x) copyText(`Subject: ${x.subject}\n\n${x.body}`); return; }
  if (a === "scan-seasons") return callTool("discover_universities_and_faculty", { mode: "seasons", application_level: level() });
  if (a === "add-uni") {
    const u = S.disc.unis?.[Number(d.i)];
    if (u) await callTool("manage_applications", { universities: [{ name: u.name, program: u.suggested_program || profileTarget(P()) || "Program TBD", term: u.suggested_term || P()?.target_term || "Fall 2027", phase: "prep", status: "researching", priority_deadline: u.priority_deadline || null, final_deadline: u.final_deadline || null, funding_signal: u.funding_signal || null, portal_url: safeUrl(u.homepage_url) || null, generate_requirements: true }] }, `Added ${u.name}`);
    return;
  }
  if (a === "prof-draft") {
    const f = S.disc.profs?.[Number(d.i)];
    if (!f) return;
    const pr = P();
    const out = await callTool("manage_communications", { create_drafts: [{ recipient_name: f.name, recipient_role: "professor", subject: `Prospective student interested in your research`, body: `Dear Professor ${f.name.split(" ").slice(-1)[0]},\n\nI am applying to ${profileTarget(pr) || "your graduate program"} after ${profilePrior(pr) || "my studies"}. Your recent work closely matches my background.\n\nAre you accepting new students or assistants for the coming intake?\n\nBest regards,\n[Your name]`, attachment_reminder: "Verify official .edu email and attach CV." }] }, "Draft created");
    if (out?.created_drafts?.[0]) { S.draftId = out.created_drafts[0].id; S.view = "emails"; render(); }
    return;
  }
  if (a === "visa-cat") { S.cat = d.val; render(); return; }
  if (a === "visa-score") { S.score = Number(d.val); render(); return; }
  if (a === "visa-timer") { startTimer(); return; }
  if (a === "visa-stop") { stopTimer(); render(); return; }
  if (a === "visa-draw") { stopTimer(); await callTool("practice_visa_interview", { draw_next_question: true, category: S.cat }); return; }
});

document.addEventListener("input", (ev) => {
  const el = ev.target;
  if (el.dataset.bind && S.wizard) S.wizard.data[el.dataset.bind] = el.value;
});
document.addEventListener("change", (ev) => {
  const el = ev.target;
  if (el.dataset.bindVal && S.wizard) { S.wizard.data[el.dataset.bindVal] = el.value; return; }
  if (el.dataset.bindSelect && S.wizard) {
    const f = el.dataset.bindSelect;
    S.wizard.custom = S.wizard.custom || {};
    if (el.value === CUSTOM_SENTINEL) {
      S.wizard.custom[f] = true;
      const lvl = S.wizard.data.application_level || "graduate";
      const groups = f === "prior_education" ? PRIOR_GROUPS[lvl] : f === "target_us_program" ? GOAL_GROUPS[lvl] : f === "bachelor_major" ? MAJOR_GROUPS : GPA_GROUPS;
      if (isInGroups(groups, S.wizard.data[f])) S.wizard.data[f] = "";
      render();
      const inp = document.querySelector(`[data-bind="${f}"]`);
      if (inp) inp.focus();
    } else {
      S.wizard.custom[f] = false;
      S.wizard.data[f] = el.value;
      render();
    }
    return;
  }
  if (el.dataset.docStatus) {
    const x = T().documents.find((t) => t.id === el.dataset.docStatus);
    if (x) callTool("manage_applications", { documents: [{ id: x.id, title: x.title, bucket: x.bucket, status: el.value, university_id: x.university_id, file_ref: x.file_ref || "", notes: x.notes || "", requirement_level: x.requirement_level || "required", category: x.category || "general" }] });
    return;
  }
  if (el.dataset.bindCheck && S.wizard) S.wizard.data[el.dataset.bindCheck] = el.checked;
});
document.addEventListener("submit", async (ev) => {
  const f = ev.target.closest("[data-form]");
  if (!f) return;
  ev.preventDefault();
  const k = f.dataset.form;
  const v = Object.fromEntries(new FormData(f).entries());
  const id = f.dataset.id;
  if (k === "scan-unis") {
    Object.assign(S.disc, { query: v.query || "", major: v.major || "", season: v.season || "", state: v.state || "", busyU: true });
    render();
    await callTool("discover_universities_and_faculty", { mode: "universities", application_level: level(), query: S.disc.query, major_or_topic: S.disc.major, season: S.disc.season || null, state: S.disc.state, limit: 6 });
    S.disc.busyU = false;
    render();
  }
  if (k === "scan-profs") {
    Object.assign(S.disc, { uni: v.uni, topic: v.topic, busyP: true });
    render();
    await callTool("discover_universities_and_faculty", { mode: "professors", application_level: "graduate", university_for_professors: v.uni, major_or_topic: v.topic, limit: 6 });
    S.disc.busyP = false;
    render();
  }
  if (k === "add-school") { await callTool("manage_applications", { universities: [{ name: v.name, program: v.program, term: P()?.target_term || "Fall 2027", phase: "prep", priority_deadline: v.priority_deadline || null, final_deadline: v.final_deadline || null, generate_requirements: true }] }, "School added"); S.addSchoolOpen = false; render(); }
  if (k === "add-task") await callTool("manage_applications", { tasks: [{ title: v.title, due_date: v.due_date || null, priority: v.priority, status: "open", phase: "prep" }] }, "Task added");
  if (k === "save-draft") await callTool("manage_communications", { edit_drafts: [{ id, recipient_name: v.recipient_name, subject: v.subject, body: v.body }] }, "Saved — approval reset");
  if (k === "save-visa" && S.question) {
    await callTool("practice_visa_interview", { save_answers: [{ category: S.question.category, question: S.question.question, user_answer: v.user_answer, readiness_score: S.score }], draw_next_question: false }, "Answer saved");
    stopTimer();
    S.question = null;
    render();
  }
});

/* ================= boot ================= */
render();
(async () => {
  try {
    await app.connect();
    const caps = app.getHostCapabilities() || {};
    S.canCallTools = caps.serverTools !== false;
    S.canSendMessage = !!caps.message;
    S.canOpenLinks = !!caps.openLinks;
    applyHostContext(app.getHostContext());
    S.status = S.ws ? "Synced with server" : "Connected — ready";
    render();
  } catch (err) {
    S.status = "Standalone preview";
    render();
  }
})();
