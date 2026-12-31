import React from "react";
import { CheckCircle2, Cpu, Info, Lock, RefreshCw, RotateCcw, Sliders } from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";

const CONFIG_RULES = [
  { rule: "Recurrence minimum charges", value: "3 occurrences (weekly 7±2d, monthly 30±4d, yearly 365±10d)" },
  { rule: "Recurrence amount tolerance", value: "±5% around median amount; >=80% matching date gaps" },
  { rule: "Price hike threshold", value: "Strictly >15% above earlier median and >=₹10.00" },
  { rule: "Suspicious jump threshold", value: "Unknown merchant, >150% above earlier median and >=₹100.00" },
  { rule: "Free-trial trap rule", value: "New merchant, first charge <=₹50.00 followed 3–14d later by >=5x & >=₹100.00" },
  { rule: "Essential bill protection", value: "16 built-in keywords + user whitelist; routine swings <=40% ignored" },
];

export function SettingsPage() {
  const {
    health,
    isLocalMode,
    busyAction,
    handleRunAnalysis,
    handleLoadSampleDataset,
    handleResetDemoData,
  } = useSecurityData();

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-ink">Settings &amp; monitoring policy</h2>
        <p className="text-sm text-muted">
          Inspect active engine thresholds, API status, and workspace boundaries
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-card border border-line bg-surface p-5 shadow-card">
          <div className="flex items-center gap-2">
            <Sliders className="h-4 w-4 text-accent" aria-hidden="true" />
            <h3 className="text-base font-semibold text-ink">Active detection thresholds</h3>
          </div>
          <p className="mt-1 text-xs text-muted">
            Loaded from <code className="rounded bg-canvas px-1.5 py-0.5 font-mono text-ink">config/settings.yaml</code> (read-only in UI so threshold changes remain version-controlled).
          </p>
          <dl className="mt-4 divide-y divide-line text-sm">
            {CONFIG_RULES.map((item) => (
              <div key={item.rule} className="py-2.5">
                <dt className="font-medium text-ink">{item.rule}</dt>
                <dd className="mt-0.5 text-xs text-muted">{item.value}</dd>
              </div>
            ))}
          </dl>
        </section>

        <div className="space-y-6">
          <section className="rounded-card border border-line bg-surface p-5 shadow-card">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-ink">
                {isLocalMode ? "Execution engine" : "Backend connection"}
              </h3>
              {isLocalMode ? (
                <span className="inline-flex items-center gap-1 rounded-md border border-accent/25 bg-accent-soft px-2.5 py-0.5 text-xs font-medium text-accent">
                  <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
                  Local Browser Mode
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-md bg-success-soft px-2.5 py-0.5 text-xs font-medium text-success">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {health?.status === "ok" ? "Connected" : "Checking..."}
                </span>
              )}
            </div>
            <p className="mt-1 text-xs text-muted">
              {isLocalMode
                ? "Running client-side detection engine (localFirewall.ts) with browser localStorage. Set VITE_API_BASE_URL to connect a remote Flask server."
                : `Service: ${health?.service || "subguard"}, SQLite integer-paise storage, pure-Python detection engine`}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busyAction}
                onClick={handleRunAnalysis}
                className="inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-3.5 text-xs font-medium text-surface hover:bg-accent-hover disabled:opacity-50"
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Re-run detection now
              </button>
              <button
                type="button"
                disabled={busyAction}
                onClick={handleResetDemoData}
                className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                Reset Demo Data
              </button>
              <button
                type="button"
                disabled={busyAction}
                onClick={() => handleLoadSampleDataset("clean")}
                className="inline-flex h-9 items-center rounded-control border border-line bg-surface px-3.5 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
              >
                Load synthetic clean CSV
              </button>
              <button
                type="button"
                disabled={busyAction}
                onClick={() => handleLoadSampleDataset("messy")}
                className="inline-flex h-9 items-center rounded-control border border-line bg-surface px-3.5 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
              >
                Load synthetic messy CSV
              </button>
            </div>
          </section>

          <section className="rounded-card border border-line bg-surface p-5 shadow-card">
            <div className="flex items-center gap-2">
              <Lock className="h-4 w-4 text-accent" aria-hidden="true" />
              <h3 className="text-base font-semibold text-ink">
                Security boundaries &amp; development roadmap
              </h3>
            </div>
            <ul className="mt-3 space-y-2.5 text-xs text-muted">
              <li className="flex items-start gap-2">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                <span>
                  <strong className="text-ink">CSV-only monitoring:</strong> SubGuard never asks
                  for bank passwords, UPI PINs, OTPs, or card CVVs, and does not automatically
                  block real bank mandates.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" aria-hidden="true" />
                <span>
                  <strong className="text-ink">Email / SMS renewal notifications:</strong> In
                  development. Outbound messaging providers are not connected in this local build.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" aria-hidden="true" />
                <span>
                  <strong className="text-ink">Multi-user authentication:</strong> In development.
                  This workspace currently operates in local single-user mode.
                </span>
              </li>
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
