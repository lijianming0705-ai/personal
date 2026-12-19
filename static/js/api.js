export class ApiError extends Error {
  constructor(status, code, detail, payload = null) {
    super(detail || code || `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.code = code || "HTTP_ERROR";
    this.detail = detail || this.message;
    this.payload = payload;
  }
}

async function requestJson(url, options = {}) {
  const opts = {
    headers: {
      ...(options.body && !(options.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(options.headers || {}),
    },
    ...options,
  };
  const res = await fetch(url, opts);
  const text = await res.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!res.ok) {
    const code = (data && data.code) || `HTTP_${res.status}`;
    const detail = (data && (data.detail || data.message)) || res.statusText || "Request failed";
    throw new ApiError(res.status, code, detail, data);
  }
  return data;
}

async function streamSse(url, payload, handlers = {}) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal: handlers.signal,
  });

  if (!res.ok) {
    const text = await res.text();
    let data = null;
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
    throw new ApiError(
      res.status,
      (data && data.code) || `HTTP_${res.status}`,
      (data && data.detail) || res.statusText,
      data
    );
  }

  if (!res.body) {
    throw new ApiError(500, "NO_STREAM", "Response stream unavailable");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const dispatchEvent = (rawBlock) => {
    const lines = rawBlock.split(/\r?\n/);
    const dataLines = [];
    for (const line of lines) {
      if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }
    if (!dataLines.length) return;
    const rawJson = dataLines.join("\n").trim();
    if (!rawJson || rawJson === "[DONE]") return;
    try {
      const evt = JSON.parse(rawJson);
      if (handlers.onEvent) handlers.onEvent(evt);
    } catch {
      // Ignore malformed chunk framing without crashing SSE UI
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      if (block.trim()) dispatchEvent(block);
    }
  }
  buffer += decoder.decode();
  if (buffer.trim()) {
    for (const block of buffer.split(/\n\n+/)) {
      if (block.trim()) dispatchEvent(block);
    }
  }
}

export const api = {
  getStatus: () => requestJson("/api/status"),
  updateConfig: (payload) =>
    requestJson("/api/config", { method: "POST", body: JSON.stringify(payload) }),

  getProfileCountdown: () => requestJson("/api/profile/countdown"),
  updateProfile: (payload) =>
    requestJson("/api/profile", { method: "PUT", body: JSON.stringify(payload) }),

  getEnergy: (days = 14) => requestJson(`/api/energy?days=${encodeURIComponent(days)}`),
  logEnergy: (payload) =>
    requestJson("/api/energy", { method: "POST", body: JSON.stringify(payload) }),

  listProjects: (status = "") => {
    const q = status ? `?status=${encodeURIComponent(status)}` : "";
    return requestJson(`/api/projects${q}`);
  },
  createProject: (payload) =>
    requestJson("/api/projects", { method: "POST", body: JSON.stringify(payload) }),
  getProject: (id) => requestJson(`/api/projects/${encodeURIComponent(id)}`),
  patchProject: (id, payload) =>
    requestJson(`/api/projects/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProject: (id) =>
    requestJson(`/api/projects/${encodeURIComponent(id)}`, { method: "DELETE" }),

  getProjectStages: (id) => requestJson(`/api/projects/${encodeURIComponent(id)}/stages`),
  patchChecklistItem: (itemId, payload) =>
    requestJson(`/api/checklists/${encodeURIComponent(itemId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  addChecklistItem: (projectId, payload) =>
    requestJson(`/api/projects/${encodeURIComponent(projectId)}/checklists`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  advanceStage: (projectId, force = false) =>
    requestJson(`/api/projects/${encodeURIComponent(projectId)}/advance-stage`, {
      method: "POST",
      body: JSON.stringify({ force }),
    }),

  streamMentorAsk: (projectId, payload, handlers) =>
    streamSse(`/api/projects/${encodeURIComponent(projectId)}/mentor/ask/stream`, payload, handlers),
  listQa: (projectId, stageNum = null) => {
    const q = stageNum ? `?stage_num=${encodeURIComponent(stageNum)}` : "";
    return requestJson(`/api/projects/${encodeURIComponent(projectId)}/qa${q}`);
  },
  deleteQa: (qaId) =>
    requestJson(`/api/qa/${encodeURIComponent(qaId)}`, { method: "DELETE" }),

  listDocuments: (params = {}) => {
    const sp = new URLSearchParams();
    if (params.project_id) sp.set("project_id", params.project_id);
    if (params.stage_num !== undefined && params.stage_num !== null && params.stage_num !== "") {
      sp.set("stage_num", String(params.stage_num));
    }
    const qs = sp.toString() ? `?${sp.toString()}` : "";
    return requestJson(`/api/documents${qs}`);
  },
  createDocument: (payload) =>
    requestJson("/api/documents", { method: "POST", body: JSON.stringify(payload) }),
  uploadDocument: (formData) =>
    requestJson("/api/documents/upload", { method: "POST", body: formData }),
  updateDocument: (docId, payload) =>
    requestJson(`/api/documents/${encodeURIComponent(docId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteDocument: (docId) =>
    requestJson(`/api/documents/${encodeURIComponent(docId)}`, { method: "DELETE" }),

  searchRag: ({ q, project_id = "", stage_num = "", limit = 8 }) => {
    const sp = new URLSearchParams();
    sp.set("q", q || "");
    if (project_id) sp.set("project_id", project_id);
    if (stage_num !== "" && stage_num !== null && stage_num !== undefined) {
      sp.set("stage_num", String(stage_num));
    }
    sp.set("limit", String(limit));
    return requestJson(`/api/rag/search?${sp.toString()}`);
  },
  syncDocs: () => requestJson("/api/rag/sync-docs", { method: "POST" }),

  getWorkflow: (projectId) => requestJson(`/api/projects/${encodeURIComponent(projectId)}/workflow`),
  createWorkflowNode: (projectId, payload) =>
    requestJson(`/api/projects/${encodeURIComponent(projectId)}/workflow/nodes`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  patchWorkflowNode: (nodeId, payload) =>
    requestJson(`/api/workflow/nodes/${encodeURIComponent(nodeId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteWorkflowNode: (nodeId) =>
    requestJson(`/api/workflow/nodes/${encodeURIComponent(nodeId)}`, { method: "DELETE" }),

  listRisks: (projectId) => requestJson(`/api/projects/${encodeURIComponent(projectId)}/risks`),
  scanRisks: (projectId) =>
    requestJson(`/api/projects/${encodeURIComponent(projectId)}/risks/scan`, { method: "POST" }),
  ackRisk: (riskId, acknowledged) =>
    requestJson(`/api/risks/${encodeURIComponent(riskId)}`, {
      method: "PATCH",
      body: JSON.stringify({ acknowledged }),
    }),

  streamDecision: (projectId, payload, handlers) =>
    streamSse(`/api/projects/${encodeURIComponent(projectId)}/decision/stream`, payload, handlers),
  listDecisions: (projectId) =>
    requestJson(`/api/projects/${encodeURIComponent(projectId)}/decisions`),
};
