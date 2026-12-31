import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  CreditCard,
  Eye,
  PiggyBank,
  RefreshCw,
  Repeat,
  RotateCcw,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { StatusBadge } from "../components/StatusBadge";
import { SpendingChart } from "../components/SpendingChart";
import { TransactionsTable } from "../components/TransactionsTable";
import {
  ApiErrorPanel,
  EmptyWorkspaceBanner,
  LoadingSkeleton,
} from "../components/StatePanels";
import {
  computePctChange,
  daysBetweenIso,
  formatCadence,
  formatInrFromPaise,
  formatShortDate,
  formatTimestamp,
  inferCategory,
} from "../services/format";

const SUB_FILTERS = [
  { id: "all", label: "All" },
  { id: "active", label: "Active" },
  { id: "upcoming", label: "Upcoming" },
  { id: "price_hike", label: "Price Increased" },
  { id: "needs_review", label: "Needs Review" },
];

function formatMonthLabel(ym) {
  if (ym === "all") return "Latest active month";
  const [y, m] = ym.split("-");
  const d = new Date(Date.UTC(Number(y), Number(m) - 1, 1));
  return new Intl.DateTimeFormat("en-IN", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(d);
}

export function OverviewPage() {
  const {
    loading,
    busyAction,
    error,
    analysis,
    subscriptions,
    alerts,
    transactions,
    availableMonths,
    latestDataDate,
    globalSearch,
    dateRange,
    setDateRange,
    selectedMonth,
    setSelectedMonth,
    isDemoData,
    setImportModalOpen,
    setSelectedSubKey,
    handleRunAnalysis,
    handleLoadSampleDataset,
    handleResetDemoData,
    handleMarkAlertReviewed,
    refreshAll,
  } = useSecurityData();

  const [subFilter, setSubFilter] = useState("all");

  const activeMonthKey = useMemo(() => {
    if (selectedMonth !== "all") return selectedMonth;
    return availableMonths[0] || null;
  }, [selectedMonth, availableMonths]);

  const metrics = useMemo(() => {
    const monthTxs = activeMonthKey
      ? transactions.filter((t) => t.txn_date.startsWith(activeMonthKey))
      : transactions;
    const totalMonthlyPaise = monthTxs.reduce(
      (sum, tx) => sum + (Number(tx.amount_paise) || 0),
      0
    );

    const nonEssentialSubs = subscriptions.filter((s) => s.status !== "essential");
    const suspiciousSubs = subscriptions.filter(
      (s) => s.status === "suspicious" || s.status === "trial_trap"
    );

    const upcomingSubs = subscriptions.filter((s) => {
      if (!s.next_expected_date || !latestDataDate) return false;
      const diff = daysBetweenIso(latestDataDate, s.next_expected_date);
      return diff !== null && diff >= 0 && diff <= 30;
    });

    // Potential monthly savings: flagged trap/suspicious current charges + price hike deltas
    let potentialSavingsPaise = 0;
    for (const s of subscriptions) {
      if (s.status === "trial_trap" || s.status === "suspicious") {
        potentialSavingsPaise += Number(s.current_amount_paise) || 0;
      } else if (
        s.status === "price_hike" &&
        s.previous_amount_paise &&
        s.current_amount_paise > s.previous_amount_paise
      ) {
        potentialSavingsPaise += s.current_amount_paise - s.previous_amount_paise;
      }
    }

    const attentionTxCount = transactions.filter(
      (t) =>
        t.classification === "price_hike" ||
        t.classification === "trial_trap" ||
        t.classification === "suspicious"
    ).length;

    return {
      totalMonthlyPaise,
      monthTxCount: monthTxs.length,
      activeSubscriptions: nonEssentialSubs.length,
      essentialCount: subscriptions.filter((s) => s.status === "essential").length,
      upcomingRenewals: upcomingSubs.length,
      suspiciousCount: suspiciousSubs.length,
      potentialSavingsPaise,
      totalAnalyzed: analysis?.transactions_analyzed ?? transactions.length,
      attentionTxCount,
      safeTxCount: Math.max(0, (analysis?.transactions_analyzed ?? transactions.length) - attentionTxCount),
    };
  }, [activeMonthKey, transactions, subscriptions, latestDataDate, analysis]);

  const paymentAlertCards = useMemo(() => {
    const cards = alerts.map((alert) => {
      const sub = subscriptions.find((s) => s.merchant_key === alert.merchant_key);
      const severity =
        alert.alert_type === "price_hike" || alert.alert_type === "trial_trap"
          ? "high"
          : "medium";
      const title =
        alert.alert_type === "price_hike"
          ? "Unexpected Price Increase"
          : alert.alert_type === "trial_trap"
          ? "Possible Free-Trial Trap"
          : "Unknown Recurring Payment";
      return {
        id: `alert-${alert.id}`,
        alertId: alert.id,
        severity,
        title,
        merchant: alert.merchant,
        merchantKey: alert.merchant_key,
        amountPaise: sub?.current_amount_paise ?? null,
        reason: alert.message,
        date: sub?.last_paid_date || alert.created_at,
        isRead: alert.is_read,
        canMarkReviewed: true,
      };
    });

    // Add an upcoming renewal notice for active steady subscriptions
    const upcomingSteady = subscriptions
      .filter((s) => s.status === "subscription" && s.next_expected_date)
      .slice(0, 2);

    for (const sub of upcomingSteady) {
      cards.push({
        id: `upcoming-${sub.id}`,
        alertId: null,
        severity: "upcoming",
        title: "Subscription Renewal",
        merchant: sub.merchant,
        merchantKey: sub.merchant_key,
        amountPaise: sub.current_amount_paise,
        reason: `${sub.merchant} renewal expected on ${formatShortDate(sub.next_expected_date)}.`,
        date: sub.next_expected_date,
        isRead: false,
        canMarkReviewed: false,
      });
    }

    return cards;
  }, [alerts, subscriptions]);

  const filteredSubscriptions = useMemo(() => {
    return subscriptions.filter((sub) => {
      if (globalSearch.trim()) {
        const q = globalSearch.trim().toLowerCase();
        if (
          !sub.merchant.toLowerCase().includes(q) &&
          !inferCategory(sub.merchant, sub.status).toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      if (subFilter === "active") {
        return sub.status === "subscription" || sub.status === "essential";
      }
      if (subFilter === "upcoming") {
        if (!sub.next_expected_date || !latestDataDate) return false;
        const diff = daysBetweenIso(latestDataDate, sub.next_expected_date);
        return diff !== null && diff >= 0 && diff <= 30;
      }
      if (subFilter === "price_hike") {
        return sub.status === "price_hike";
      }
      if (subFilter === "needs_review") {
        return sub.status === "suspicious" || sub.status === "trial_trap";
      }
      return true;
    });
  }, [subscriptions, subFilter, globalSearch, latestDataDate]);

  if (loading) {
    return <LoadingSkeleton />;
  }

  if (error) {
    return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;
  }

  return (
    <div className="space-y-5">
      {/* Section 1: Welcome Header */}
      <section className="flex flex-col justify-between gap-4 rounded-card border border-line bg-surface p-4 shadow-card lg:flex-row lg:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-xl font-semibold text-ink">Good morning, Aarav</h2>
            {isDemoData ? (
              <span className="rounded-md border border-accent/25 bg-accent-soft px-2 py-0.5 text-xs font-medium text-accent">
                Synthetic demo data
              </span>
            ) : null}
          </div>
          <p className="mt-1 text-sm text-muted">
            Here is your financial security overview.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Select statement month"
            value={selectedMonth}
            onChange={(e) => setSelectedMonth(e.target.value)}
            className="h-9 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle"
          >
            <option value="all">
              {activeMonthKey ? `${formatMonthLabel(activeMonthKey)} (latest)` : "All months"}
            </option>
            {availableMonths.map((ym) => (
              <option key={ym} value={ym}>
                {formatMonthLabel(ym)}
              </option>
            ))}
          </select>

          <span className="text-xs text-muted">
            Last updated: {formatTimestamp(analysis?.analyzed_at)}
          </span>

          <button
            type="button"
            disabled={busyAction}
            onClick={handleResetDemoData}
            className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
          >
            <RotateCcw className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
            Reset Demo Data
          </button>

          <button
            type="button"
            disabled={busyAction}
            onClick={handleRunAnalysis}
            className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${busyAction ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Re-analyze
          </button>

          <button
            type="button"
            onClick={() => setImportModalOpen(true)}
            className="inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Import Transactions
          </button>
        </div>
      </section>

      {transactions.length === 0 ? (
        <EmptyWorkspaceBanner
          onImport={() => setImportModalOpen(true)}
          onLoadDemo={() => handleLoadSampleDataset("clean")}
          busy={busyAction}
        />
      ) : null}

      {/* Section 2: 5 Financial Overview Cards */}
      <section aria-label="Financial overview metrics" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <div className="rounded-card border border-line bg-surface p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Total monthly spending</span>
            <CreditCard className="h-4 w-4 text-muted" aria-hidden="true" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold tabular-nums text-ink">
            {formatInrFromPaise(metrics.totalMonthlyPaise, { showDecimals: false })}
          </div>
          <p className="mt-1 text-xs text-muted">
            {metrics.monthTxCount} charge{metrics.monthTxCount === 1 ? "" : "s"} in{" "}
            {activeMonthKey ? formatMonthLabel(activeMonthKey) : "statement"}
          </p>
        </div>

        <div className="rounded-card border border-line bg-surface p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Active subscriptions</span>
            <Repeat className="h-4 w-4 text-accent" aria-hidden="true" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold tabular-nums text-ink">
            {metrics.activeSubscriptions}
          </div>
          <p className="mt-1 text-xs text-muted">
            Plus {metrics.essentialCount} protected essential bill{metrics.essentialCount === 1 ? "" : "s"}
          </p>
        </div>

        <div className="rounded-card border border-line bg-surface p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Upcoming renewals</span>
            <CalendarClock className="h-4 w-4 text-accent" aria-hidden="true" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold tabular-nums text-ink">
            {metrics.upcomingRenewals}
          </div>
          <p className="mt-1 text-xs text-muted">Expected within next 30 days</p>
        </div>

        <div className="rounded-card border border-line bg-surface p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Suspicious payments</span>
            <AlertTriangle
              className={`h-4 w-4 ${metrics.suspiciousCount > 0 ? "text-danger" : "text-success"}`}
              aria-hidden="true"
            />
          </div>
          <div className="mt-2.5 flex items-baseline gap-2">
            <span className="text-2xl font-semibold tabular-nums text-ink">
              {metrics.suspiciousCount}
            </span>
            <StatusBadge
              status={metrics.suspiciousCount > 0 ? "suspicious" : "essential"}
              labelOverride={metrics.suspiciousCount > 0 ? "Needs review" : "All clear"}
            />
          </div>
          <p className="mt-1 text-xs text-muted">Unusual jumps or free-trial traps</p>
        </div>

        <div className="rounded-card border border-line bg-surface p-4 shadow-card">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Potential monthly savings</span>
            <PiggyBank className="h-4 w-4 text-success" aria-hidden="true" />
          </div>
          <div className="mt-2.5 text-2xl font-semibold tabular-nums text-success">
            {formatInrFromPaise(metrics.potentialSavingsPaise, { showDecimals: false })}
          </div>
          <p className="mt-1 text-xs text-muted">
            From flagged traps &amp; hike deltas
          </p>
        </div>
      </section>

      {/* Section 3: Security Status */}
      <section className="rounded-card border border-line bg-surface p-4 shadow-card">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div className="flex min-w-0 items-start gap-3.5">
            <div
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-control ${
                metrics.attentionTxCount > 0
                  ? "bg-warning-soft text-warning"
                  : "bg-success-soft text-success"
              }`}
            >
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-semibold text-ink">
                Your payment activity is being monitored.
              </h2>
              <p className="mt-0.5 text-sm text-muted">
                Rule-based analysis inspects uploaded CSV statements for stealth renewals, price
                increases, and trial traps. SubGuard alerts you for manual review and never blocks
                real bank transactions.
              </p>
            </div>
          </div>

          <div className="grid shrink-0 grid-cols-3 gap-6 border-t border-line pt-4 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
            <div className="whitespace-nowrap">
              <div className="text-xs text-muted">Analyzed</div>
              <div className="mt-0.5 text-lg font-semibold tabular-nums text-ink">
                {metrics.totalAnalyzed}
              </div>
            </div>
            <div className="whitespace-nowrap">
              <div className="text-xs text-muted">Safe</div>
              <div className="mt-0.5 text-lg font-semibold tabular-nums text-success">
                {metrics.safeTxCount}
              </div>
            </div>
            <div className="whitespace-nowrap">
              <div className="text-xs text-muted">Attention</div>
              <div className="mt-0.5 text-lg font-semibold tabular-nums text-warning">
                {metrics.attentionTxCount}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section 4 & Section 5: Alerts + Spending Analytics */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="xl:col-span-5">
          <section className="flex h-full flex-col rounded-card border border-line bg-surface shadow-card">
            <div className="flex items-center justify-between border-b border-line px-5 py-4">
              <div>
                <h2 className="text-base font-semibold text-ink">Payment alerts</h2>
                <p className="text-sm text-muted">Prioritized warnings and upcoming renewals</p>
              </div>
              <span className="rounded-md bg-surface-subtle px-2.5 py-1 text-xs font-medium tabular-nums text-ink">
                {alerts.filter((a) => !a.is_read).length} unread
              </span>
            </div>

            <div className="flex-1 divide-y divide-line">
              {paymentAlertCards.length === 0 ? (
                <div className="px-5 py-12 text-center text-sm text-muted">
                  No alerts detected yet. Import transactions or run analysis to check for
                  price increases and unusual mandates.
                </div>
              ) : (
                paymentAlertCards.map((item) => (
                  <div key={item.id} className="px-5 py-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <StatusBadge
                          status={item.isRead ? "reviewed" : item.severity}
                        />
                        <span className="text-sm font-semibold text-ink">{item.title}</span>
                      </div>
                      <span className="text-sm font-semibold tabular-nums text-ink">
                        {item.amountPaise ? formatInrFromPaise(item.amountPaise) : "—"}
                      </span>
                    </div>

                    <div className="mt-1.5 flex items-center justify-between gap-2 text-xs text-muted">
                      <span className="font-medium text-ink">{item.merchant}</span>
                      <span className="tabular-nums">{formatShortDate(item.date)}</span>
                    </div>

                    <p className="mt-1 text-xs leading-relaxed text-muted">{item.reason}</p>

                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setSelectedSubKey(item.merchantKey)}
                        className="inline-flex h-8 items-center gap-1.5 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle"
                      >
                        <Eye className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                        View details
                      </button>

                      {item.canMarkReviewed ? (
                        <button
                          type="button"
                          disabled={busyAction}
                          onClick={() => handleMarkAlertReviewed(item.alertId, !item.isRead)}
                          className="inline-flex h-8 items-center gap-1.5 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
                        >
                          <CheckCircle2
                            className={`h-3.5 w-3.5 ${item.isRead ? "text-muted" : "text-success"}`}
                            aria-hidden="true"
                          />
                          {item.isRead ? "Reopen alert" : "Mark as reviewed"}
                        </button>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>
        </div>

        <div className="xl:col-span-7">
          <SpendingChart
            transactions={transactions}
            range={dateRange}
            onRangeChange={setDateRange}
            latestDate={latestDataDate}
          />
        </div>
      </div>

      {/* Section 6: Subscription Overview */}
      <section className="rounded-card border border-line bg-surface shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-ink">Subscription overview</h2>
            <p className="text-sm text-muted">
              Detected recurring mandates, renewals, and price changes
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter subscriptions">
            {SUB_FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setSubFilter(f.id)}
                className={`h-8 rounded-control border px-3 text-xs font-medium ${
                  subFilter === f.id
                    ? "border-accent bg-accent text-surface"
                    : "border-line bg-surface text-muted hover:bg-surface-subtle hover:text-ink"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Subscription overview table">
          <table className="w-full min-w-[720px] border-collapse text-left text-sm">
            <thead className="border-b border-line bg-canvas text-xs font-medium text-muted">
              <tr>
                <th scope="col" className="px-4 py-3">Merchant</th>
                <th scope="col" className="px-4 py-3">Category</th>
                <th scope="col" className="px-4 py-3 text-right">Amount</th>
                <th scope="col" className="px-4 py-3">Billing frequency</th>
                <th scope="col" className="px-4 py-3">Next renewal</th>
                <th scope="col" className="px-4 py-3">Status</th>
                <th scope="col" className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {filteredSubscriptions.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-muted">
                    No subscriptions match the selected filter.
                  </td>
                </tr>
              ) : (
                filteredSubscriptions.map((sub) => {
                  const pct = computePctChange(
                    sub.previous_amount_paise,
                    sub.current_amount_paise
                  );
                  return (
                    <tr key={sub.id} className="hover:bg-canvas/70">
                      <th scope="row" className="px-4 py-3 font-medium text-ink">
                        {sub.merchant}
                      </th>
                      <td className="px-4 py-3 text-muted">
                        {inferCategory(sub.merchant, sub.status)}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        <div className="font-medium text-ink">
                          {formatInrFromPaise(sub.current_amount_paise)}
                        </div>
                        {pct && pct.isIncrease && sub.status !== "essential" ? (
                          <div className="text-xs font-medium text-danger">
                            {pct.label}
                          </div>
                        ) : null}
                      </td>
                      <td className="px-4 py-3 text-muted">
                        {formatCadence(sub.frequency_days)}
                      </td>
                      <td className="px-4 py-3 tabular-nums text-muted">
                        {formatShortDate(sub.next_expected_date)}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={sub.status} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => setSelectedSubKey(sub.merchant_key)}
                          className="inline-flex h-8 items-center gap-1 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle"
                        >
                          Details
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Section 7: Recent Transactions */}
      <TransactionsTable
        transactions={transactions}
        globalSearch={globalSearch}
        pageSize={8}
        title="Recent transactions"
        subtitle="Imported statement entries classified by the detection engine"
        onSelectMerchant={(key) => setSelectedSubKey(key)}
      />
    </div>
  );
}
