/**
 * REST API client for SubGuard with automatic Local Browser Mode fallback.
 *
 * Resolution order:
 *  1. If VITE_API_BASE_URL is configured -> send requests to that backend URL.
 *  2. Else on localhost / 127.0.0.1 -> probe /api/health once; if Flask responds
 *     with valid JSON, use live local Flask (/api); otherwise fall back to
 *     client-side localFirewall.ts + localStorage.
 *  3. Else (e.g., static GitHub Pages host with no VITE_API_BASE_URL) -> use
 *     localFirewall.ts + localStorage immediately with zero 404 console noise.
 */

import {
  localCheckHealth,
  localDeleteWhitelist,
  localFetchAlerts,
  localFetchSampleCsv,
  localFetchSubscriptions,
  localFetchTransactions,
  localFetchWhitelist,
  localMarkAlertRead,
  localResetDemoData,
  localRunAnalysis,
  localUploadTransactionsCsv,
  localUpsertWhitelist,
} from "../lib/localFirewall";

const CONFIGURED_API_URL = String(import.meta.env.VITE_API_BASE_URL || "")
  .trim()
  .replace(/\/+$/, "");

let resolvedMode = CONFIGURED_API_URL ? "remote" : null;
let modeProbePromise = null;

function isLocalhostOrigin() {
  if (typeof window === "undefined") return false;
  const host = window.location.hostname;
  return host === "localhost" || host === "127.0.0.1" || host === "[::1]";
}

function getHttpApiBase() {
  return CONFIGURED_API_URL || "/api";
}

export function getExecutionMode() {
  if (resolvedMode) return resolvedMode;
  if (CONFIGURED_API_URL) return "remote";
  return isLocalhostOrigin() ? "backend" : "local";
}

export class ApiError extends Error {
  constructor(message, status, payload = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.payload = payload;
  }
}

function looksLikeHtml(contentType, bodyText) {
  if (contentType.toLowerCase().includes("text/html")) return true;
  const trimmed = (bodyText || "").trimStart().toLowerCase();
  return (
    trimmed.startsWith("<!doctype") ||
    trimmed.startsWith("<html") ||
    trimmed.startsWith("<head") ||
    trimmed.startsWith("<body")
  );
}

function formatHtmlErrorMessage(status) {
  if (status === 404) {
    return "Backend API endpoint not found (HTTP 404). No Flask server is responding at this URL.";
  }
  return `Backend server returned an HTML error page instead of JSON (HTTP ${status}). Verify VITE_API_BASE_URL or use Local Browser Mode.`;
}

async function requestJson(path, options = {}) {
  const base = getHttpApiBase();
  const response = await fetch(`${base}${path}`, options);
  const contentType = response.headers.get("content-type") || "";
  let data = null;

  if (contentType.toLowerCase().includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      throw new ApiError(
        `Backend returned malformed JSON (HTTP ${response.status}).`,
        response.status,
        null
      );
    }
  } else {
    const text = await response.text();
    if (looksLikeHtml(contentType, text)) {
      throw new ApiError(formatHtmlErrorMessage(response.status), response.status, null);
    }
    const cleanText = text.trim();
    const shortText =
      cleanText.length > 180 ? `${cleanText.slice(0, 180)}...` : cleanText;
    data = shortText ? { message: shortText } : null;
  }

  if (!response.ok) {
    const message =
      (data && (data.error || data.message)) ||
      `Request failed with HTTP ${response.status}.`;
    throw new ApiError(message, response.status, data);
  }
  return { status: response.status, data };
}

async function ensureExecutionMode() {
  if (resolvedMode) return resolvedMode;

  if (CONFIGURED_API_URL) {
    resolvedMode = "remote";
    return resolvedMode;
  }

  // Static deployment (e.g., GitHub Pages) with no VITE_API_BASE_URL configured
  if (!isLocalhostOrigin()) {
    resolvedMode = "local";
    return resolvedMode;
  }

  // On localhost without VITE_API_BASE_URL, probe local Flask once and fall back cleanly
  if (!modeProbePromise) {
    modeProbePromise = (async () => {
      try {
        const { data } = await requestJson("/health");
        if (data && data.status === "ok") {
          resolvedMode = "backend";
          return resolvedMode;
        }
      } catch {
        // Local Flask not running — use Local Browser Mode automatically
      }
      resolvedMode = "local";
      return resolvedMode;
    })();
  }
  return modeProbePromise;
}

export async function checkHealth() {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localCheckHealth();
  }
  const { data } = await requestJson("/health");
  return { ...data, mode };
}

export async function uploadTransactionsCsv(file) {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    try {
      return await localUploadTransactionsCsv(file);
    } catch (err) {
      throw new ApiError(
        err?.message || "CSV validation failed; no rows were imported.",
        err?.status || 400,
        err?.payload || null
      );
    }
  }
  const formData = new FormData();
  formData.append("file", file);
  const { status, data } = await requestJson("/upload", {
    method: "POST",
    body: formData,
  });
  return { status, ...data };
}

export async function runAnalysis() {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localRunAnalysis();
  }
  const { data } = await requestJson("/analyze");
  return data;
}

export async function fetchSubscriptions(statusFilter = "") {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localFetchSubscriptions(statusFilter);
  }
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  const { data } = await requestJson(`/subscriptions${query}`);
  return Array.isArray(data) ? data : [];
}

export async function fetchAlerts(unreadOnly = false) {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localFetchAlerts(unreadOnly);
  }
  const query = unreadOnly ? "?unread_only=true" : "";
  const { data } = await requestJson(`/alerts${query}`);
  return Array.isArray(data) ? data : [];
}

export async function markAlertRead(alertId, isRead = true) {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    try {
      return localMarkAlertRead(alertId, isRead);
    } catch (err) {
      throw new ApiError(err?.message || "Alert not found.", 404);
    }
  }
  const { data } = await requestJson(`/alerts/${alertId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_read: Boolean(isRead) }),
  });
  return data;
}

export async function fetchWhitelist() {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localFetchWhitelist();
  }
  const { data } = await requestJson("/whitelist");
  return Array.isArray(data) ? data : [];
}

export async function upsertWhitelist(merchant, category = "") {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    try {
      return localUpsertWhitelist(merchant, category);
    } catch (err) {
      throw new ApiError(err?.message || "Invalid merchant name.", 400);
    }
  }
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
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    try {
      return localDeleteWhitelist(whitelistId);
    } catch (err) {
      throw new ApiError(err?.message || "Whitelist entry not found.", 404);
    }
  }
  const { data } = await requestJson(`/whitelist/${whitelistId}`, {
    method: "DELETE",
  });
  return data;
}

export async function fetchTransactions(params = {}) {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localFetchTransactions(params);
  }
  const searchParams = new URLSearchParams();
  if (params.merchantKey) searchParams.set("merchant_key", params.merchantKey);
  if (params.status) searchParams.set("status", params.status);
  if (params.search) searchParams.set("search", params.search);
  const qs = searchParams.toString();
  const { data } = await requestJson(`/transactions${qs ? `?${qs}` : ""}`);
  return Array.isArray(data) ? data : [];
}

export async function fetchSampleCsv(dataset = "clean") {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return localFetchSampleCsv(dataset);
  }
  const { data } = await requestJson(
    `/sample-csv?dataset=${encodeURIComponent(dataset)}`
  );
  return data;
}

export async function resetDemoWorkspace() {
  const mode = await ensureExecutionMode();
  if (mode === "local") {
    return { mode: "local", analysis: localResetDemoData() };
  }
  // When connected to a live Flask backend, re-load synthetic clean CSV safely
  const sample = await fetchSampleCsv("clean");
  const blob = new Blob([sample.csv_text], { type: "text/csv" });
  const file = new File([blob], sample.filename, { type: "text/csv" });
  await uploadTransactionsCsv(file);
  const analysis = await runAnalysis();
  return { mode, analysis };
}
