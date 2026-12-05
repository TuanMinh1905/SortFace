const API_BASE = "http://127.0.0.1:8765";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Loi ket noi (${res.status})`);
  }
  return data;
}

export const api = {
  baseUrl: API_BASE,
  health: () => request("/api/health"),
  startScan: (payload) =>
    request("/api/scan/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  scanStatus: (jobId) => request(`/api/scan/status/${jobId}`),
  cancelScan: (jobId) => request(`/api/scan/cancel/${jobId}`, { method: "POST" }),
  recluster: (jobId, similarityThreshold) =>
    request("/api/session/recluster", {
      method: "POST",
      body: JSON.stringify({
        job_id: jobId,
        similarity_threshold: similarityThreshold,
      }),
    }),
  executeMove: (payload) =>
    request("/api/execute/move", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getHistory: () => request("/api/history"),
  undoHistory: (txId) => request(`/api/history/${txId}/undo`, { method: "POST" }),
  getLatestSession: () => request("/api/session/latest"),
  saveLatestSession: (payload) =>
    request("/api/session/latest", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  openFolder: (folderPath) =>
    request("/api/open-folder", {
      method: "POST",
      body: JSON.stringify({ path: folderPath }),
    }),
  thumbUrl: (thumbId) => (thumbId ? `${API_BASE}/api/media/thumb/${thumbId}` : ""),
  mediaUrl: (filePath) => `${API_BASE}/api/media/file?path=${encodeURIComponent(filePath)}`,
};

