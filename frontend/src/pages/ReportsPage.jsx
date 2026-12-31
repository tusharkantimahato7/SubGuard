import React from "react";
import { Download, FileJson, FileSpreadsheet, ShieldCheck } from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { StatusBadge } from "../components/StatusBadge";
import {
  ApiErrorPanel,
  EmptyWorkspaceBanner,
  LoadingSkeleton,
} from "../components/StatePanels";
import { formatInrFromPaise, formatTimestamp } from "../services/format";

function triggerDownload(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export function ReportsPage() {
  const {
    loading,
    busyAction,
    error,
    analysis,
    subscriptions,
    alerts,
    transactions,
    whitelist,
    setImportModalOpen,
    handleLoadSampleDataset,
    refreshAll,
  } = useSecurityData();

  const handleExportJson = () => {
    const payload = {
      generated_at: new Date().toISOString(),
      monitoring_scope: "CSV statement analysis only (no live bank blocking)",
      summary: analysis,
      subscriptions,
      alerts,
      essential_whitelist: whitelist,
    };
    triggerDownload(
      "subguard-security-report.json",
      JSON.stringify(payload, null, 2),
      "application/json"
    );
  };

  const handleExportCsv = () => {
    const header =
      "merchant,status,previous_amount_rupees,current_amount_rupees,frequency_days,last_paid_date,next_expected_date,notes";
    const rows = subscriptions.map((s) =>
      [
        s.merchant,
        s.status,
        s.previous_amount_rupees || "",
        s.current_amount_rupees,
        s.frequency_days || "",
        s.last_paid_date,
        s.next_expected_date || "",
        `"${String(s.notes || "").replace(/"/g, '""')}"`,
      ].join(",")
    );
    triggerDownload(
      "subguard-subscriptions-report.csv",
      `${header}\n${rows.join("\n")}\n`,
      "text/csv"
    );
  };

  if (loading) return <LoadingSkeleton />;
  if (error) return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-ink">Security reports &amp; exports</h2>
          <p className="text-sm text-muted">
            Export auditable summaries of analyzed subscriptions, alerts, and essential protections
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={subscriptions.length === 0}
            onClick={handleExportCsv}
            className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-sm font-medium text-ink hover:bg-surface-subtle disabled:opacity-40"
          >
            <FileSpreadsheet className="h-4 w-4 text-success" aria-hidden="true" />
            Export CSV
          </button>
          <button
            type="button"
            disabled={subscriptions.length === 0}
            onClick={handleExportJson}
            className="inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover disabled:opacity-40"
          >
            <FileJson className="h-4 w-4" aria-hidden="true" />
            Export JSON report
          </button>
        </div>
      </div>

      {transactions.length === 0 ? (
        <EmptyWorkspaceBanner
          onImport={() => setImportModalOpen(true)}
          onLoadDemo={() => handleLoadSampleDataset("clean")}
          busy={busyAction}
        />
      ) : (
        <>
          <section className="rounded-card border border-line bg-surface p-5 shadow-card">
            <div className="flex items-center justify-between gap-3 border-b border-line pb-4">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="h-5 w-5 text-accent" aria-hidden="true" />
                <div>
                  <h3 className="text-base font-semibold text-ink">
                    Latest analysis audit snapshot
                  </h3>
                  <p className="text-xs text-muted">
                    Generated {formatTimestamp(analysis?.analyzed_at)}
                  </p>
                </div>
              </div>
              <Download className="h-4 w-4 text-muted" aria-hidden="true" />
            </div>

            <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div>
                <div className="text-xs text-muted">Transactions analyzed</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-ink">
                  {analysis?.transactions_analyzed ?? transactions.length}
                </div>
              </div>
              <div>
                <div className="text-xs text-muted">Unique merchants</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-ink">
                  {analysis?.merchants_analyzed ?? 0}
                </div>
              </div>
              <div>
                <div className="text-xs text-muted">Tracked mandates</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-ink">
                  {subscriptions.length}
                </div>
              </div>
              <div>
                <div className="text-xs text-muted">Active security alerts</div>
                <div className="mt-1 text-xl font-semibold tabular-nums text-danger">
                  {alerts.length}
                </div>
              </div>
            </div>
          </section>

          <section className="rounded-card border border-line bg-surface shadow-card">
            <div className="border-b border-line px-5 py-4">
              <h3 className="text-base font-semibold text-ink">Classified recurring summary</h3>
              <p className="text-sm text-muted">
                All monetary values formatted directly from integer paise stored in SQLite
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] border-collapse text-left text-sm">
                <thead className="border-b border-line bg-canvas text-xs font-medium text-muted">
                  <tr>
                    <th scope="col" className="px-4 py-3">Merchant</th>
                    <th scope="col" className="px-4 py-3">Classification</th>
                    <th scope="col" className="px-4 py-3 text-right">Latest charge</th>
                    <th scope="col" className="px-4 py-3">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {subscriptions.map((sub) => (
                    <tr key={sub.id}>
                      <th scope="row" className="px-4 py-3 font-medium text-ink">
                        {sub.merchant}
                      </th>
                      <td className="px-4 py-3">
                        <StatusBadge status={sub.status} />
                      </td>
                      <td className="px-4 py-3 text-right font-medium tabular-nums text-ink">
                        {formatInrFromPaise(sub.current_amount_paise)}
                      </td>
                      <td className="px-4 py-3 text-xs text-muted">{sub.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
