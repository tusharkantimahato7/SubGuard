import React from "react";
import { AlertCircle, Database, RefreshCw, Upload } from "lucide-react";

export function LoadingSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading dashboard data">
      <div className="h-20 animate-pulse rounded-card border border-line bg-surface" />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <div
            key={i}
            className="h-28 animate-pulse rounded-card border border-line bg-surface"
          />
        ))}
      </div>
      <div className="h-72 animate-pulse rounded-card border border-line bg-surface" />
      <div className="h-64 animate-pulse rounded-card border border-line bg-surface" />
    </div>
  );
}

export function ApiErrorPanel({ message, onRetry }) {
  return (
    <div
      role="alert"
      className="rounded-card border border-danger/30 bg-danger-soft p-6 text-ink"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <h2 className="text-base font-semibold text-danger">Backend API unavailable</h2>
          <p className="mt-1 text-sm text-ink">{message}</p>
          <p className="mt-2 text-xs text-muted">
            Start the Flask server from the project root with{" "}
            <code className="rounded bg-surface px-1.5 py-0.5 font-mono text-ink">
              .\.venv\Scripts\python.exe -m backend.app
            </code>{" "}
            and retry.
          </p>
          <button
            type="button"
            onClick={onRetry}
            className="mt-4 inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Retry connection
          </button>
        </div>
      </div>
    </div>
  );
}

export function EmptyWorkspaceBanner({ onImport, onLoadDemo, busy }) {
  return (
    <section className="rounded-card border border-line bg-surface p-6 shadow-card">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
        <div className="max-w-2xl">
          <h2 className="text-base font-semibold text-ink">
            No transaction statements imported yet
          </h2>
          <p className="mt-1 text-sm text-muted">
            Upload a transaction CSV to detect recurring mandates, unexpected price hikes,
            free-trial traps, and essential bills — or load the built-in synthetic demo dataset
            (106 synthetic transactions across 16 merchants) straight through the live API.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onImport}
            className="inline-flex h-10 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Import Transactions
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onLoadDemo}
            className="inline-flex h-10 items-center gap-1.5 rounded-control border border-line bg-surface px-4 text-sm font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
          >
            <Database className="h-4 w-4 text-muted" aria-hidden="true" />
            {busy ? "Loading demo data..." : "Load Synthetic Demo Data"}
          </button>
        </div>
      </div>
    </section>
  );
}
