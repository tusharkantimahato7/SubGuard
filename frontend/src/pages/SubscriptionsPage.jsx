import React, { useMemo, useState } from "react";
import { BellRing, Calendar, Eye, Repeat } from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { StatusBadge } from "../components/StatusBadge";
import {
  ApiErrorPanel,
  EmptyWorkspaceBanner,
  LoadingSkeleton,
} from "../components/StatePanels";
import {
  computePctChange,
  formatCadence,
  formatInrFromPaise,
  formatShortDate,
  inferCategory,
} from "../services/format";

export function SubscriptionsPage() {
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

  const [cadenceFilter, setCadenceFilter] = useState("all");

  const stats = useMemo(() => {
    const recurring = subscriptions.filter((s) => s.status !== "essential");
    const monthlyPaise = recurring
      .filter((s) => !s.frequency_days || s.frequency_days <= 45)
      .reduce((acc, s) => acc + (Number(s.current_amount_paise) || 0), 0);
    const yearlyPaise = recurring
      .filter((s) => s.frequency_days && s.frequency_days >= 350)
      .reduce((acc, s) => acc + (Number(s.current_amount_paise) || 0), 0);
    const estimatedAnnualizedPaise = monthlyPaise * 12 + yearlyPaise;
    return {
      totalTracked: subscriptions.length,
      nonEssentialCount: recurring.length,
      monthlyPaise,
      yearlyPaise,
      estimatedAnnualizedPaise,
    };
  }, [subscriptions]);

  const renewalCalendar = useMemo(() => {
    return subscriptions
      .filter((s) => s.next_expected_date)
      .sort((a, b) => a.next_expected_date.localeCompare(b.next_expected_date));
  }, [subscriptions]);

  const visibleSubs = useMemo(() => {
    return subscriptions.filter((s) => {
      if (cadenceFilter === "monthly") return s.frequency_days && s.frequency_days >= 24 && s.frequency_days <= 35;
      if (cadenceFilter === "yearly") return s.frequency_days && s.frequency_days >= 350;
      if (cadenceFilter === "other") return !s.frequency_days || s.frequency_days < 24 || (s.frequency_days > 35 && s.frequency_days < 350);
      return true;
    });
  }, [subscriptions, cadenceFilter]);

  const txCountsByKey = useMemo(() => {
    const map = new Map();
    for (const tx of transactions) {
      map.set(tx.merchant_key, (map.get(tx.merchant_key) || 0) + 1);
    }
    return map;
  }, [transactions]);

  if (loading) return <LoadingSkeleton />;
  if (error) return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-ink">Subscription management</h2>
        <p className="text-sm text-muted">
          Track monthly and yearly mandates, renewal dates, price history, and recurring commitments
        </p>
      </div>

      {subscriptions.length === 0 ? (
        <EmptyWorkspaceBanner
          onImport={() => setImportModalOpen(true)}
          onLoadDemo={() => handleLoadSampleDataset("clean")}
          busy={busyAction}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted">Detected mandates</span>
                <Repeat className="h-4 w-4 text-accent" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {stats.totalTracked}
              </div>
              <p className="mt-1 text-xs text-muted">
                {stats.nonEssentialCount} discretionary · {stats.totalTracked - stats.nonEssentialCount} essential
              </p>
            </div>

            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Monthly subscription run rate</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {formatInrFromPaise(stats.monthlyPaise)}
              </div>
              <p className="mt-1 text-xs text-muted">Excluding protected essential bills</p>
            </div>

            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Yearly mandates</div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {formatInrFromPaise(stats.yearlyPaise)}
              </div>
              <p className="mt-1 text-xs text-muted">Annual renewals detected (3+ years)</p>
            </div>

            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted">Estimated yearly total</span>
                <BellRing className="h-4 w-4 text-warning" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold tabular-nums text-ink">
                {formatInrFromPaise(stats.estimatedAnnualizedPaise, { showDecimals: false })}
              </div>
              <p className="mt-1 text-xs text-muted">Projected discretionary renewals</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            {/* Subscription list */}
            <section className="rounded-card border border-line bg-surface shadow-card xl:col-span-8">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
                <div>
                  <h3 className="text-base font-semibold text-ink">Detected subscriptions</h3>
                  <p className="text-sm text-muted">
                    Select any merchant to inspect full payment history and price timeline
                  </p>
                </div>
                <div className="flex items-center gap-1.5" role="group" aria-label="Filter by billing cycle">
                  {[
                    { id: "all", label: "All cycles" },
                    { id: "monthly", label: "Monthly" },
                    { id: "yearly", label: "Yearly" },
                    { id: "other", label: "Other / Trial" },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setCadenceFilter(opt.id)}
                      className={`h-8 rounded-control border px-3 text-xs font-medium ${
                        cadenceFilter === opt.id
                          ? "border-accent bg-accent text-surface"
                          : "border-line bg-surface text-muted hover:bg-surface-subtle hover:text-ink"
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Detected subscriptions table">
                <table className="w-full min-w-[600px] border-collapse text-left text-sm">
                  <thead className="border-b border-line bg-canvas text-xs font-medium text-muted">
                    <tr>
                      <th scope="col" className="px-3 py-3">Merchant</th>
                      <th scope="col" className="px-2.5 py-3">Cadence</th>
                      <th scope="col" className="whitespace-nowrap px-2.5 py-3 text-right">Current</th>
                      <th scope="col" className="whitespace-nowrap px-2.5 py-3 text-right">Change</th>
                      <th scope="col" className="px-2 py-3 text-center">Txns</th>
                      <th scope="col" className="px-2.5 py-3">Status</th>
                      <th scope="col" className="px-3 py-3 text-right">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {visibleSubs.map((sub) => {
                      const pct = computePctChange(
                        sub.previous_amount_paise,
                        sub.current_amount_paise
                      );
                      return (
                        <tr key={sub.id} className="hover:bg-canvas/70">
                          <th scope="row" className="px-3 py-3">
                            <div className="font-medium text-ink">{sub.merchant}</div>
                            <div className="text-xs font-normal text-muted">
                              {inferCategory(sub.merchant, sub.status)}
                            </div>
                          </th>
                          <td className="whitespace-nowrap px-2.5 py-3 text-xs text-muted">
                            {formatCadence(sub.frequency_days)}
                          </td>
                          <td className="whitespace-nowrap px-2.5 py-3 text-right font-medium tabular-nums text-ink">
                            {formatInrFromPaise(sub.current_amount_paise)}
                          </td>
                          <td className="whitespace-nowrap px-2.5 py-3 text-right tabular-nums">
                            {pct && pct.diffPaise !== 0 ? (
                              <span
                                className={`text-xs font-semibold ${
                                  pct.isIncrease ? "text-danger" : "text-success"
                                }`}
                              >
                                {pct.label}
                              </span>
                            ) : (
                              <span className="text-xs text-muted">Steady</span>
                            )}
                          </td>
                          <td className="px-2 py-3 text-center tabular-nums text-muted">
                            {txCountsByKey.get(sub.merchant_key) || 0}
                          </td>
                          <td className="whitespace-nowrap px-2.5 py-3">
                            <StatusBadge status={sub.status} />
                          </td>
                          <td className="whitespace-nowrap px-3 py-3 text-right">
                            <button
                              type="button"
                              onClick={() => setSelectedSubKey(sub.merchant_key)}
                              className="inline-flex h-8 items-center gap-1 rounded-control border border-line bg-surface px-2.5 text-xs font-medium text-ink hover:bg-surface-subtle"
                            >
                              <Eye className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                              View
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                    {visibleSubs.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="px-4 py-8 text-center text-muted">
                          No subscriptions in this billing cycle category.
                        </td>
                      </tr>
                    ) : null}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Renewal calendar */}
            <section className="rounded-card border border-line bg-surface shadow-card xl:col-span-4">
              <div className="border-b border-line px-5 py-4">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4 text-accent" aria-hidden="true" />
                  <h3 className="text-base font-semibold text-ink">Renewal calendar</h3>
                </div>
                <p className="mt-0.5 text-sm text-muted">
                  Next projected charge dates from billing intervals
                </p>
              </div>
              <div className="divide-y divide-line">
                {renewalCalendar.map((sub) => (
                  <div
                    key={sub.id}
                    className="flex items-center justify-between gap-3 px-5 py-3.5 hover:bg-canvas/70"
                  >
                    <div className="min-w-0">
                      <button
                        type="button"
                        onClick={() => setSelectedSubKey(sub.merchant_key)}
                        className="truncate text-left text-sm font-medium text-ink hover:text-accent"
                      >
                        {sub.merchant}
                      </button>
                      <div className="mt-0.5 flex items-center gap-2 text-xs text-muted">
                        <span className="tabular-nums">
                          {formatShortDate(sub.next_expected_date)}
                        </span>
                        <StatusBadge status={sub.status} />
                      </div>
                    </div>
                    <div className="shrink-0 text-right text-sm font-semibold tabular-nums text-ink">
                      {formatInrFromPaise(sub.current_amount_paise)}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
