import React, { useMemo } from "react";
import { ArrowDownRight, ArrowUpRight, Eye, TrendingUp } from "lucide-react";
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

export function PriceChangesPage() {
  const {
    loading,
    busyAction,
    error,
    subscriptions,
    transactions,
    setImportModalOpen,
    setSelectedSubKey,
    handleLoadSampleDataset,
    refreshAll,
  } = useSecurityData();

  const priceChanges = useMemo(() => {
    return subscriptions
      .map((sub) => {
        const pct = computePctChange(sub.previous_amount_paise, sub.current_amount_paise);
        const history = transactions
          .filter((t) => t.merchant_key === sub.merchant_key)
          .sort((a, b) => a.txn_date.localeCompare(b.txn_date));
        // Locate first charge date matching current amount after previous amount
        const changeTx = history.find(
          (t) =>
            sub.previous_amount_paise &&
            t.amount_paise === sub.current_amount_paise &&
            t.amount_paise !== sub.previous_amount_paise
        );
        return {
          sub,
          pct,
          history,
          changeDate: changeTx?.txn_date || sub.last_paid_date,
        };
      })
      .filter((item) => item.pct && item.pct.diffPaise !== 0)
      .sort((a, b) => Math.abs(b.pct.bps) - Math.abs(a.pct.bps));
  }, [subscriptions, transactions]);

  const increases = priceChanges.filter((i) => i.pct.isIncrease && i.sub.status !== "essential");
  const totalMonthlyImpactPaise = increases.reduce(
    (sum, i) => sum + i.pct.diffPaise,
    0
  );

  if (loading) return <LoadingSkeleton />;
  if (error) return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-ink">Price change monitoring</h2>
        <p className="text-sm text-muted">
          Exact percentage comparisons between earlier median prices and latest recurring charges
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
                <span className="text-xs font-medium text-muted">Price increases detected</span>
                <TrendingUp className="h-4 w-4 text-warning" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {increases.length}
              </div>
              <p className="mt-1 text-xs text-muted">Recurring merchants above baseline</p>
            </div>
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Added monthly cost</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-danger">
                +{formatInrFromPaise(totalMonthlyImpactPaise)}
              </div>
              <p className="mt-1 text-xs text-muted">Combined recurring increase per cycle</p>
            </div>
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Total tracked variations</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {priceChanges.length}
              </div>
              <p className="mt-1 text-xs text-muted">Includes tolerated essential bill swings</p>
            </div>
          </div>

          {priceChanges.length === 0 ? (
            <section className="rounded-card border border-line bg-surface p-8 text-center shadow-card">
              <p className="text-sm text-muted">
                No price changes detected across currently tracked recurring merchants.
              </p>
            </section>
          ) : (
            <div className="space-y-4">
              {priceChanges.map(({ sub, pct, history, changeDate }) => (
                <article
                  key={sub.id}
                  className="rounded-card border border-line bg-surface p-5 shadow-card"
                >
                  <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-base font-semibold text-ink">{sub.merchant}</h3>
                        <StatusBadge status={sub.status} />
                      </div>
                      <p className="mt-1 text-xs text-muted">
                        Change observed on {formatShortDate(changeDate)} · {history.length} charges recorded
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span
                        className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-sm font-semibold tabular-nums ${
                          pct.isIncrease
                            ? "bg-danger-soft text-danger"
                            : "bg-success-soft text-success"
                        }`}
                      >
                        {pct.isIncrease ? (
                          <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                        ) : (
                          <ArrowDownRight className="h-4 w-4" aria-hidden="true" />
                        )}
                        {pct.label}
                      </span>
                      <button
                        type="button"
                        onClick={() => setSelectedSubKey(sub.merchant_key)}
                        className="inline-flex h-8 items-center gap-1 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle"
                      >
                        <Eye className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                        Full history
                      </button>
                    </div>
                  </div>

                  <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div className="rounded-control border border-line bg-canvas p-3">
                      <div className="text-xs text-muted">Previous price</div>
                      <div className="mt-1 text-base font-semibold tabular-nums text-ink">
                        {formatInrFromPaise(sub.previous_amount_paise)}
                      </div>
                    </div>
                    <div className="rounded-control border border-line bg-canvas p-3">
                      <div className="text-xs text-muted">Current price</div>
                      <div className="mt-1 text-base font-semibold tabular-nums text-ink">
                        {formatInrFromPaise(sub.current_amount_paise)}
                      </div>
                    </div>
                    <div className="rounded-control border border-line bg-canvas p-3">
                      <div className="text-xs text-muted">Net difference</div>
                      <div
                        className={`mt-1 text-base font-semibold tabular-nums ${
                          pct.isIncrease ? "text-danger" : "text-success"
                        }`}
                      >
                        {pct.isIncrease ? "+" : ""}
                        {formatInrFromPaise(pct.diffPaise)}
                      </div>
                    </div>
                  </div>

                  <p className="mt-3 text-sm text-muted">{sub.notes}</p>

                  {/* Compact horizontal payment history strip */}
                  <div className="mt-3 flex flex-wrap gap-2">
                    {history.map((tx) => (
                      <div
                        key={tx.id}
                        className={`rounded-md border px-2.5 py-1 text-xs tabular-nums ${
                          tx.amount_paise === sub.current_amount_paise && pct.isIncrease
                            ? "border-danger/30 bg-danger-soft text-danger"
                            : "border-line bg-canvas text-muted"
                        }`}
                      >
                        <span className="font-medium text-ink">
                          {formatInrFromPaise(tx.amount_paise)}
                        </span>{" "}
                        · {formatShortDate(tx.txn_date)}
                      </div>
                    ))}
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
