/**
 * Pure REST API client for the SubGuard Flask backend.
 * Uses the /api prefix (proxied to http://127.0.0.1:5000 in Vite dev and
 * registered natively on Flask under /api for production builds).
 */

const API_BASE = "/api";

export class ApiError extends Error {
  constructor(message, status, payload = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    const text = await response.text();
    data = text ? { message: text } : null;
  }

  if (!response.ok) {
    const message =
      (data && (data.error || data.message)) ||
      `Request failed with HTTP ${response.status}`;
    throw new ApiError(message, response.status, data);
  }
  return { status: response.status, data };
}

export async function checkHealth() {
  const { data } = await requestJson("/health");
  return data;
}

export async function uploadTransactionsCsv(file) {
  const formData = new FormData();
  formData.append("file", file);
  const { status, data } = await requestJson("/upload", {
    method: "POST",
    body: formData,
  });
  return { status, ...data };
}

export async function runAnalysis() {
  const { data } = await requestJson("/analyze");
  return data;
}

export async function fetchSubscriptions(statusFilter = "") {
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  const { data } = await requestJson(`/subscriptions${query}`);
  return Array.isArray(data) ? data : [];
}

export async function fetchAlerts(unreadOnly = false) {
  const query = unreadOnly ? "?unread_only=true" : "";
  const { data } = await requestJson(`/alerts${query}`);
  return Array.isArray(data) ? data : [];
}

export async function markAlertRead(alertId, isRead = true) {
  const { data } = await requestJson(`/alerts/${alertId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_read: Boolean(isRead) }),
  });
  return data;
}

export async function fetchWhitelist() {
  const { data } = await requestJson("/whitelist");
  return Array.isArray(data) ? data : [];
}

export async function upsertWhitelist(merchant, category = "") {
  const payload = { merchant: merchant.trim() };
  if (category && category.trim()) {
    payload.category = category.trim();
  }
  const { data } = await requestJson("/whitelist", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return data;
}

export async function deleteWhitelist(whitelistId) {
  const { data } = await requestJson(`/whitelist/${whitelistId}`, {
    method: "DELETE",
  });
  return data;
}

export async function fetchTransactions(params = {}) {
  const searchParams = new URLSearchParams();
  if (params.merchantKey) searchParams.set("merchant_key", params.merchantKey);
  if (params.status) searchParams.set("status", params.status);
  if (params.search) searchParams.set("search", params.search);
  const qs = searchParams.toString();
  const { data } = await requestJson(`/transactions${qs ? `?${qs}` : ""}`);
  return Array.isArray(data) ? data : [];
}

export async function fetchSampleCsv(dataset = "clean") {
  const { data } = await requestJson(
    `/sample-csv?dataset=${encodeURIComponent(dataset)}`
  );
  return data;
}
