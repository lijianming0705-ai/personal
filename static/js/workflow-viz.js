import { t } from "./i18n.js";

function escapeHtml(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export class WorkflowViz {
  constructor(rootEl, handlers = {}) {
    this.rootEl = rootEl;
    this.handlers = handlers;

    this.metricsEl = rootEl.querySelector(".workflow-metrics");
    this.canvasEl = rootEl.querySelector(".workflow-canvas");
    this.svgEl = rootEl.querySelector(".workflow-edges");
    this.labelsEl = rootEl.querySelector(".workflow-edge-labels");
    this.columnsEl = rootEl.querySelector(".workflow-columns");
    this.inspectorEl = rootEl.querySelector(".workflow-inspector");
    this.tableWrapEl = rootEl.querySelector(".workflow-table-wrap");
    this.tableBodyEl = rootEl.querySelector("#workflowTableBody");

    this.workflow = {
      nodes: [],
      edges: [],
      total_duration: 0,
      project_buffer_days: 0,
      chain_progress_pct: 0,
      buffer_consumed_pct: 0,
      fever_zone: "green",
      effective_daily_peak_blocks: 2,
      energy_bottlenecks_count: 0,
    };
    this.selectedNodeId = null;
    this.viewMode = "dag"; // "dag" | "table"
    this.rafId = null;

    this._setupObservers();
  }

  _setupObservers() {
    if (typeof ResizeObserver !== "undefined" && this.canvasEl) {
      this.resizeObserver = new ResizeObserver(() => {
        this.scheduleEdgeRedraw();
      });
      this.resizeObserver.observe(this.canvasEl);
      if (this.columnsEl) this.resizeObserver.observe(this.columnsEl);
    }
    if (typeof window !== "undefined") {
      window.addEventListener("resize", () => this.scheduleEdgeRedraw(), { passive: true });
    }
    if (typeof document !== "undefined" && document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => this.scheduleEdgeRedraw()).catch(() => {});
    }
  }

  setViewMode(mode) {
    this.viewMode = mode === "table" ? "table" : "dag";
    const dagGrid = this.rootEl.querySelector(".workflow-dag-grid");
    if (dagGrid) dagGrid.hidden = this.viewMode !== "dag";
    if (this.tableWrapEl) this.tableWrapEl.hidden = this.viewMode !== "table";
    if (this.viewMode === "dag") {
      this.scheduleEdgeRedraw();
    }
  }

  setWorkflow(workflowData) {
    this.workflow = workflowData || { nodes: [], edges: [] };
    const nodes = Array.isArray(this.workflow.nodes) ? this.workflow.nodes : [];
    const exists = nodes.some((n) => n.id === this.selectedNodeId);
    if (!exists) {
      const critical = nodes.find((n) => n.is_critical);
      this.selectedNodeId = (critical || nodes[0] || {}).id || null;
    }
    this.render();
  }

  selectNode(nodeId) {
    if (!nodeId) return;
    this.selectedNodeId = nodeId;
    if (this.columnsEl) {
      this.columnsEl.querySelectorAll(".wf-node").forEach((el) => {
        const isSel = el.getAttribute("data-node-id") === nodeId;
        el.classList.toggle("selected", isSel);
        el.setAttribute("aria-pressed", String(isSel));
      });
    }
    this.renderInspector();
  }

  refreshLabels() {
    this.render();
  }

  render() {
    this.renderMetrics();
    this.renderDag();
    this.renderTable();
    this.renderInspector();
    if (this.viewMode === "dag") {
      this.scheduleEdgeRedraw();
    }
  }

  renderMetrics() {
    if (!this.metricsEl) return;
    const w = this.workflow || {};
    const zone = w.fever_zone || "green";
    const zoneIcon = zone === "red" ? "●" : zone === "yellow" ? "▲" : "✓";
    const zoneBadgeClass =
      zone === "red" ? "status-red" : zone === "yellow" ? "status-amber" : "status-green";

    this.metricsEl.innerHTML = `
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.feverLabel"))}</span>
        <span class="status-badge ${zoneBadgeClass}">
          <span aria-hidden="true">${zoneIcon}</span>
          <span>${escapeHtml(t(`workflow.fever.${zone}`))}</span>
        </span>
      </div>
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.totalDuration"))}</span>
        <span class="wf-kpi-val">${escapeHtml(t("workflow.daysUnit", { n: Number(w.total_duration || 0).toFixed(1) }))}</span>
      </div>
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.bufferDays"))}</span>
        <span class="wf-kpi-val">${escapeHtml(t("workflow.daysUnit", { n: Number(w.project_buffer_days || 0).toFixed(1) }))}</span>
      </div>
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.bufferConsumed"))}</span>
        <span class="wf-kpi-val">${escapeHtml(Number(w.buffer_consumed_pct || 0).toFixed(1))}%</span>
      </div>
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.chainProgress"))}</span>
        <span class="wf-kpi-val">${escapeHtml(Number(w.chain_progress_pct || 0).toFixed(1))}%</span>
      </div>
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.peakCapacity"))}</span>
        <span class="wf-kpi-val">${escapeHtml(t("workflow.blocksUnit", { n: w.effective_daily_peak_blocks ?? 2 }))}</span>
      </div>
      <div class="wf-kpi">
        <span class="wf-kpi-label">${escapeHtml(t("workflow.bottlenecks"))}</span>
        <span class="wf-kpi-val ${Number(w.energy_bottlenecks_count || 0) > 0 ? "text-amber" : ""}">${escapeHtml(w.energy_bottlenecks_count ?? 0)}</span>
      </div>
    `;
  }

  renderDag() {
    if (!this.columnsEl) return;
    const nodes = Array.isArray(this.workflow.nodes) ? this.workflow.nodes : [];
    if (!nodes.length) {
      this.columnsEl.innerHTML = `<p class="empty-hint">${escapeHtml(t("workflow.empty"))}</p>`;
      if (this.svgEl) this.svgEl.innerHTML = "";
      if (this.labelsEl) this.labelsEl.innerHTML = "";
      return;
    }

    const stagesPresent = [...new Set(nodes.map((n) => Number(n.stage_num) || 1))].sort((a, b) => a - b);

    const colsHtml = stagesPresent.map((stageNum) => {
      const stageNodes = nodes
        .filter((n) => (Number(n.stage_num) || 1) === stageNum)
        .sort((a, b) => (a.es || 0) - (b.es || 0));

      return `
        <div class="wf-stage-col" data-stage="${stageNum}">
          <div class="wf-stage-col-head">
            <span class="wf-stage-num">${escapeHtml(t("stepper.stageLabel", { num: stageNum }))}</span>
            <span class="wf-stage-name">${escapeHtml(t(`stage.${stageNum}`))}</span>
          </div>
          <div class="wf-stage-nodes">
            ${stageNodes.map((n) => this._renderNodeCard(n)).join("")}
          </div>
        </div>
      `;
    });

    this.columnsEl.innerHTML = colsHtml.join("");

    this.columnsEl.querySelectorAll(".wf-node").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.selectNode(btn.getAttribute("data-node-id"));
      });
    });
  }

  _renderNodeCard(node) {
    const isSel = node.id === this.selectedNodeId;
    const isCrit = Boolean(node.is_critical);
    const isBlocked = node.status === "blocked";
    const isDone = node.status === "done";
    const isEnergyBottleneck = Boolean(node.energy_bottleneck);

    const classes = [
      "wf-node",
      isCrit ? "is-critical" : "",
      isBlocked ? "is-blocked" : "",
      isDone ? "is-done" : "",
      isSel ? "selected" : "",
    ]
      .filter(Boolean)
      .join(" ");

    const statusBadgeClass =
      isBlocked ? "status-red" : isDone ? "status-green" : node.status === "in_progress" ? "status-amber" : "status-neutral";
    const statusIcon =
      isBlocked ? "!" : isDone ? "✓" : node.status === "in_progress" ? "▶" : "○";

    const badges = [];
    if (isCrit) {
      badges.push(`<span class="wf-badge critical"><span aria-hidden="true">◆</span><span>${escapeHtml(t("workflow.criticalBadge"))}</span></span>`);
    }
    if (isEnergyBottleneck) {
      badges.push(`<span class="wf-badge bottleneck"><span aria-hidden="true">⚡</span><span>${escapeHtml(t("workflow.energyBottleneckBadge"))}</span></span>`);
    }
    if (node.planning_fallacy_warning) {
      badges.push(`<span class="wf-badge warning">${escapeHtml(t("workflow.fallacyBadge"))}</span>`);
    }

    return `
      <button
        type="button"
        class="${classes}"
        data-node-id="${escapeHtml(node.id)}"
        aria-pressed="${isSel ? "true" : "false"}"
      >
        <div class="wf-node-head">
          <span class="status-badge ${statusBadgeClass}">
            <span aria-hidden="true">${statusIcon}</span>
            <span>${escapeHtml(t(`workflow.status.${node.status || "todo"}`))}</span>
          </span>
          <span class="wf-slack">Slack: ${escapeHtml(Number(node.slack ?? 0).toFixed(1))}d</span>
        </div>
        <div class="wf-node-title">${escapeHtml(node.title)}</div>
        <div class="wf-node-meta">
          <span>ES ${escapeHtml(Number(node.es ?? 0).toFixed(1))} → EF ${escapeHtml(Number(node.ef ?? 0).toFixed(1))}d</span>
          <span>${escapeHtml(node.required_peak_blocks ?? 1)}×90m</span>
        </div>
        ${badges.length ? `<div class="wf-node-badges">${badges.join("")}</div>` : ""}
      </button>
    `;
  }

  renderTable() {
    if (!this.tableBodyEl) return;
    const nodes = Array.isArray(this.workflow.nodes) ? this.workflow.nodes : [];
    if (!nodes.length) {
      this.tableBodyEl.innerHTML = `<tr><td colspan="7">${escapeHtml(t("workflow.empty"))}</td></tr>`;
      return;
    }

    this.tableBodyEl.innerHTML = nodes
      .map((n) => {
        const flags = [];
        if (n.is_critical) flags.push(t("workflow.criticalBadge"));
        if (n.energy_bottleneck) flags.push(`⚡ ${t("workflow.energyBottleneckBadge")}`);
        return `
          <tr class="${n.is_critical ? "row-critical" : ""}">
            <td>
              <button type="button" class="link-btn wf-table-pick" data-node-id="${escapeHtml(n.id)}">
                ${escapeHtml(n.title)}
              </button>
              ${flags.length ? `<div class="table-sub">${escapeHtml(flags.join(" · "))}</div>` : ""}
            </td>
            <td>S${escapeHtml(n.stage_num)}</td>
            <td>${escapeHtml(n.o_days)}/${escapeHtml(n.m_days)}/${escapeHtml(n.p_days)} · ×${escapeHtml(n.rcf_multiplier)}</td>
            <td>${escapeHtml(n.es)} / ${escapeHtml(n.ef)} / ${escapeHtml(n.ls)} / ${escapeHtml(n.lf)}</td>
            <td>${escapeHtml(Number(n.slack ?? 0).toFixed(1))}d</td>
            <td>${escapeHtml(n.cognitive_load)} · ${escapeHtml(n.required_peak_blocks)}×90m</td>
            <td>${escapeHtml(t(`workflow.status.${n.status || "todo"}`))}</td>
          </tr>
        `;
      })
      .join("");

    this.tableBodyEl.querySelectorAll(".wf-table-pick").forEach((btn) => {
      btn.addEventListener("click", () => {
        this.selectNode(btn.getAttribute("data-node-id"));
      });
    });
  }

  renderInspector() {
    if (!this.inspectorEl) return;
    const nodes = Array.isArray(this.workflow.nodes) ? this.workflow.nodes : [];
    const node = nodes.find((n) => n.id === this.selectedNodeId);

    if (!node) {
      this.inspectorEl.innerHTML = `
        <div class="inspector-header">
          <h3 class="inspector-title">${escapeHtml(t("workflow.inspectorTitle"))}</h3>
        </div>
        <p class="inspector-empty">${escapeHtml(t("workflow.inspectorEmpty"))}</p>
      `;
      return;
    }

    const depNames = (node.dependencies || [])
      .map((depId) => nodes.find((x) => x.id === depId)?.title || depId);

    this.inspectorEl.innerHTML = `
      <div class="inspector-header">
        <div>
          <div class="inspector-kicker">${escapeHtml(t("stepper.stageLabel", { num: node.stage_num }))} · ${escapeHtml(t(`stage.${node.stage_num}`))}</div>
          <h3 class="inspector-title">${escapeHtml(node.title)}</h3>
        </div>
      </div>

      ${node.description ? `<p class="inspector-text">${escapeHtml(node.description)}</p>` : ""}

      <div class="inspector-badges">
        ${node.is_critical ? `<span class="status-badge status-red"><span aria-hidden="true">◆</span><span>${escapeHtml(t("workflow.criticalBadge"))}</span></span>` : ""}
        ${node.energy_bottleneck ? `<span class="status-badge status-amber"><span aria-hidden="true">⚡</span><span>${escapeHtml(t("workflow.energyBottleneckBadge"))}</span></span>` : ""}
      </div>

      <div class="inspector-metrics-row">
        <div class="inspector-metric">
          <span class="kv-label">ES / EF</span>
          <span class="kv-val">${escapeHtml(node.es)}d / ${escapeHtml(node.ef)}d</span>
        </div>
        <div class="inspector-metric">
          <span class="kv-label">LS / LF</span>
          <span class="kv-val">${escapeHtml(node.ls)}d / ${escapeHtml(node.lf)}d</span>
        </div>
        <div class="inspector-metric">
          <span class="kv-label">Slack / Free</span>
          <span class="kv-val">${escapeHtml(node.slack)}d / ${escapeHtml(node.free_float ?? 0)}d</span>
        </div>
        <div class="inspector-metric">
          <span class="kv-label">PERT · RCF</span>
          <span class="kv-val">${escapeHtml(node.o_days)}/${escapeHtml(node.m_days)}/${escapeHtml(node.p_days)} · ×${escapeHtml(node.rcf_multiplier)}</span>
        </div>
      </div>

      <div class="inspector-block">
        <div class="inspector-subhead">${escapeHtml(t("workflow.tableEnergy"))}</div>
        <p class="inspector-text">${escapeHtml(node.cognitive_load)} · ${escapeHtml(node.required_peak_blocks)}×90m · cost ${escapeHtml(node.energy_cost)}/10 · eff ${escapeHtml(node.duration_days)}d ${node.actual_days != null ? `(actual ${escapeHtml(node.actual_days)}d)` : ""}</p>
      </div>

      ${depNames.length ? `
        <div class="inspector-block">
          <div class="inspector-subhead">${escapeHtml(t("nodeModal.deps"))}</div>
          <ul class="inspector-list">${depNames.map((d) => `<li>${escapeHtml(d)}</li>`).join("")}</ul>
        </div>
      ` : ""}

      <div class="inspector-block">
        <label class="field-label" for="wfQuickStatus">${escapeHtml(t("workflow.tableStatus"))}</label>
        <div class="inline-row">
          <select id="wfQuickStatus" class="select-input">
            ${["todo", "in_progress", "done", "blocked"]
              .map((st) => `<option value="${st}" ${node.status === st ? "selected" : ""}>${escapeHtml(t(`workflow.status.${st}`))}</option>`)
              .join("")}
          </select>
        </div>
      </div>

      <div class="inspector-actions">
        <button type="button" class="btn btn-secondary btn-sm" id="wfEditNodeBtn">${escapeHtml(t("workflow.editNode"))}</button>
        <button type="button" class="btn btn-danger btn-sm" id="wfDeleteNodeBtn">${escapeHtml(t("workflow.deleteNode"))}</button>
      </div>
    `;

    const statusSelect = this.inspectorEl.querySelector("#wfQuickStatus");
    if (statusSelect) {
      statusSelect.addEventListener("change", () => {
        if (this.handlers.onQuickStatus) {
          this.handlers.onQuickStatus(node, statusSelect.value);
        }
      });
    }
    const editBtn = this.inspectorEl.querySelector("#wfEditNodeBtn");
    if (editBtn) {
      editBtn.addEventListener("click", () => {
        if (this.handlers.onEditNode) this.handlers.onEditNode(node);
      });
    }
    const delBtn = this.inspectorEl.querySelector("#wfDeleteNodeBtn");
    if (delBtn) {
      delBtn.addEventListener("click", () => {
        if (this.handlers.onDeleteNode) this.handlers.onDeleteNode(node);
      });
    }
  }

  scheduleEdgeRedraw() {
    if (this.rafId !== null && typeof cancelAnimationFrame !== "undefined") {
      cancelAnimationFrame(this.rafId);
    }
    const cb = () => {
      this.rafId = null;
      this.drawEdges();
    };
    if (typeof requestAnimationFrame !== "undefined") {
      this.rafId = requestAnimationFrame(cb);
    } else {
      cb();
    }
  }

  drawEdges() {
    if (!this.canvasEl || !this.svgEl || !this.labelsEl) return;

    const canvasRect = this.canvasEl.getBoundingClientRect();
    const width = Math.max(1, Math.round(this.canvasEl.scrollWidth || canvasRect.width));
    const height = Math.max(1, Math.round(this.canvasEl.scrollHeight || canvasRect.height));

    this.svgEl.setAttribute("viewBox", `0 0 ${width} ${height}`);
    this.svgEl.setAttribute("width", String(width));
    this.svgEl.setAttribute("height", String(height));

    const edges = Array.isArray(this.workflow.edges) ? this.workflow.edges : [];
    const nodes = Array.isArray(this.workflow.nodes) ? this.workflow.nodes : [];
    if (!edges.length || !nodes.length) {
      this.svgEl.innerHTML = "";
      this.labelsEl.innerHTML = "";
      return;
    }

    const nodeEls = Array.from(this.canvasEl.querySelectorAll(".wf-node"));
    const rectMap = new Map();
    const allNodeRects = [];
    for (const el of nodeEls) {
      const id = el.getAttribute("data-node-id");
      const r = el.getBoundingClientRect();
      const rel = {
        left: r.left - canvasRect.left + this.canvasEl.scrollLeft,
        right: r.right - canvasRect.left + this.canvasEl.scrollLeft,
        top: r.top - canvasRect.top + this.canvasEl.scrollTop,
        bottom: r.bottom - canvasRect.top + this.canvasEl.scrollTop,
        width: r.width,
        height: r.height,
        cx: r.left - canvasRect.left + this.canvasEl.scrollLeft + r.width / 2,
        cy: r.top - canvasRect.top + this.canvasEl.scrollTop + r.height / 2,
      };
      if (id) rectMap.set(id, rel);
      allNodeRects.push(rel);
    }

    const paths = [];
    const pendingLabels = [];

    edges.forEach((edge, idx) => {
      const fromR = rectMap.get(edge.from);
      const toR = rectMap.get(edge.to);
      if (!fromR || !toR) return;

      const isCritical = Boolean(edge.is_critical);
      let d = "";
      let anchor = { x: (fromR.cx + toR.cx) / 2, y: (fromR.cy + toR.cy) / 2 };

      if (toR.left >= fromR.right + 10) {
        // Left-to-right across stage columns
        const startX = fromR.right;
        const startY = fromR.cy;
        const endX = toR.left;
        const endY = toR.cy;
        const dx = Math.max(24, (endX - startX) * 0.48);
        d = `M ${startX.toFixed(1)} ${startY.toFixed(1)} C ${(startX + dx).toFixed(1)} ${startY.toFixed(1)}, ${(endX - dx).toFixed(1)} ${endY.toFixed(1)}, ${endX.toFixed(1)} ${endY.toFixed(1)}`;
        anchor = { x: (startX + endX) / 2, y: (startY + endY) / 2 };
      } else if (toR.top >= fromR.bottom + 8) {
        // Top-to-bottom within same stage column or stacked mobile view
        const startX = fromR.cx;
        const startY = fromR.bottom;
        const endX = toR.cx;
        const endY = toR.top;
        const dy = Math.max(18, (endY - startY) * 0.5);
        d = `M ${startX.toFixed(1)} ${startY.toFixed(1)} C ${startX.toFixed(1)} ${(startY + dy).toFixed(1)}, ${endX.toFixed(1)} ${(endY - dy).toFixed(1)}, ${endX.toFixed(1)} ${endY.toFixed(1)}`;
        anchor = { x: (startX + endX) / 2, y: (startY + endY) / 2 };
      } else {
        // Same row or upward return arc routed cleanly outside
        const gutterX = Math.max(8, Math.min(fromR.left, toR.left) - 20);
        const startX = fromR.left;
        const startY = fromR.cy;
        const endX = toR.left;
        const endY = toR.cy;
        d = `M ${startX.toFixed(1)} ${startY.toFixed(1)} C ${gutterX.toFixed(1)} ${startY.toFixed(1)}, ${gutterX.toFixed(1)} ${endY.toFixed(1)}, ${endX.toFixed(1)} ${endY.toFixed(1)}`;
        anchor = { x: gutterX, y: (startY + endY) / 2 };
      }

      paths.push(
        `<path class="wf-edge-path ${isCritical ? "is-critical" : ""}" d="${d}" fill="none" data-edge-idx="${idx}" />`
      );

      const toNode = nodes.find((n) => n.id === edge.to);
      if (isCritical || (toNode && toNode.es > 0)) {
        pendingLabels.push({
          text: isCritical ? "CPM" : `ES ${Number(toNode?.es || 0).toFixed(0)}d`,
          critical: isCritical,
          anchor,
        });
      }
    });

    this.svgEl.innerHTML = paths.join("");
    this.labelsEl.innerHTML = pendingLabels
      .map(
        (lbl, i) =>
          `<span class="wf-edge-label ${lbl.critical ? "is-critical" : ""}" data-lbl="${i}">${escapeHtml(lbl.text)}</span>`
      )
      .join("");

    const labelEls = Array.from(this.labelsEl.querySelectorAll(".wf-edge-label"));
    const placedRects = [];
    const overlapsAny = (cand, rects, pad = 4) =>
      rects.some(
        (r) =>
          cand.left < r.right + pad &&
          cand.right + pad > r.left &&
          cand.top < r.bottom + pad &&
          cand.bottom + pad > r.top
      );

    labelEls.forEach((el, i) => {
      const info = pendingLabels[i];
      if (!info) return;
      const lw = el.offsetWidth || 36;
      const lh = el.offsetHeight || 18;
      let left = Math.max(4, Math.min(width - lw - 4, info.anchor.x - lw / 2));
      let top = Math.max(4, Math.min(height - lh - 4, info.anchor.y - lh / 2));
      let box = { left, top, right: left + lw, bottom: top + lh };

      if (overlapsAny(box, allNodeRects, 3) || overlapsAny(box, placedRects, 4)) {
        const offsets = [
          [0, -14],
          [0, 14],
          [-24, 0],
          [24, 0],
          [-24, -14],
          [24, 14],
        ];
        for (const [dx, dy] of offsets) {
          const nl = Math.max(4, Math.min(width - lw - 4, left + dx));
          const nt = Math.max(4, Math.min(height - lh - 4, top + dy));
          const nb = { left: nl, top: nt, right: nl + lw, bottom: nt + lh };
          if (!overlapsAny(nb, allNodeRects, 3) && !overlapsAny(nb, placedRects, 4)) {
            left = nl;
            top = nt;
            box = nb;
            break;
          }
        }
      }
      placedRects.push(box);
      el.style.left = `${Math.round(left)}px`;
      el.style.top = `${Math.round(top)}px`;
    });
  }
}

export default WorkflowViz;
