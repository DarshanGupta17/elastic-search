const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.error || res.statusText);
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),
  datasetInfo: () => request("/api/dataset/info"),
  datasetFacets: () => request("/api/dataset/facets"),
  datasetWarm: () => request("/api/dataset/warm", { method: "POST" }),
  uploadDataset: async (file) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${API}/api/dataset/upload`, { method: "POST", body: fd });
    return res.json();
  },
  indexCreate: (body) => request("/api/index/create", { method: "POST", body: JSON.stringify(body) }),
  indexStart: (body) => request("/api/index/start", { method: "POST", body: JSON.stringify(body) }),
  indexPause: () => request("/api/index/pause", { method: "POST" }),
  indexResume: (body) => request("/api/index/resume", { method: "POST", body: JSON.stringify(body) }),
  indexReset: () => request("/api/index/reset", { method: "POST" }),
  indexProgress: () => request("/api/index/progress"),
  indexSettings: (body) => request("/api/index/settings", { method: "PUT", body: JSON.stringify(body) }),
  indexStats: () => request("/api/index/stats"),
  search: (body) => request("/api/search", { method: "POST", body: JSON.stringify(body) }),
  analyze: (body) => request("/api/analyze", { method: "POST", body: JSON.stringify(body) }),
  shards: () => request("/api/shards"),
  searchShards: (id) => request(`/api/search-shards?id=${encodeURIComponent(id)}`),
  analyticsCategories: () => request("/api/analytics/categories"),
  analyticsBrands: () => request("/api/analytics/brands"),
  analyticsPrices: () => request("/api/analytics/prices"),
  analyticsRatings: () => request("/api/analytics/ratings"),
  analyticsSession: () => request("/api/analytics/session"),
  clusterHealth: () => request("/api/cluster/health"),
  clusterStats: () => request("/api/cluster/stats"),
  indexSettingsGet: () => request("/api/index/settings"),
  indexMapping: () => request("/api/index/mapping"),
  wsUrl: () => {
    const base = API.replace(/^http/, "ws");
    return `${base}/ws/indexing`;
  },
};