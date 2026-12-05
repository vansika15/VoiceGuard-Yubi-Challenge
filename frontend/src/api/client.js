const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { message: text };
  }

  if (!res.ok) {
    const errMsg =
      data?.message ||
      data?.detail ||
      `Request failed with status ${res.status}`;
    const error = new Error(errMsg);
    error.status = res.status;
    error.payload = data;
    throw error;
  }
  return data;
}

function buildQuery(params) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== "") {
      qs.set(key, String(val));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export function fetchHealth() {
  return request("/health");
}

export function fetchArchitecture() {
  return request("/architecture");
}

export function fetchDashboardSummary(filters = {}) {
  const qs = buildQuery({
    start_date: filters.startDate ? new Date(`${filters.startDate}T00:00:00Z`).toISOString() : undefined,
    end_date: filters.endDate ? new Date(`${filters.endDate}T23:59:59Z`).toISOString() : undefined,
    category: filters.category || undefined,
    severity: filters.severity || undefined,
  });
  return request(`/dashboard/summary${qs}`);
}

export function fetchAudits(filters = {}) {
  const qs = buildQuery({
    q: filters.q || undefined,
    severity: filters.severity || undefined,
    category: filters.category || undefined,
    start_date: filters.startDate ? new Date(`${filters.startDate}T00:00:00Z`).toISOString() : undefined,
    end_date: filters.endDate ? new Date(`${filters.endDate}T23:59:59Z`).toISOString() : undefined,
    is_safe: filters.isSafe === "" || filters.isSafe === undefined ? undefined : filters.isSafe,
    limit: filters.limit ?? 20,
    offset: filters.offset ?? 0,
  });
  return request(`/conversations${qs}`);
}

export function fetchAuditDetail(conversationId) {
  return request(`/conversations/${encodeURIComponent(conversationId)}`);
}

export function auditSingleConversation(payload) {
  return request("/conversations/audit", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function auditBatchConversations(conversations) {
  return request("/conversations/audit/batch", {
    method: "POST",
    body: JSON.stringify({ conversations }),
  });
}

export function seedSyntheticDataset() {
  return request("/conversations/seed-synthetic", {
    method: "POST",
  });
}

export function fetchPolicies() {
  return request("/policies");
}

export function togglePolicyRule(ruleId, enabled) {
  return request(`/policies/${encodeURIComponent(ruleId)}`, {
    method: "PATCH",
    body: JSON.stringify({ enabled }),
  });
}

export function reloadPolicies() {
  return request("/policies/reload", {
    method: "POST",
  });
}

export function fetchFailures(limit = 50, offset = 0) {
  return request(`/failures?limit=${limit}&offset=${offset}`);
}
