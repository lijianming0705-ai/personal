import { api, ApiError } from "./api.js";
import { t, getLocale, setLocale, applyTranslations } from "./i18n.js";
import {
  initDialogs,
  initAccessibleForms,
  openModal,
  closeModal,
  validateFormAccessible,
  resetFormValidation,
  showToast,
} from "./dialogs.js";
import { WorkflowViz } from "./workflow-viz.js";
import { DecisionChainViz } from "./chain-viz.js";

function escapeHtml(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

const state = {
  status: null,
  profile: null,
  countdown: null,
  energy: { logs: [], summary: {} },
  projects: [],
  currentProjectId: null,
  bundle: null, // { project, stages, checklist_items, documents, qa_archive, workflow, risks, decisions }
  selectedStageNum: 1,
  activeTab: "checklist",
  docsFilterStage: "",
  qaFilterText: "",
  ragResults: null,
  activeDecision: null,
};

let workflowViz = null;
let chainViz = null;

function byId(id) {
  return document.getElementById(id);
}

/* -------------------------------------------------------------------------
 * Accessible Tabs (role="tablist" + hidden="until-found" + beforematch)
 * ------------------------------------------------------------------------- */
function activateTab(tabKey, { focusTab = false } = {}) {
  state.activeTab = tabKey;
  const tablist = byId("workbenchTablist");
  if (!tablist) return;
  const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
  const panels = Array.from(document.querySelectorAll('#tabpanelsStack > [role="tabpanel"]'));

  for (const tab of tabs) {
    const isSel = tab.getAttribute("data-tab") === tabKey;
    tab.setAttribute("aria-selected", String(isSel));
    tab.setAttribute("tabindex", isSel ? "0" : "-1");
    if (isSel) {
      tab.scrollIntoView({ block: "nearest", inline: "nearest" });
      if (focusTab) tab.focus();
    }
  }

  for (const panel of panels) {
    const matches = panel.id === `panel-${tabKey}`;
    if (matches) {
      panel.removeAttribute("hidden");
      panel.setAttribute("tabindex", "0");
    } else {
      panel.setAttribute("hidden", "until-found");
      panel.removeAttribute("tabindex");
    }
  }

  if (tabKey === "workflow" && workflowViz) {
    workflowViz.scheduleEdgeRedraw();
  } else if (tabKey === "riskDecision" && chainViz) {
    chainViz.scheduleEdgeRedraw();
  }
}

function setupTabs() {
  const tablist = byId("workbenchTablist");
  const stack = byId("tabpanelsStack");
  if (!tablist || !stack) return;

  const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));

  tablist.addEventListener("click", (e) => {
    const btn = e.target.closest('[role="tab"]');
    if (!btn) return;
    activateTab(btn.getAttribute("data-tab"));
  });

  tablist.addEventListener("keydown", (e) => {
    const current = e.target.closest('[role="tab"]');
    if (!current) return;
    const idx = tabs.indexOf(current);
    if (idx < 0) return;

    let nextIdx = -1;
    if (e.key === "ArrowRight") {
      nextIdx = (idx + 1) % tabs.length;
    } else if (e.key === "ArrowLeft") {
      nextIdx = (idx - 1 + tabs.length) % tabs.length;
    } else if (e.key === "Home") {
      nextIdx = 0;
    } else if (e.key === "End") {
      nextIdx = tabs.length - 1;
    }

    if (nextIdx >= 0) {
      e.preventDefault();
      const targetTab = tabs[nextIdx];
      activateTab(targetTab.getAttribute("data-tab"), { focusTab: true });
    }
  });

  // Feature-detect beforematch for hidden="until-found" browser find-in-page
  if ("onbeforematch" in HTMLElement.prototype) {
    stack.addEventListener("beforematch", (e) => {
      const panel = e.target.closest('[role="tabpanel"]');
      if (!panel) return;
      const tabKey = panel.id.replace(/^panel-/, "");
      activateTab(tabKey);
    });
  }
}

/* -------------------------------------------------------------------------
 * Header & Telemetry Rendering
 * ------------------------------------------------------------------------- */
function renderHeader() {
  const c = state.countdown || {};
  const daysRem = Number(c.days_remaining ?? 5000).toLocaleString();
  const pct = Number(c.pct_elapsed ?? 0).toFixed(1);
  const countdownEl = byId("countdownPillValue");
  if (countdownEl) {
    countdownEl.textContent = t("header.daysRemaining", { days: daysRem, pct });
  }

  const es = (state.energy && state.energy.summary) || {};
  const score = es.composite_energy_score != null ? Math.round(es.composite_energy_score) : "--";
  const modeKey = es.recommended_mode || "steady_maintain";
  const energyEl = byId("energyPillValue");
  if (energyEl) {
    energyEl.textContent = t("header.energyValue", {
      score,
      mode: t(`energy.mode.${modeKey}`),
    });
  }

  const focusEl = byId("focusPillValue");
  if (focusEl) {
    focusEl.textContent = t("header.focusValue", {
      active: c.active_projects_count ?? 0,
      max: c.max_active_projects ?? 3,
    });
  }

  const st = state.status || {};
  const engineDot = byId("engineStatusDot");
  const engineEl = byId("enginePillValue");
  if (engineDot) {
    engineDot.classList.toggle("is-fallback", !st.agy_available || st.mode !== "antigravity_cli");
  }
  if (engineEl) {
    const modeLabel = st.agy_available && st.mode !== "local_demo" ? "agy" : "local";
    engineEl.textContent = `${modeLabel} · ${st.model || "gemini-4-neon-high"}`;
  }
}

/* -------------------------------------------------------------------------
 * Project Strip & Hero + 6-Stage Stepper
 * ------------------------------------------------------------------------- */
function renderProjectStrip() {
  const strip = byId("projectStrip");
  if (!strip) return;
  if (!state.projects.length) {
    strip.innerHTML = "";
    return;
  }
  strip.innerHTML = state.projects
    .map((p) => {
      const isCur = p.id === state.currentProjectId;
      return `
        <button
          type="button"
          class="project-chip"
          data-project-id="${escapeHtml(p.id)}"
          aria-current="${isCur ? "true" : "false"}"
        >
          <span>${escapeHtml(p.title)}</span>
          <span class="project-chip-stage">S${escapeHtml(p.current_stage)} · ${escapeHtml(t(`project.status.${p.status}`))}</span>
        </button>
      `;
    })
    .join("");
}

function renderProjectHero() {
  const emptyEl = byId("emptyState");
  const shellEl = byId("workbenchShell");
  const bundle = state.bundle;

  if (!bundle || !bundle.project) {
    if (emptyEl) emptyEl.hidden = false;
    if (shellEl) shellEl.hidden = true;
    const desc = byId("emptyStateDesc");
    if (desc) {
      desc.textContent = t("project.emptyBody", {
        max: state.countdown?.max_active_projects ?? 3,
      });
    }
    return;
  }

  if (emptyEl) emptyEl.hidden = true;
  if (shellEl) shellEl.hidden = false;

  const p = bundle.project;
  byId("projectTitle").textContent = p.title;
  byId("projectVision").textContent = p.vision;

  const notDoEl = byId("projectNotDo");
  if (p.not_do_list && p.not_do_list.trim()) {
    notDoEl.hidden = false;
    notDoEl.textContent = `${t("project.notDoPrefix")} ${p.not_do_list}`;
  } else {
    notDoEl.hidden = true;
  }

  const statusClass =
    p.status === "completed"
      ? "status-green"
      : p.status === "paused"
        ? "status-amber"
        : "status-neutral";
  const statusIcon = p.status === "completed" ? "✓" : p.status === "paused" ? "⏸" : "●";

  byId("projectBadges").innerHTML = `
    <span class="status-badge ${statusClass}">
      <span aria-hidden="true">${statusIcon}</span>
      <span>${escapeHtml(t(`project.status.${p.status}`))}</span>
    </span>
    <span class="status-badge status-neutral">${escapeHtml(t("project.targetDays", { days: p.target_days }))}</span>
    <span class="status-badge status-neutral">${escapeHtml(t(`project.energyReq.${p.energy_requirement || "medium"}`))}</span>
  `;

  const toggleBtn = byId("toggleProjectStatusBtn");
  if (toggleBtn) {
    if (p.status === "active") {
      toggleBtn.hidden = false;
      toggleBtn.textContent = t("project.pauseBtn");
    } else if (p.status === "paused") {
      toggleBtn.hidden = false;
      toggleBtn.textContent = t("project.activateBtn");
    } else {
      toggleBtn.hidden = true;
    }
  }

  const advBtn = byId("advanceStageBtn");
  if (advBtn) {
    if (p.status === "completed") {
      advBtn.disabled = true;
      advBtn.textContent = t("stepper.completedBadge");
    } else if (Number(p.current_stage) >= 6) {
      advBtn.disabled = false;
      advBtn.textContent = t("stepper.completeBtn");
    } else {
      advBtn.disabled = false;
      advBtn.textContent = t("stepper.advanceBtn");
    }
  }

  // Render 6-Stage Stepper
  const stages = bundle.stages || [];
  const stepper = byId("stageStepper");
  stepper.innerHTML = stages
    .map((s) => {
      const isCur = Number(s.stage_num) === Number(p.current_stage);
      const isPassed =
        Number(s.stage_num) < Number(p.current_stage) || p.status === "completed";
      const isViewed = Number(s.stage_num) === Number(state.selectedStageNum);
      return `
        <li>
          <button
            type="button"
            class="stage-step ${isCur ? "is-current" : ""} ${isPassed ? "is-passed" : ""}"
            data-stage-num="${s.stage_num}"
            aria-current="${isViewed ? "step" : "false"}"
          >
            <div class="stage-step-top">
              <span>${escapeHtml(t("stepper.stageLabel", { num: s.stage_num }))}</span>
              <span>${escapeHtml(Math.round(s.readiness_pct))}%</span>
            </div>
            <div class="stage-step-name">${escapeHtml(t(`stage.${s.stage_num}`))}</div>
            <div class="stage-step-meta">${escapeHtml(t("stepper.gates", { passed: s.critical_gates_passed, total: s.critical_gates_total }))}</div>
          </button>
        </li>
      `;
    })
    .join("");
}

/* -------------------------------------------------------------------------
 * Tab 1: Checklist & Blindspots
 * ------------------------------------------------------------------------- */
function populateStageSelects() {
  const stageOpts = [1, 2, 3, 4, 5, 6]
    .map((n) => `<option value="${n}">Stage ${n} · ${escapeHtml(t(`stage.${n}`))}</option>`)
    .join("");

  const chkFilter = byId("checklistStageFilter");
  if (chkFilter) {
    chkFilter.innerHTML = stageOpts;
    chkFilter.value = String(state.selectedStageNum);
  }
  const mentorSel = byId("mentorStageSelect");
  if (mentorSel) {
    mentorSel.innerHTML = stageOpts;
    mentorSel.value = String(state.selectedStageNum);
  }
}

function renderChecklist() {
  const bundle = state.bundle;
  if (!bundle) return;
  const stageNum = Number(state.selectedStageNum || bundle.project.current_stage || 1);
  const stageObj = (bundle.stages || []).find((s) => Number(s.stage_num) === stageNum);

  const heading = byId("checklistHeading");
  if (heading) heading.textContent = t("checklist.title", { num: stageNum });

  const badge = byId("checklistReadinessBadge");
  if (badge && stageObj) {
    badge.textContent = t("checklist.readinessSummary", {
      pct: Math.round(stageObj.readiness_pct),
      passed: stageObj.critical_gates_passed,
      total: stageObj.critical_gates_total,
    });
    badge.className = `status-badge ${stageObj.gate_status === "passed" ? "status-green" : "status-amber"}`;
  }

  const listEl = byId("checklistItems");
  const items = stageObj ? stageObj.items || [] : [];
  listEl.innerHTML = items
    .map((item) => {
      const checked = Number(item.is_checked) === 1;
      const isBlocking = item.gate_severity === "BLOCKING" || Number(item.is_critical_gate) === 1;
      const sevClass = isBlocking ? "status-red" : "status-amber";
      const sevIcon = isBlocking ? "!" : "▲";
      const sevText = t(`checklist.severity.${isBlocking ? "BLOCKING" : "WARNING"}`);
      const typeText = t(`checklist.type.${item.check_type || "Do-Confirm"}`);

      return `
        <article class="checklist-card ${checked ? "is-checked" : ""}" data-item-id="${escapeHtml(item.id)}">
          <div class="checklist-top">
            <label class="checklist-check-wrap">
              <input type="checkbox" class="checklist-checkbox" ${checked ? "checked" : ""}>
              <span class="checklist-title">${item.code ? `<code>${escapeHtml(item.code)}</code> ` : ""}${escapeHtml(item.title)}</span>
            </label>
            <div class="checklist-badges">
              <span class="status-badge status-neutral">${escapeHtml(typeText)}</span>
              <span class="status-badge ${sevClass}">
                <span aria-hidden="true">${sevIcon}</span>
                <span>${escapeHtml(sevText)}</span>
              </span>
            </div>
          </div>
          ${item.guidance_tip ? `<p class="checklist-guidance">${escapeHtml(item.guidance_tip)}</p>` : ""}
          ${item.blindspot_trap ? `
            <details class="blindspot-details">
              <summary>${escapeHtml(t("checklist.blindspotLabel"))} ${escapeHtml(item.blindspot_trap.slice(0, 64))}</summary>
              <p>${escapeHtml(item.blindspot_trap)}</p>
              ${item.evidence_required ? `<p><strong>${escapeHtml(t("checklist.evidenceReqLabel"))}</strong> ${escapeHtml(item.evidence_required)}</p>` : ""}
            </details>
          ` : ""}
          <div class="checklist-evidence-row">
            <input
              type="text"
              class="checklist-evidence-input"
              value="${escapeHtml(item.evidence_note || "")}"
              aria-label="${escapeHtml(item.title)} evidence"
              aria-invalid="false"
              placeholder="${escapeHtml(t("checklist.evidencePlaceholder"))}"
            >
            <button type="button" class="btn btn-secondary btn-xs checklist-save-btn">${escapeHtml(t("checklist.saveBtn"))}</button>
          </div>
        </article>
      `;
    })
    .join("");
}

/* -------------------------------------------------------------------------
 * Tab 2: Super Mentor Q&A & Archive
 * ------------------------------------------------------------------------- */
function renderQaArchive() {
  const listEl = byId("qaArchiveList");
  const bundle = state.bundle;
  if (!listEl || !bundle) return;

  const q = (state.qaFilterText || "").trim().toLowerCase();
  const items = (bundle.qa_archive || []).filter((qa) => {
    if (!q) return true;
    return (
      (qa.question || "").toLowerCase().includes(q) ||
      (qa.answer || "").toLowerCase().includes(q)
    );
  });

  if (!items.length) {
    listEl.innerHTML = `<p class="empty-hint">${escapeHtml(t("mentor.archiveEmpty"))}</p>`;
    return;
  }

  listEl.innerHTML = items
    .map((qa) => {
      const cits = Array.isArray(qa.citations) ? qa.citations : [];
      return `
        <article class="archive-card" data-qa-id="${escapeHtml(qa.id)}">
          <div class="archive-card-head">
            <div>
              <span class="status-badge status-neutral">Stage ${escapeHtml(qa.stage_num)} · ${escapeHtml(qa.model || "mentor")}</span>
              <div class="archive-question">${escapeHtml(qa.question)}</div>
            </div>
            <button type="button" class="btn btn-danger btn-xs qa-delete-btn" data-qa-id="${escapeHtml(qa.id)}">${escapeHtml(t("mentor.deleteQa"))}</button>
          </div>
          <div class="archive-answer">${escapeHtml(qa.answer)}</div>
          ${cits.length ? `
            <div class="citations-strip">
              ${cits.slice(0, 5).map((c) => `<span class="citation-chip">${escapeHtml(c.citation || `${c.source_id}:${c.chunk_id || ""}`)}</span>`).join("")}
            </div>
          ` : ""}
        </article>
      `;
    })
    .join("");
}

/* -------------------------------------------------------------------------
 * Tab 3: Stage Docs & Global Hybrid RAG
 * ------------------------------------------------------------------------- */
function renderDocuments() {
  const listEl = byId("documentsList");
  const bundle = state.bundle;
  if (!listEl || !bundle) return;

  const filter = state.docsFilterStage;
  const docs = (bundle.documents || []).filter((d) => {
    if (filter === "") return true;
    return String(d.stage_num) === String(filter);
  });

  if (!docs.length) {
    listEl.innerHTML = `<p class="empty-hint">—</p>`;
    return;
  }

  listEl.innerHTML = docs
    .map((d) => {
      const excerpt = String(d.content || "").slice(0, 140);
      const isGlobal = d.stage_num === 0 || !d.project_id;
      return `
        <article class="doc-card" data-doc-id="${escapeHtml(d.id)}">
          <div class="rag-hit-head">
            <span class="status-badge status-neutral">${isGlobal ? "Stage 0 · Global" : `Stage ${escapeHtml(d.stage_num)}`} · ${escapeHtml(d.doc_type)}</span>
            <span class="kv-label">${escapeHtml(d.word_count || 0)} chars</span>
          </div>
          <div class="doc-card-title">${escapeHtml(d.title)}</div>
          <p class="doc-card-excerpt">${escapeHtml(excerpt)}${(d.content || "").length > 140 ? "…" : ""}</p>
          <div class="doc-card-foot">
            <span class="kv-label"><code>${escapeHtml(d.id)}</code></span>
            <div class="section-actions">
              <button type="button" class="btn btn-secondary btn-xs doc-edit-btn" data-doc-id="${escapeHtml(d.id)}">${escapeHtml(t("docs.editDoc"))}</button>
              <button type="button" class="btn btn-danger btn-xs doc-del-btn" data-doc-id="${escapeHtml(d.id)}">${escapeHtml(t("docs.deleteDoc"))}</button>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderRagResults() {
  const el = byId("ragResultsList");
  if (!el) return;
  if (!state.ragResults) {
    el.innerHTML = "";
    return;
  }
  const hits = state.ragResults.results || [];
  if (!hits.length) {
    el.innerHTML = `<p class="empty-hint">${escapeHtml(t("docs.ragEmpty"))}</p>`;
    return;
  }

  el.innerHTML = hits
    .map((hit) => {
      const stype = hit.source_type || "doc";
      const badgeLabel = t(`docs.sourceType.${stype}`);
      return `
        <article class="rag-hit-card">
          <div class="rag-hit-head">
            <div class="section-actions">
              <span class="status-badge status-neutral">[${escapeHtml(badgeLabel)}]</span>
              <strong>${escapeHtml(hit.title)}</strong>
              <span class="citation-chip">${escapeHtml(hit.citation || `[${hit.source_id}:${hit.chunk_id}#L${hit.line_start}-L${hit.line_end}]`)}</span>
            </div>
            <span class="kv-label">Score ${escapeHtml(Number(hit.score || 0).toFixed(3))}</span>
          </div>
          <p class="rag-hit-excerpt">${escapeHtml(hit.excerpt || "")}</p>
        </article>
      `;
    })
    .join("");
}

/* -------------------------------------------------------------------------
 * Tab 5: Risks & Decision Fusion + History
 * ------------------------------------------------------------------------- */
function renderRisks() {
  const listEl = byId("riskList");
  const bundle = state.bundle;
  if (!listEl || !bundle) return;
  const risks = bundle.risks || [];

  if (!risks.length) {
    listEl.innerHTML = `<p class="empty-hint">${escapeHtml(t("risk.empty"))}</p>`;
    return;
  }

  listEl.innerHTML = risks
    .map((r) => {
      const sev = r.severity || "watch";
      const sevClass = sev === "red" ? "status-red" : sev === "amber" ? "status-amber" : "status-neutral";
      const sevIcon = sev === "red" ? "●" : sev === "amber" ? "▲" : "i";
      const acked = Number(r.acknowledged) === 1;
      const cits = Array.isArray(r.citations) ? r.citations : [];

      return `
        <article class="risk-card ${acked ? "is-acked" : ""}" data-risk-id="${escapeHtml(r.id)}">
          <div class="risk-card-head">
            <span class="status-badge ${sevClass}">
              <span aria-hidden="true">${sevIcon}</span>
              <span>${escapeHtml(t(`risk.severity.${sev}`))} · ${escapeHtml(r.category)}</span>
            </span>
            <button type="button" class="btn btn-secondary btn-xs risk-ack-btn" data-risk-id="${escapeHtml(r.id)}" data-acked="${acked ? "1" : "0"}">
              ${escapeHtml(acked ? t("risk.unackBtn") : t("risk.ackBtn"))}
            </button>
          </div>
          <div class="risk-card-title">${escapeHtml(r.title)}</div>
          <p class="checklist-guidance">${escapeHtml(r.description)}</p>
          <p class="checklist-guidance"><strong>→</strong> ${escapeHtml(r.recommendation)}</p>
          ${cits.length ? `
            <div class="risk-citations">
              <div class="kv-label">${escapeHtml(t("risk.citationsHead"))}</div>
              ${cits.map((c) => `<div><code>${escapeHtml(c.citation || c.source_id || "")}</code> ${escapeHtml(c.excerpt || c.title || "")}</div>`).join("")}
            </div>
          ` : ""}
        </article>
      `;
    })
    .join("");
}

function renderDecisionOutcome(dec) {
  const chainSection = byId("chainVizSection");
  const outcomeBox = byId("decisionOutcomeBox");
  const gateBadges = byId("decisionGateBadges");
  if (!dec) {
    if (chainSection) chainSection.hidden = true;
    if (outcomeBox) outcomeBox.hidden = true;
    return;
  }

  state.activeDecision = dec;
  if (chainSection) chainSection.hidden = false;

  const doorType = dec.door_type || "TYPE_2_REVERSIBLE";
  const doorClass = doorType === "TYPE_1_IRREVERSIBLE" ? "status-red" : "status-green";
  const doorIcon = doorType === "TYPE_1_IRREVERSIBLE" ? "!" : "⇄";

  if (gateBadges) {
    gateBadges.innerHTML = `
      <span class="status-badge ${doorClass}">
        <span aria-hidden="true">${doorIcon}</span>
        <span>${escapeHtml(t(`decision.door.${doorType}`))}</span>
      </span>
      ${dec.vetoed_by_floor ? `<span class="status-badge status-red"><span aria-hidden="true">!</span><span>${escapeHtml(t("decision.vetoBadge"))}</span></span>` : ""}
    `;
  }

  if (chainViz && dec.decision_chain) {
    chainViz.setChain(dec.decision_chain, dec);
  }

  const dPayload = dec.decision || {};
  const matrix = dPayload.matrix || {};
  const ranking = Array.isArray(matrix.ranking) ? matrix.ranking : [];
  const roi = dPayload.risk_roi || {};
  const actionPlan = Array.isArray(dPayload.action_plan) ? dPayload.action_plan : [];
  const stopLoss = Array.isArray(dec.stop_loss_gates) ? dec.stop_loss_gates : [];

  if (outcomeBox) {
    outcomeBox.hidden = false;
    outcomeBox.innerHTML = `
      <div class="section-head">
        <div>
          <span class="kv-label">${escapeHtml(t("decision.verdictTitle"))}</span>
          <h3 class="section-title">${escapeHtml(dec.recommended_option || dec.title || "")}</h3>
        </div>
        <span class="status-badge status-neutral">${escapeHtml(t("decision.confidence"))}: ${escapeHtml(dec.confidence ?? 0)}%</span>
      </div>
      <p class="checklist-guidance">${escapeHtml(dec.verdict || "")}</p>
      ${ranking.length ? `
        <div>
          <div class="inspector-subhead">${escapeHtml(t("decision.matrixTitle"))}</div>
          <div class="docs-grid">
            ${ranking.map((r, idx) => `
              <div class="doc-card">
                <div class="rag-hit-head">
                  <strong>#${idx + 1} ${escapeHtml(r.name)}</strong>
                  <span class="status-badge ${r.vetoed_by_floor ? "status-red" : idx === 0 ? "status-green" : "status-neutral"}">${escapeHtml(Number(r.total_score || 0).toFixed(1))}</span>
                </div>
              </div>
            `).join("")}
          </div>
        </div>
      ` : ""}
      ${(actionPlan.length || stopLoss.length) ? `
        <div>
          <div class="inspector-subhead">${escapeHtml(t("decision.actionPlanTitle"))}</div>
          <ul class="inspector-list">
            ${actionPlan.map((a) => `<li><strong>${escapeHtml(a.step || "")}</strong>${a.timeframe ? ` (${escapeHtml(a.timeframe)})` : ""}${a.deliverable ? ` — ${escapeHtml(a.deliverable)}` : ""}</li>`).join("")}
            ${stopLoss.map((s) => `<li><strong>Stop-Loss:</strong> ${escapeHtml(typeof s === "string" ? s : JSON.stringify(s))}</li>`).join("")}
          </ul>
        </div>
      ` : ""}
      ${roi.posture ? `<p class="kv-label">${escapeHtml(t("decision.roiTitle"))}: ${escapeHtml(roi.posture)} (ROI ${escapeHtml(roi.roi_index ?? "—")})</p>` : ""}
    `;
  }
}

function renderDecisionHistory() {
  const listEl = byId("decisionHistoryList");
  const bundle = state.bundle;
  if (!listEl || !bundle) return;
  const items = bundle.decisions || [];

  if (!items.length) {
    listEl.innerHTML = `<p class="empty-hint">${escapeHtml(t("decision.historyEmpty"))}</p>`;
    return;
  }

  listEl.innerHTML = items
    .map((d) => `
      <button type="button" class="history-item-btn" data-decision-id="${escapeHtml(d.id)}">
        <div>
          <strong>${escapeHtml(d.recommended_option || d.title)}</strong>
          <div class="kv-label">${escapeHtml(d.prompt.slice(0, 96))}</div>
        </div>
        <div class="section-actions">
          <span class="status-badge ${d.door_type === "TYPE_1_IRREVERSIBLE" ? "status-red" : "status-neutral"}">${escapeHtml(d.door_type === "TYPE_1_IRREVERSIBLE" ? "Type 1" : "Type 2")}</span>
          <span class="status-badge status-neutral">${escapeHtml(d.confidence)}%</span>
        </div>
      </button>
    `)
    .join("");
}

/* -------------------------------------------------------------------------
 * Full Bundle Reload
 * ------------------------------------------------------------------------- */
async function refreshGlobalState() {
  const [status, countdownRes, energyRes, projRes] = await Promise.all([
    api.getStatus(),
    api.getProfileCountdown(),
    api.getEnergy(14),
    api.listProjects(),
  ]);
  state.status = status;
  state.profile = countdownRes.profile;
  state.countdown = countdownRes.countdown;
  state.energy = energyRes;
  state.projects = projRes.items || [];

  if (state.profile && state.profile.locale && state.profile.locale !== getLocale()) {
    setLocale(state.profile.locale);
  }
  renderHeader();
  renderProjectStrip();
}

async function selectProject(projectId) {
  state.currentProjectId = projectId;
  if (!projectId) {
    state.bundle = null;
    renderProjectStrip();
    renderProjectHero();
    return;
  }
  const bundle = await api.getProject(projectId);
  state.bundle = bundle;
  state.selectedStageNum = Number(bundle.project?.current_stage || 1);
  byId("stageGateAlert").hidden = true;

  renderProjectStrip();
  renderProjectHero();
  populateStageSelects();
  renderChecklist();
  renderQaArchive();
  renderDocuments();
  if (workflowViz) workflowViz.setWorkflow(bundle.workflow);
  renderRisks();
  renderDecisionHistory();
  if (bundle.decisions && bundle.decisions.length) {
    renderDecisionOutcome(bundle.decisions[0]);
  } else {
    renderDecisionOutcome(null);
  }
}

async function boot() {
  initDialogs();
  initAccessibleForms();
  setupTabs();

  workflowViz = new WorkflowViz(byId("workflowRoot"), {
    onQuickStatus: async (node, newStatus) => {
      try {
        const res = await api.patchWorkflowNode(node.id, { status: newStatus });
        state.bundle.workflow = res.workflow;
        workflowViz.setWorkflow(res.workflow);
        showToast(t("toast.saved"), "success");
      } catch (err) {
        showToast(t("toast.error", { msg: err.detail || err.message }), "error");
      }
    },
    onEditNode: (node) => openWorkflowNodeDialog(node),
    onDeleteNode: async (node) => {
      try {
        const res = await api.deleteWorkflowNode(node.id);
        state.bundle.workflow = res.workflow;
        workflowViz.setWorkflow(res.workflow);
        showToast(t("toast.saved"), "success");
      } catch (err) {
        showToast(t("toast.error", { msg: err.detail || err.message }), "error");
      }
    },
  });

  chainViz = new DecisionChainViz(byId("chainVizSection"));

  try {
    await refreshGlobalState();
    const preferred =
      state.projects.find((p) => p.status === "active") || state.projects[0];
    await selectProject(preferred ? preferred.id : null);
  } catch (err) {
    showToast(t("toast.error", { msg: err.detail || err.message }), "error");
  }

  bindEvents();
}

/* -------------------------------------------------------------------------
 * Modal Openers & Handlers
 * ------------------------------------------------------------------------- */
function openProfileDialog() {
  const form = byId("profileForm");
  resetFormValidation(form);
  const p = state.profile || {};
  byId("profDisplayName").value = p.display_name || "Explorer";
  byId("profHorizonTitle").value = p.horizon_title || "5000 Days Intentional Horizon";
  byId("profStartDate").value = p.horizon_start_date || new Date().toISOString().slice(0, 10);
  byId("profHorizonDays").value = p.horizon_days ?? 5000;
  byId("profDeepWork").value = p.daily_deep_work_budget_hours ?? 4.0;
  byId("profMaxProjects").value = p.max_active_projects ?? 3;
  openModal("profileModal");
}

function openEnergyDialog() {
  const form = byId("energyForm");
  resetFormValidation(form);
  const logs = state.energy?.logs || [];
  const latest = logs[0];
  if (latest) {
    byId("engPhysical").value = latest.physical_energy;
    byId("engFocus").value = latest.mental_focus;
    byId("engCalm").value = latest.emotional_calm;
    byId("engSleep").value = latest.sleep_hours;
    byId("engLoad").value = latest.cognitive_load;
    byId("engDeepWork").value = latest.deep_work_hours;
    byId("engMood").value = latest.mood_tag || "steady";
  }
  byId("engNotes").value = "";
  byId("energyRecentList").innerHTML = logs
    .slice(0, 5)
    .map(
      (l) => `
      <div class="energy-log-row">
        <span>${escapeHtml(l.log_date)} · ${escapeHtml(l.mood_tag)}</span>
        <span>P:${escapeHtml(l.physical_energy)} F:${escapeHtml(l.mental_focus)} C:${escapeHtml(l.emotional_calm)} Sleep:${escapeHtml(l.sleep_hours)}h Load:${escapeHtml(l.cognitive_load)}</span>
      </div>
    `
    )
    .join("");
  openModal("energyModal");
}

function openProjectDialog(project = null) {
  const form = byId("projectForm");
  resetFormValidation(form);
  const titleEl = byId("projectModalTitle");
  const starterRow = byId("prjStarterRow");
  if (project) {
    titleEl.textContent = t("projectModal.titleEdit");
    byId("prjEditId").value = project.id;
    byId("prjTitle").value = project.title || "";
    byId("prjVision").value = project.vision || "";
    byId("prjNotDo").value = project.not_do_list || "";
    byId("prjTargetDays").value = project.target_days || 90;
    byId("prjEnergyReq").value = project.energy_requirement || "medium";
    if (starterRow) starterRow.hidden = true;
  } else {
    titleEl.textContent = t("projectModal.titleNew");
    byId("prjEditId").value = "";
    form.reset();
    byId("prjTargetDays").value = 90;
    byId("prjEnergyReq").value = "medium";
    byId("prjStarterWorkflow").checked = true;
    if (starterRow) starterRow.hidden = false;
  }
  openModal("projectModal");
}

function openDocDialog(doc = null) {
  const form = byId("docForm");
  resetFormValidation(form);
  const titleEl = byId("docModalTitle");
  const uploadField = byId("docUploadField");
  byId("docFileInput").value = "";
  if (doc) {
    titleEl.textContent = t("docModal.titleEdit");
    byId("docEditId").value = doc.id;
    byId("docTitle").value = doc.title || "";
    byId("docStageNum").value = String(doc.stage_num ?? 1);
    byId("docType").value = doc.doc_type || "markdown";
    byId("docContent").value = doc.content || "";
    if (uploadField) uploadField.hidden = true;
  } else {
    titleEl.textContent = t("docModal.titleNew");
    byId("docEditId").value = "";
    byId("docTitle").value = "";
    byId("docStageNum").value = String(state.selectedStageNum || 1);
    byId("docType").value = "markdown";
    byId("docContent").value = "";
    if (uploadField) uploadField.hidden = false;
  }
  openModal("docModal");
}

function openWorkflowNodeDialog(node = null) {
  const form = byId("workflowNodeForm");
  resetFormValidation(form);
  const wfAlert = byId("wfNodeAlert");
  if (wfAlert) {
    wfAlert.hidden = true;
    wfAlert.textContent = "";
  }
  const titleEl = byId("nodeModalTitle");
  const allNodes = (state.bundle && state.bundle.workflow && state.bundle.workflow.nodes) || [];
  const depsSelect = byId("wfDepsSelect");
  depsSelect.innerHTML = allNodes
    .filter((n) => !node || n.id !== node.id)
    .map((n) => `<option value="${escapeHtml(n.id)}">[S${n.stage_num}] ${escapeHtml(n.title)}</option>`)
    .join("");

  if (node) {
    titleEl.textContent = t("nodeModal.titleEdit");
    byId("wfEditNodeId").value = node.id;
    byId("wfNodeTitle").value = node.title || "";
    byId("wfNodeStage").value = String(node.stage_num || 1);
    byId("wfODays").value = node.o_days ?? 2;
    byId("wfMDays").value = node.m_days ?? 3;
    byId("wfPDays").value = node.p_days ?? 5;
    byId("wfRcf").value = node.rcf_multiplier ?? 1.35;
    byId("wfActualDays").value = node.actual_days ?? "";
    byId("wfStatus").value = node.status || "todo";
    byId("wfCogLoad").value = node.cognitive_load || "medium";
    byId("wfPeakBlocks").value = node.required_peak_blocks ?? 2;
    byId("wfEnergyCost").value = node.energy_cost ?? 5;
    const deps = new Set(node.dependencies || []);
    Array.from(depsSelect.options).forEach((opt) => {
      opt.selected = deps.has(opt.value);
    });
  } else {
    titleEl.textContent = t("nodeModal.titleNew");
    byId("wfEditNodeId").value = "";
    form.reset();
    byId("wfNodeStage").value = String(state.selectedStageNum || 1);
    byId("wfODays").value = 2;
    byId("wfMDays").value = 3;
    byId("wfPDays").value = 5;
    byId("wfRcf").value = 1.35;
    byId("wfPeakBlocks").value = 2;
    byId("wfEnergyCost").value = 5;
  }
  openModal("workflowNodeModal");
}

function openConfigDialog() {
  const form = byId("configForm");
  resetFormValidation(form);
  const st = state.status || {};
  byId("cfgProvider").value = st.mode === "local_demo" ? "local_demo" : "antigravity_cli";
  byId("cfgModel").value = st.model || "gemini-4-neon-high";
  byId("cfgForceLocal").checked = Boolean(st.force_local_ai);
  byId("cfgStatusSummary").textContent = `${t("configModal.statusSummary")}: ${st.mode || "—"} | agy_available=${Boolean(st.agy_available)} | docs=${st.docs_count ?? 0} | qa=${st.qa_count ?? 0} | chunks=${st.chunks_count ?? 0}`;
  openModal("configModal");
}

/* -------------------------------------------------------------------------
 * Event Wiring
 * ------------------------------------------------------------------------- */
function bindEvents() {
  // Dialog close buttons
  document.querySelectorAll("[data-dialog-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dlg = btn.closest("dialog");
      if (dlg) closeModal(dlg, "cancel");
    });
  });

  // Header controls
  byId("countdownPill")?.addEventListener("click", openProfileDialog);
  byId("energyPill")?.addEventListener("click", openEnergyDialog);
  byId("energyCheckinBtn")?.addEventListener("click", openEnergyDialog);
  byId("enginePill")?.addEventListener("click", openConfigDialog);

  byId("langBtn")?.addEventListener("click", async () => {
    const next = getLocale() === "zh-CN" ? "en" : "zh-CN";
    setLocale(next);
    renderHeader();
    renderProjectStrip();
    renderProjectHero();
    populateStageSelects();
    renderChecklist();
    renderQaArchive();
    renderDocuments();
    if (workflowViz) workflowViz.refreshLabels();
    if (chainViz) chainViz.refreshLabels();
    renderRisks();
    renderDecisionHistory();
    if (state.activeDecision) renderDecisionOutcome(state.activeDecision);
    try {
      await api.updateProfile({ locale: next });
    } catch {
      // Non-blocking locale preference persistence
    }
  });

  // Project strip & actions
  byId("projectStrip")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".project-chip");
    if (!btn) return;
    const pid = btn.getAttribute("data-project-id");
    if (pid && pid !== state.currentProjectId) {
      selectProject(pid);
    }
  });

  byId("newProjectBtn")?.addEventListener("click", () => openProjectDialog(null));
  byId("emptyNewProjectBtn")?.addEventListener("click", () => openProjectDialog(null));
  byId("editProjectBtn")?.addEventListener("click", () => {
    if (state.bundle?.project) openProjectDialog(state.bundle.project);
  });

  byId("toggleProjectStatusBtn")?.addEventListener("click", async () => {
    const p = state.bundle?.project;
    if (!p) return;
    const nextStatus = p.status === "active" ? "paused" : "active";
    try {
      await api.patchProject(p.id, { status: nextStatus });
      await refreshGlobalState();
      await selectProject(p.id);
      showToast(t("toast.saved"), "success");
    } catch (err) {
      if (err instanceof ApiError && err.code === "FOCUS_LIMIT_REACHED") {
        showToast(t("error.focusLimit"), "error");
      } else {
        showToast(t("toast.error", { msg: err.detail || err.message }), "error");
      }
    }
  });

  byId("deleteProjectBtn")?.addEventListener("click", async () => {
    const p = state.bundle?.project;
    if (!p) return;
    if (!window.confirm(t("project.deleteConfirm", { title: p.title }))) return;
    try {
      await api.deleteProject(p.id);
      await refreshGlobalState();
      const next = state.projects[0];
      await selectProject(next ? next.id : null);
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  // 6-Stage Stepper & Advance Stage
  byId("stageStepper")?.addEventListener("click", (e) => {
    const step = e.target.closest(".stage-step");
    if (!step) return;
    state.selectedStageNum = Number(step.getAttribute("data-stage-num")) || 1;
    renderProjectHero();
    populateStageSelects();
    renderChecklist();
  });

  const handleAdvance = async (force = false) => {
    const p = state.bundle?.project;
    if (!p) return;
    try {
      const res = await api.advanceStage(p.id, force);
      byId("stageGateAlert").hidden = true;
      await refreshGlobalState();
      await selectProject(p.id);
      if (res.project?.status === "completed") {
        showToast(t("stepper.completedToast"), "success");
      } else {
        showToast(t("stepper.advancedToast", { stage: res.project?.current_stage }), "success");
      }
    } catch (err) {
      if (err instanceof ApiError && err.code === "STAGE_GATE_BLOCKED") {
        const missing = (err.payload && err.payload.missing_gates) || [];
        const alertEl = byId("stageGateAlert");
        const listEl = byId("stageGateMissingList");
        listEl.innerHTML = missing
          .map(
            (m) =>
              `<li>${m.code ? `<code>${escapeHtml(m.code)}</code> ` : ""}${escapeHtml(m.title)} — <strong>${escapeHtml(t(`stepper.reason.${m.reason}`))}</strong></li>`
          )
          .join("");
        alertEl.hidden = false;
      } else {
        showToast(t("toast.error", { msg: err.detail || err.message }), "error");
      }
    }
  };

  byId("advanceStageBtn")?.addEventListener("click", () => handleAdvance(false));
  byId("forceAdvanceBtn")?.addEventListener("click", () => handleAdvance(true));
  byId("dismissGateAlertBtn")?.addEventListener("click", () => {
    byId("stageGateAlert").hidden = true;
  });

  // Tab 1: Checklist actions
  byId("checklistStageFilter")?.addEventListener("change", (e) => {
    state.selectedStageNum = Number(e.target.value) || 1;
    renderProjectHero();
    renderChecklist();
  });

  byId("checklistItems")?.addEventListener("change", async (e) => {
    if (!e.target.classList.contains("checklist-checkbox")) return;
    const card = e.target.closest(".checklist-card");
    const itemId = card?.getAttribute("data-item-id");
    const note = card?.querySelector(".checklist-evidence-input")?.value ?? "";
    if (!itemId) return;
    try {
      await api.patchChecklistItem(itemId, {
        is_checked: e.target.checked,
        evidence_note: note,
      });
      await selectProject(state.currentProjectId);
      showToast(t("checklist.savedToast"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("checklistItems")?.addEventListener("click", async (e) => {
    const btn = e.target.closest(".checklist-save-btn");
    if (!btn) return;
    const card = btn.closest(".checklist-card");
    const itemId = card?.getAttribute("data-item-id");
    const checked = Boolean(card?.querySelector(".checklist-checkbox")?.checked);
    const note = card?.querySelector(".checklist-evidence-input")?.value ?? "";
    if (!itemId) return;
    try {
      await api.patchChecklistItem(itemId, {
        is_checked: checked,
        evidence_note: note,
      });
      await selectProject(state.currentProjectId);
      showToast(t("checklist.savedToast"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("addChecklistForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form) || !state.currentProjectId) return;
    try {
      await api.addChecklistItem(state.currentProjectId, {
        stage_num: Number(byId("checklistStageFilter").value || state.selectedStageNum),
        title: byId("chkNewTitle").value.trim(),
        check_type: byId("chkNewType").value,
        gate_severity: byId("chkNewSeverity").value,
        blindspot_trap: byId("chkNewTrap").value.trim(),
        evidence_required: byId("chkNewEvidence").value.trim(),
      });
      form.reset();
      resetFormValidation(form);
      await selectProject(state.currentProjectId);
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  // Tab 2: Super Mentor Q&A
  document.querySelectorAll(".mentor-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const ta = byId("mentorQuestion");
      ta.value = chip.textContent.trim();
      ta.focus();
    });
  });

  byId("mentorAskForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form) || !state.currentProjectId) return;

    const btn = byId("mentorAskBtn");
    const streamBox = byId("mentorStreamBox");
    const metaEl = byId("mentorStreamMeta");
    const citsEl = byId("mentorCitationsBox");
    const thinkBox = byId("mentorThinkingDetails");
    const thinkPre = byId("mentorThinkingText");
    const ansEl = byId("mentorAnswerText");

    btn.disabled = true;
    btn.textContent = t("mentor.askingBtn");
    streamBox.hidden = false;
    metaEl.textContent = "";
    citsEl.hidden = true;
    citsEl.innerHTML = "";
    thinkBox.hidden = true;
    thinkPre.textContent = "";
    ansEl.textContent = "";

    const stageNum = Number(byId("mentorStageSelect").value || state.selectedStageNum || 1);
    const question = byId("mentorQuestion").value.trim();

    try {
      await api.streamMentorAsk(
        state.currentProjectId,
        {
          stage_num: stageNum,
          question,
          locale: getLocale(),
        },
        {
          onEvent: (evt) => {
            if (evt.type === "status") {
              metaEl.textContent = `${evt.mode || "mentor"} · ${evt.model || ""} · RAG ${evt.rag_hits_count ?? 0}`;
            } else if (evt.type === "rag_context") {
              const cits = evt.citations || [];
              if (cits.length) {
                citsEl.hidden = false;
                citsEl.innerHTML = cits
                  .map(
                    (c) =>
                      `<span class="citation-chip">${escapeHtml(c.citation || `${c.source_id}:${c.chunk_id}`)}</span>`
                  )
                  .join("");
              }
            } else if (evt.type === "thinking_delta") {
              thinkBox.hidden = false;
              thinkPre.textContent += evt.delta || "";
            } else if (evt.type === "text_delta") {
              ansEl.textContent += evt.delta || "";
            } else if (evt.type === "completed") {
              if (evt.qa_record && state.bundle) {
                state.bundle.qa_archive = [evt.qa_record, ...(state.bundle.qa_archive || [])];
                renderQaArchive();
              }
              byId("mentorQuestion").value = "";
              resetFormValidation(form);
            } else if (evt.type === "error" && !evt.fallback) {
              showToast(t("toast.error", { msg: evt.message || "Stream error" }), "error");
            }
          },
        }
      );
      await refreshGlobalState();
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    } finally {
      btn.disabled = false;
      btn.textContent = t("mentor.askBtn");
    }
  });

  byId("qaFilterInput")?.addEventListener("input", (e) => {
    state.qaFilterText = e.target.value;
    renderQaArchive();
  });

  byId("qaArchiveList")?.addEventListener("click", async (e) => {
    const btn = e.target.closest(".qa-delete-btn");
    if (!btn) return;
    const qaId = btn.getAttribute("data-qa-id");
    if (!qaId) return;
    try {
      await api.deleteQa(qaId);
      if (state.bundle) {
        state.bundle.qa_archive = (state.bundle.qa_archive || []).filter((q) => q.id !== qaId);
      }
      renderQaArchive();
      await refreshGlobalState();
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  // Tab 3: Docs & Global Hybrid RAG
  byId("newDocBtn")?.addEventListener("click", () => openDocDialog(null));
  byId("syncDocsBtn")?.addEventListener("click", async () => {
    try {
      const res = await api.syncDocs();
      await refreshGlobalState();
      await selectProject(state.currentProjectId);
      showToast(
        t("docs.syncToast", {
          synced: res.synced_count,
          skipped: res.skipped_count,
          total: res.total_docs,
        }),
        "success"
      );
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("ragSearchForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form)) return;
    const q = byId("ragQueryInput").value.trim();
    const scope = byId("ragScopeSelect").value;
    try {
      state.ragResults = await api.searchRag({
        q,
        project_id: scope === "project" ? state.currentProjectId : "",
        limit: 8,
      });
      renderRagResults();
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("docStageFilter")?.addEventListener("change", (e) => {
    state.docsFilterStage = e.target.value;
    renderDocuments();
  });

  byId("documentsList")?.addEventListener("click", async (e) => {
    const editBtn = e.target.closest(".doc-edit-btn");
    if (editBtn) {
      const docId = editBtn.getAttribute("data-doc-id");
      const doc = (state.bundle?.documents || []).find((d) => d.id === docId);
      if (doc) openDocDialog(doc);
      return;
    }
    const delBtn = e.target.closest(".doc-del-btn");
    if (delBtn) {
      const docId = delBtn.getAttribute("data-doc-id");
      try {
        await api.deleteDocument(docId);
        await selectProject(state.currentProjectId);
        await refreshGlobalState();
        showToast(t("toast.saved"), "success");
      } catch (err) {
        showToast(t("toast.error", { msg: err.detail || err.message }), "error");
      }
    }
  });

  // Tab 4: Workflow & Critical Path
  byId("wfViewDagBtn")?.addEventListener("click", () => {
    byId("wfViewDagBtn").classList.add("is-active");
    byId("wfViewTableBtn").classList.remove("is-active");
    workflowViz?.setViewMode("dag");
  });
  byId("wfViewTableBtn")?.addEventListener("click", () => {
    byId("wfViewTableBtn").classList.add("is-active");
    byId("wfViewDagBtn").classList.remove("is-active");
    workflowViz?.setViewMode("table");
  });
  byId("addWorkflowNodeBtn")?.addEventListener("click", () => openWorkflowNodeDialog(null));

  // Tab 5: Risks & Decision Fusion
  byId("scanRisksBtn")?.addEventListener("click", async () => {
    if (!state.currentProjectId) return;
    const btn = byId("scanRisksBtn");
    btn.disabled = true;
    btn.textContent = t("risk.scanningBtn");
    try {
      const res = await api.scanRisks(state.currentProjectId);
      if (state.bundle) state.bundle.risks = res.items || [];
      renderRisks();
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    } finally {
      btn.disabled = false;
      btn.textContent = t("risk.scanBtn");
    }
  });

  byId("riskList")?.addEventListener("click", async (e) => {
    const btn = e.target.closest(".risk-ack-btn");
    if (!btn) return;
    const riskId = btn.getAttribute("data-risk-id");
    const wasAcked = btn.getAttribute("data-acked") === "1";
    try {
      await api.ackRisk(riskId, !wasAcked);
      await selectProject(state.currentProjectId);
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("decisionForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form) || !state.currentProjectId) return;

    const btn = byId("runDecisionBtn");
    const tracker = byId("decisionStageTracker");
    const chainSec = byId("chainVizSection");
    btn.disabled = true;
    btn.textContent = t("decision.runningBtn");
    chainSec.hidden = false;
    chainViz?.reset();

    const stages = ["understand", "matrix", "risk_roi", "synthesize"];
    tracker.hidden = false;
    const renderTracker = (activeKey, doneSet) => {
      tracker.innerHTML = stages
        .map((k, idx) => {
          const isDone = doneSet.has(k);
          const isAct = activeKey === k && !isDone;
          return `<div class="stage-track-pill ${isDone ? "is-done" : isAct ? "is-active" : ""}">${idx + 1}. ${escapeHtml(t(`chain.tier${idx + 1}`))}</div>`;
        })
        .join("");
    };
    const doneStages = new Set();
    renderTracker("understand", doneStages);

    const parseLines = (raw) =>
      String(raw || "")
        .split(/\r?\n/)
        .map((s) => s.trim())
        .filter(Boolean);

    try {
      await api.streamDecision(
        state.currentProjectId,
        {
          prompt: byId("decisionPromptInput").value.trim(),
          stage_num: state.selectedStageNum || state.bundle?.project?.current_stage || 5,
          user_prior_hypothesis: byId("decisionPriorInput").value.trim(),
          pre_mortem_causes: parseLines(byId("decisionPreMortemInput").value),
          stop_loss_gates: parseLines(byId("decisionStopLossInput").value),
          locale: getLocale(),
        },
        {
          onEvent: (evt) => {
            if (evt.type === "stage") {
              if (evt.status === "completed") doneStages.add(evt.stage);
              renderTracker(evt.stage, doneStages);
              chainViz?.updateLiveStage(evt.stage, evt.status, evt);
            } else if (evt.type === "completed" && evt.decision) {
              stages.forEach((s) => doneStages.add(s));
              renderTracker("", doneStages);
              if (state.bundle) {
                state.bundle.decisions = [evt.decision, ...(state.bundle.decisions || [])];
              }
              renderDecisionOutcome(evt.decision);
              renderDecisionHistory();
            } else if (evt.type === "error") {
              showToast(t("toast.error", { msg: evt.message || "Decision error" }), "error");
            }
          },
        }
      );
      await refreshGlobalState();
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    } finally {
      btn.disabled = false;
      btn.textContent = t("decision.runBtn");
    }
  });

  byId("decisionHistoryList")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".history-item-btn");
    if (!btn) return;
    const decId = btn.getAttribute("data-decision-id");
    const found = (state.bundle?.decisions || []).find((d) => d.id === decId);
    if (found) renderDecisionOutcome(found);
  });

  /* -----------------------------------------------------------------------
   * Modal Form Submissions
   * ----------------------------------------------------------------------- */
  byId("profileForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form)) return;
    try {
      await api.updateProfile({
        display_name: byId("profDisplayName").value.trim(),
        horizon_title: byId("profHorizonTitle").value.trim(),
        horizon_start_date: byId("profStartDate").value,
        horizon_days: Number(byId("profHorizonDays").value),
        daily_deep_work_budget_hours: Number(byId("profDeepWork").value),
        max_active_projects: Number(byId("profMaxProjects").value),
      });
      closeModal("profileModal", "saved");
      await refreshGlobalState();
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("energyForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form)) return;
    try {
      await api.logEnergy({
        physical_energy: Number(byId("engPhysical").value),
        mental_focus: Number(byId("engFocus").value),
        emotional_calm: Number(byId("engCalm").value),
        sleep_hours: Number(byId("engSleep").value),
        cognitive_load: Number(byId("engLoad").value),
        deep_work_hours: Number(byId("engDeepWork").value),
        mood_tag: byId("engMood").value,
        notes: byId("engNotes").value.trim(),
      });
      closeModal("energyModal", "saved");
      await refreshGlobalState();
      if (state.currentProjectId) await selectProject(state.currentProjectId);
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("projectForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form)) return;
    const editId = byId("prjEditId").value;
    const payload = {
      title: byId("prjTitle").value.trim(),
      vision: byId("prjVision").value.trim(),
      not_do_list: byId("prjNotDo").value.trim(),
      target_days: Number(byId("prjTargetDays").value),
      energy_requirement: byId("prjEnergyReq").value,
    };
    try {
      let targetId = editId;
      if (editId) {
        await api.patchProject(editId, payload);
      } else {
        payload.seed_starter_workflow = byId("prjStarterWorkflow").checked;
        const created = await api.createProject(payload);
        targetId = created.id;
      }
      closeModal("projectModal", "saved");
      await refreshGlobalState();
      await selectProject(targetId);
      showToast(t("toast.saved"), "success");
    } catch (err) {
      if (err instanceof ApiError && err.code === "FOCUS_LIMIT_REACHED") {
        closeModal("projectModal", "error");
        showToast(t("error.focusLimit"), "error");
      } else {
        showToast(t("toast.error", { msg: err.detail || err.message }), "error");
      }
    }
  });

  byId("docForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const editId = byId("docEditId").value;
    const fileInput = byId("docFileInput");
    const file = fileInput?.files?.[0];

    if (!file && !byId("docContent").value.trim()) {
      byId("docContent").setCustomValidity(t("validation.required"));
    } else {
      byId("docContent").setCustomValidity("");
    }
    if (!validateFormAccessible(form)) return;

    try {
      if (editId) {
        await api.updateDocument(editId, {
          title: byId("docTitle").value.trim(),
          stage_num: Number(byId("docStageNum").value),
          doc_type: byId("docType").value,
          content: byId("docContent").value,
        });
      } else if (file) {
        const fd = new FormData();
        fd.append("file", file);
        if (state.currentProjectId && Number(byId("docStageNum").value) > 0) {
          fd.append("project_id", state.currentProjectId);
        }
        fd.append("stage_num", byId("docStageNum").value);
        fd.append("title", byId("docTitle").value.trim());
        fd.append("doc_type", byId("docType").value);
        await api.uploadDocument(fd);
      } else {
        const stg = Number(byId("docStageNum").value);
        await api.createDocument({
          project_id: stg > 0 ? state.currentProjectId : null,
          stage_num: stg,
          title: byId("docTitle").value.trim(),
          doc_type: byId("docType").value,
          content: byId("docContent").value,
        });
      }
      closeModal("docModal", "saved");
      await refreshGlobalState();
      if (state.currentProjectId) await selectProject(state.currentProjectId);
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });

  byId("workflowNodeForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form) || !state.currentProjectId) return;

    const editId = byId("wfEditNodeId").value;
    const deps = Array.from(byId("wfDepsSelect").selectedOptions).map((o) => o.value);
    const actualRaw = byId("wfActualDays").value.trim();

    const payload = {
      title: byId("wfNodeTitle").value.trim(),
      stage_num: Number(byId("wfNodeStage").value),
      o_days: Number(byId("wfODays").value),
      m_days: Number(byId("wfMDays").value),
      p_days: Number(byId("wfPDays").value),
      rcf_multiplier: Number(byId("wfRcf").value),
      actual_days: actualRaw === "" ? null : Number(actualRaw),
      status: byId("wfStatus").value,
      cognitive_load: byId("wfCogLoad").value,
      required_peak_blocks: Number(byId("wfPeakBlocks").value),
      energy_cost: Number(byId("wfEnergyCost").value),
      dependencies: deps,
    };

    try {
      const res = editId
        ? await api.patchWorkflowNode(editId, payload)
        : await api.createWorkflowNode(state.currentProjectId, payload);
      closeModal("workflowNodeModal", "saved");
      if (state.bundle && res.workflow) {
        state.bundle.workflow = res.workflow;
        workflowViz?.setWorkflow(res.workflow);
      } else {
        await selectProject(state.currentProjectId);
      }
      showToast(t("toast.saved"), "success");
    } catch (err) {
      const wfAlert = byId("wfNodeAlert");
      const msg =
        err instanceof ApiError && err.code === "CYCLE_DETECTED"
          ? t("error.cycleDetected")
          : t("toast.error", { msg: err.detail || err.message });
      if (wfAlert) {
        wfAlert.textContent = msg;
        wfAlert.hidden = false;
      } else {
        closeModal("workflowNodeModal", "error");
        showToast(msg, "error");
      }
    }
  });

  byId("configForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!validateFormAccessible(form)) return;
    try {
      await api.updateConfig({
        provider: byId("cfgProvider").value,
        model: byId("cfgModel").value.trim(),
        force_local_ai: byId("cfgForceLocal").checked,
      });
      closeModal("configModal", "saved");
      await refreshGlobalState();
      showToast(t("toast.saved"), "success");
    } catch (err) {
      showToast(t("toast.error", { msg: err.detail || err.message }), "error");
    }
  });
}

applyTranslations(document);
boot();
