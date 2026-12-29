import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

const TABS = [
  { id: "overview", label: "Overview" },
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
};

const app = new App({ name: "Grad & Visa Command Center", version: "0.4.0" }, {});

function esc(val) {
  return String(val ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function pill(val) {
  const safe = esc(val || "unknown");
  return `<span class="pill ${safe}">${safe.replaceAll("_", " ")}</span>`;
}

function showToast(msg, kind = "info") {
  const el = document.getElementById("toastBox");
  if (!el) return;
  el.textContent = msg;
  el.className = `toast show ${kind}`;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    el.className = "toast";
  }, 4200);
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

function routeLabel(route) {
  const map = {
    direct_university_rep: "Direct via University Representative",
    professor_ra_ta_ga: "Through Professors (RA/TA/GA)",
    hybrid_both: "Hybrid (Both Rep & Professors)",
    auto_recommend: "Auto-Recommend",
  };
  return map[route] || route || "—";
}

function renderProfileSetupCard() {
  const prof = state.workspace?.student_profile || state.workspace?.overview?.student_profile || null;
  const needSetup = state.workspace?.onboarding_required ?? !prof?.onboarding_completed;
  if (!needSetup && !state.editingProfile && prof) {
    let roles = prof.eligible_roles || [];
    if (!roles.length && prof.eligible_roles_json) {
      try { roles = JSON.parse(prof.eligible_roles_json); } catch { roles = []; }
    }
    return `
      <div class="card">
        <div class="item-head">
          <div>
            <strong>Student Setup Profile:</strong> ${esc(prof.bachelor_degree)} &rarr; ${esc(prof.target_us_master_program)} (${esc(prof.target_term)})
            <div class="muted">Course type: ${esc(prof.course_type)} · Route: <strong>${esc(routeLabel(prof.application_route))}</strong> · Recommended: ${esc(routeLabel(prof.recommended_route))}</div>
          </div>
          ${state.canCallTools ? `<button type="button" class="btn btn-ghost" data-action="profile-edit-open">Edit Setup Profile</button>` : ""}
        </div>
        ${roles.length ? `<div class="actions" style="margin-top:6px"><span class="muted">Eligible roles:</span> ${roles.map((r) => `<span class="pill ready">${esc(r)}</span>`).join("")}</div>` : ""}
        ${prof.route_guidance ? `<div class="muted" style="margin-top:6px">${esc(prof.route_guidance)}</div>` : ""}
      </div>
    `;
  }
  const p = prof || {};
  return `
    <div class="card">
      <div class="item-head">
        <h2 style="margin:0">Initial Setup &amp; Route Eligibility</h2>
        ${!needSetup ? `<button type="button" class="btn btn-ghost" data-action="profile-edit-cancel">Cancel</button>` : ""}
      </div>
      <p class="muted" style="margin:0 0 8px">Tell us your completed bachelor's degree, target U.S. Master's course, and whether you want to apply directly with a university representative or through professors for eligible RA/TA/GA assistantship roles.</p>
      <form id="profileForm">
        <div class="form-grid">
          <input name="bachelor_degree" value="${esc(p.bachelor_degree || "")}" placeholder="Completed Bachelor's degree (e.g. B.Sc. CS, BBA)" required />
          <input name="bachelor_major" value="${esc(p.bachelor_major || "")}" placeholder="Major / specialization (optional)" />
          <input name="target_us_master_program" value="${esc(p.target_us_master_program || "")}" placeholder="Target U.S. Master's course (e.g. MS Data Science)" required />
          <input name="target_term" value="${esc(p.target_term || "Fall 2027")}" placeholder="Intake term (e.g. Fall 2027)" />
          <select name="course_type">
            <option value="thesis_research" ${p.course_type === "thesis_research" ? "selected" : ""}>Thesis / Research track</option>
            <option value="coursework_professional" ${p.course_type === "coursework_professional" ? "selected" : ""}>Coursework / Professional track</option>
            <option value="either_unsure" ${!p.course_type || p.course_type === "either_unsure" ? "selected" : ""}>Open / Unsure</option>
          </select>
          <select name="application_route">
            <option value="auto_recommend" selected>Auto-recommend based on eligibility</option>
            <option value="direct_university_rep" ${p.application_route === "direct_university_rep" ? "selected" : ""}>Direct with university representative</option>
            <option value="professor_ra_ta_ga" ${p.application_route === "professor_ra_ta_ga" ? "selected" : ""}>Through professors (RA/TA/GA)</option>
            <option value="hybrid_both" ${p.application_route === "hybrid_both" ? "selected" : ""}>Hybrid (both)</option>
          </select>
          <input name="gpa_or_percentage" value="${esc(p.gpa_or_percentage || "")}" placeholder="GPA or % (optional)" />
          <input name="research_or_work_experience" value="${esc(p.research_or_work_experience || "")}" placeholder="Research / work experience (optional)" />
        </div>
        <label class="muted" style="display:flex;align-items:center;gap:6px;margin-bottom:8px">
          <input type="checkbox" name="reseed_quickstart" style="width:auto" ${needSetup ? "checked" : ""} />
          Tailor the 9 quickstart schools, drafts, tasks &amp; visa Q&amp;A to this profile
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
    ? `<div class="banner"><strong>Priority Funding Cutoff Alert (Dec 1, 2026):</strong> ${cutoffSchools.map((u) => esc(u.name)).join(", ")} — confirm funding &amp; LOR deadlines early.</div>`
    : "";

  const emptyCta =
    t.universities.length === 0
      ? `<div class="card"><h2>Get Started Quickly</h2><p class="muted">Load 9 Fall 2027 target schools, 3 starter email drafts, 13 Admissions/Visa documents, 5 tasks, 1 reply template, and 2 F-1 visa Q&amp;As in one click.</p><button type="button" class="btn" data-action="seed-quickstart">Load Fall 2027 Quickstart Defaults</button></div>`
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
      <h2>Progress by Phase</h2>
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
      <h2>Target Universities (${unis.length})</h2>
      ${unis.length ? `<table><thead><tr><th>School &amp; Program</th><th>Phase</th><th>Deadlines</th><th>Funding</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table>` : `<p class="empty">No universities yet. Click "Load Quickstart" or add one below.</p>`}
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
      <h2>New Email Draft</h2>
      <form id="draftCreateForm">
        <div class="form-grid">
          <input name="recipient_name" placeholder="Recipient name" required />
          <select name="recipient_role">
            <option value="professor">professor</option>
            <option value="recommender">recommender</option>
            <option value="admissions">admissions</option>
          </select>
          <input name="subject" placeholder="Email subject" required />
          <input name="attachment_reminder" placeholder="Attachment reminder" />
        </div>
        <textarea name="body" placeholder="Write concise draft (120–180 words for cold outreach)..." required></textarea>
        <div class="row-actions"><button type="submit" class="btn">Create Draft</button></div>
      </form>
    </div>` : ""}
  `;
}

function renderDocuments() {
  const docs = tables().documents;
  const renderBucket = (bucket, title) => {
    const items = docs.filter((d) => d.bucket === bucket);
    return `
      <div class="card">
        <h2>${esc(title)} (${items.length})</h2>
        ${items.length ? items.map((d) => `
          <div class="item-card">
            <div class="item-head">
              <div><strong>${esc(d.title)}</strong>${d.notes ? `<div class="muted">${esc(d.notes)}</div>` : ""}</div>
              ${state.canCallTools
                ? `<select style="width:auto" data-action="doc-status" data-id="${esc(d.id)}">${DOC_STATUSES.map((s) => `<option value="${s}" ${d.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>`
                : pill(d.status)}
            </div>
          </div>
        `).join("") : `<p class="empty">No documents in this packet yet.</p>`}
      </div>
    `;
  };

  return `
    <div class="grid-2">
      ${renderBucket("admissions", "Admissions Packet")}
      ${renderBucket("visa", "F-1 Visa Packet")}
    </div>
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

  const profileForm = document.getElementById("profileForm");
  if (profileForm) profileForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(profileForm);
    const reseed = Boolean(fd.get("reseed_quickstart"));
    const res = await callGroupedTool("manage_applications", {
      profile: {
        bachelor_degree: String(fd.get("bachelor_degree") || ""),
        bachelor_major: String(fd.get("bachelor_major") || ""),
        target_us_master_program: String(fd.get("target_us_master_program") || ""),
        target_term: String(fd.get("target_term") || "Fall 2027"),
        course_type: String(fd.get("course_type") || "either_unsure"),
        application_route: String(fd.get("application_route") || "auto_recommend"),
        gpa_or_percentage: String(fd.get("gpa_or_percentage") || ""),
        research_or_work_experience: String(fd.get("research_or_work_experience") || ""),
      },
      force_reset_quickstart: reseed,
    }, "Saving setup profile...");
    if (res) {
      state.editingProfile = false;
      showToast("Setup profile saved & application route tailored.", "ok");
      render();
    }
  });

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
    if (res) showToast("Draft created (awaiting approval).", "ok");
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
  }, "Loading Fall 2027 quickstart defaults...");
  if (res) {
    const seeded = res?.structuredContent?.quickstart?.seeded;
    showToast(
      seeded
        ? "Loaded Fall 2027 quickstart defaults (9 schools, 3 drafts, 13 docs, 5 tasks, 2 visa Q&As)."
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
