import React, { useMemo } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  Flag,
  Info,
  ShieldCheck,
} from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { StatusBadge } from "../components/StatusBadge";
import {
  ApiErrorPanel,
  EmptyWorkspaceBanner,
  LoadingSkeleton,
} from "../components/StatePanels";
import {
  computePctChange,
  formatInrFromPaise,
  formatShortDate,
} from "../services/format";

export function SuspiciousPage() {
  const {
    loading,
    busyAction,
    error,
    subscriptions,
    alerts,
    transactions,
    markedForReview,
    toggleFlagForReview,
    setImportModalOpen,
    setSelectedSubKey,
    handleAddWhitelist,
    handleMarkAlertReviewed,
    handleLoadSampleDataset,
    refreshAll,
  } = useSecurityData();

  const flaggedItems = useMemo(() => {
    return subscriptions
      .filter((s) => s.status === "suspicious" || s.status === "trial_trap")
      .map((sub) => {
        const alert = alerts.find((a) => a.merchant_key === sub.merchant_key) || null;
        const pct = computePctChange(sub.previous_amount_paise, sub.current_amount_paise);
        const chargeCount = transactions.filter((t) => t.merchant_key === sub.merchant_key).length;
        return { sub, alert, pct, chargeCount };
      });
  }, [subscriptions, alerts, transactions]);

  const highRiskCount = flaggedItems.filter((i) => i.sub.status === "trial_trap").length;
  const unknownJumpCount = flaggedItems.filter((i) => i.sub.status === "suspicious").length;
  const unreviewedCount = flaggedItems.filter((i) => i.alert && !i.alert.is_read).length;

  if (loading) return <LoadingSkeleton />;
  if (error) return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-ink">Suspicious payment monitoring</h2>
        <p className="text-sm text-muted">
          Review unknown recurring charges, sharp unexplained jumps, and suspected free-trial traps
        </p>
      </div>

      <div className="flex items-start gap-2.5 rounded-card border border-line bg-surface px-4 py-3.5 text-sm text-muted shadow-card">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
        <p>
          <span className="font-medium text-ink">Explainable review policy:</span> Unusual payment
          patterns are flagged with exact numerical reasons for your inspection. SubGuard never
          automatically classifies a merchant as fraudulent and never blocks bank transactions.
        </p>
      </div>

      {transactions.length === 0 ? (
        <EmptyWorkspaceBanner
          onImport={() => setImportModalOpen(true)}
          onLoadDemo={() => handleLoadSampleDataset("clean")}
          busy={busyAction}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted">Flagged merchants</span>
                <AlertTriangle className="h-4 w-4 text-danger" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {flaggedItems.length}
              </div>
              <p className="mt-1 text-xs text-muted">{unreviewedCount} pending review</p>
            </div>
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Trial-trap conversions</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-danger">
                {highRiskCount}
              </div>
              <p className="mt-1 text-xs text-muted">Tiny initial charge followed by sharp debit</p>
            </div>
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Unknown merchant jumps</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-warning">
                {unknownJumpCount}
              </div>
              <p className="mt-1 text-xs text-muted">Unlisted merchants with &gt;150% increase</p>
            </div>
          </div>

          {flaggedItems.length === 0 ? (
            <section className="rounded-card border border-line bg-surface p-8 text-center shadow-card">
              <ShieldCheck className="mx-auto h-8 w-8 text-success" aria-hidden="true" />
              <h3 className="mt-3 text-base font-semibold text-ink">
                No suspicious payments currently flagged
              </h3>
              <p className="mt-1 text-sm text-muted">
                All analyzed merchants are either steady subscriptions, essential bills, or
                non-recurring purchases.
              </p>
            </section>
          ) : (
            <div className="space-y-4">
              {flaggedItems.map(({ sub, alert, pct, chargeCount }) => {
                const isReviewed = Boolean(alert?.is_read);
                const onReviewHold = markedForReview.has(sub.merchant_key);

                return (
                  <article
                    key={sub.id}
                    className="rounded-card border border-line bg-surface p-5 shadow-card"
                  >
                    <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
                      <div className="min-w-0 flex-1 space-y-2.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-base font-semibold text-ink">{sub.merchant}</h3>
                          <StatusBadge status={sub.status} />
                          {isReviewed ? <StatusBadge status="reviewed" /> : null}
                          {onReviewHold ? <StatusBadge status="review_hold" /> : null}
                        </div>

                        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                          <div>
                            <div className="text-xs text-muted">Previous amount</div>
                            <div className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                              {sub.previous_amount_paise
                                ? formatInrFromPaise(sub.previous_amount_paise)
                                : "—"}
                            </div>
                          </div>
                          <div>
                            <div className="text-xs text-muted">Current amount</div>
                            <div className="mt-0.5 flex items-baseline gap-1.5 text-sm font-semibold tabular-nums text-danger">
                              <span>{formatInrFromPaise(sub.current_amount_paise)}</span>
                              {pct && pct.isIncrease ? (
                                <span className="text-xs font-medium">({pct.label})</span>
                              ) : null}
                            </div>
                          </div>
                          <div>
                            <div className="text-xs text-muted">Last charged</div>
                            <div className="mt-0.5 text-sm tabular-nums text-ink">
                              {formatShortDate(sub.last_paid_date)}
                            </div>
                          </div>
                          <div>
                            <div className="text-xs text-muted">Occurrences</div>
                            <div className="mt-0.5 text-sm tabular-nums text-ink">
                              {chargeCount} charge{chargeCount === 1 ? "" : "s"}
                            </div>
                          </div>
                        </div>

                        <div className="rounded-control border border-line bg-canvas px-3.5 py-2.5 text-sm text-ink">
                          <span className="font-medium text-muted">Why it was flagged: </span>
                          {sub.notes}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 lg:flex-col lg:items-stretch">
                        {alert ? (
                          <button
                            type="button"
                            disabled={busyAction}
                            onClick={() => handleMarkAlertReviewed(alert.id, !isReviewed)}
                            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                            {isReviewed ? "Reopen alert" : "Mark as safe"}
                          </button>
                        ) : null}

                        <button
                          type="button"
                          onClick={() => toggleFlagForReview(sub.merchant_key, sub.merchant)}
                          className="inline-flex h-9 items-center justify-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-xs font-medium text-ink hover:bg-surface-subtle"
                        >
                          <Flag className="h-3.5 w-3.5 text-warning" aria-hidden="true" />
                          {onReviewHold ? "Clear review flag" : "Mark for review"}
                        </button>

                        <button
                          type="button"
                          disabled={busyAction}
                          onClick={() => handleAddWhitelist(sub.merchant, "Trusted merchant")}
                          className="inline-flex h-9 items-center justify-center gap-1.5 rounded-control bg-accent px-3.5 text-xs font-medium text-surface hover:bg-accent-hover disabled:opacity-50"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                          Add to trusted merchants
                        </button>

                        <button
                          type="button"
                          onClick={() => setSelectedSubKey(sub.merchant_key)}
                          className="inline-flex h-9 items-center justify-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-xs font-medium text-muted hover:bg-surface-subtle hover:text-ink"
                        >
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          Payment history
                        </button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}
    </div>
  );
}
