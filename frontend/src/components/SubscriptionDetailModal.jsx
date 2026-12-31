import React, { useMemo } from "react";
import { Calendar, CheckCircle2, Flag, ShieldCheck } from "lucide-react";
import { ModalDialog } from "./ModalDialog";
import { StatusBadge } from "./StatusBadge";
import { useSecurityData } from "../context/SecurityDataContext";
import {
  computePctChange,
  formatCadence,
  formatInrFromPaise,
  formatShortDate,
  inferCategory,
} from "../services/format";

export function SubscriptionDetailModal() {
  const {
    selectedSubscription,
    setSelectedSubKey,
    transactions,
    alerts,
    busyAction,
    handleAddWhitelist,
    handleMarkAlertReviewed,
    markedForReview,
    toggleFlagForReview,
  } = useSecurityData();

  const history = useMemo(() => {
    if (!selectedSubscription) return [];
    return transactions
      .filter((t) => t.merchant_key === selectedSubscription.merchant_key)
      .sort((a, b) => (a.txn_date < b.txn_date ? 1 : -1));
  }, [selectedSubscription, transactions]);

  const relatedAlert = useMemo(() => {
    if (!selectedSubscription) return null;
    return alerts.find((a) => a.merchant_key === selectedSubscription.merchant_key) || null;
  }, [selectedSubscription, alerts]);

  const pct = selectedSubscription
    ? computePctChange(
        selectedSubscription.previous_amount_paise,
        selectedSubscription.current_amount_paise
      )
    : null;

  const isFlaggedForReview = selectedSubscription
    ? markedForReview.has(selectedSubscription.merchant_key)
    : false;

  return (
    <ModalDialog
      open={Boolean(selectedSubscription)}
      onClose={() => setSelectedSubKey(null)}
      title={selectedSubscription?.merchant || "Subscription details"}
      subtitle={
        selectedSubscription
          ? `${inferCategory(selectedSubscription.merchant, selectedSubscription.status)} · ${formatCadence(selectedSubscription.frequency_days)}`
          : ""
      }
    >
      {selectedSubscription ? (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={selectedSubscription.status} />
            {isFlaggedForReview ? <StatusBadge status="review_hold" /> : null}
            {relatedAlert?.is_read ? <StatusBadge status="reviewed" /> : null}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-control border border-line bg-canvas p-3.5">
              <div className="text-xs text-muted">Current charge</div>
              <div className="mt-1 text-lg font-semibold tabular-nums text-ink">
                {formatInrFromPaise(selectedSubscription.current_amount_paise)}
              </div>
            </div>
            <div className="rounded-control border border-line bg-canvas p-3.5">
              <div className="text-xs text-muted">Previous baseline</div>
              <div className="mt-1 flex items-baseline gap-2 text-lg font-semibold tabular-nums text-ink">
                <span>
                  {selectedSubscription.previous_amount_paise
                    ? formatInrFromPaise(selectedSubscription.previous_amount_paise)
                    : "—"}
                </span>
                {pct && pct.diffPaise !== 0 ? (
                  <span
                    className={`text-xs font-medium ${
                      pct.isIncrease ? "text-danger" : "text-success"
                    }`}
                  >
                    {pct.label}
                  </span>
                ) : null}
              </div>
            </div>
            <div className="rounded-control border border-line bg-canvas p-3.5">
              <div className="text-xs text-muted">Next expected renewal</div>
              <div className="mt-1 flex items-center gap-1.5 text-base font-semibold text-ink">
                <Calendar className="h-4 w-4 text-muted" aria-hidden="true" />
                <span>{formatShortDate(selectedSubscription.next_expected_date)}</span>
              </div>
            </div>
          </div>

          <div className="rounded-control border border-line bg-canvas px-4 py-3">
            <div className="text-xs font-medium text-muted">Detection explanation</div>
            <p className="mt-1 text-sm text-ink">{selectedSubscription.notes}</p>
            <p className="mt-2 text-xs text-muted">
              SubGuard monitors uploaded statements for unusual patterns and never labels a merchant as fraudulent automatically or blocks bank payments.
            </p>
          </div>

          <div>
            <h2 className="text-sm font-semibold text-ink">
              Payment history ({history.length} charge{history.length === 1 ? "" : "s"})
            </h2>
            <div className="mt-2 overflow-x-auto rounded-control border border-line">
              <table className="w-full min-w-[420px] border-collapse text-left text-sm">
                <thead className="border-b border-line bg-canvas text-xs font-medium text-muted">
                  <tr>
                    <th scope="col" className="px-3.5 py-2.5">Date</th>
                    <th scope="col" className="px-3.5 py-2.5">Statement label</th>
                    <th scope="col" className="px-3.5 py-2.5">Method</th>
                    <th scope="col" className="px-3.5 py-2.5 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line bg-surface">
                  {history.map((tx) => (
                    <tr key={tx.id}>
                      <td className="px-3.5 py-2.5 tabular-nums text-ink">
                        {formatShortDate(tx.txn_date)}
                      </td>
                      <td className="px-3.5 py-2.5 text-ink">{tx.merchant}</td>
                      <td className="px-3.5 py-2.5 text-muted">{tx.payment_type}</td>
                      <td className="px-3.5 py-2.5 text-right font-medium tabular-nums text-ink">
                        {formatInrFromPaise(tx.amount_paise)}
                      </td>
                    </tr>
                  ))}
                  {history.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="px-3.5 py-6 text-center text-muted">
                        No individual transactions found for this merchant.
                      </td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line pt-4">
            {selectedSubscription.status !== "essential" ? (
              <button
                type="button"
                disabled={busyAction}
                onClick={async () => {
                  await handleAddWhitelist(
                    selectedSubscription.merchant,
                    inferCategory(selectedSubscription.merchant, selectedSubscription.status)
                  );
                }}
                className="inline-flex h-9 items-center gap-1.5 rounded-control border border-success/30 bg-success-soft px-3.5 text-sm font-medium text-success hover:bg-success hover:text-surface disabled:opacity-50"
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Protect as essential
              </button>
            ) : null}

            {relatedAlert && !relatedAlert.is_read ? (
              <button
                type="button"
                disabled={busyAction}
                onClick={() => handleMarkAlertReviewed(relatedAlert.id, true)}
                className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-sm font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4 text-success" aria-hidden="true" />
                Mark alert reviewed
              </button>
            ) : null}

            <button
              type="button"
              onClick={() =>
                toggleFlagForReview(
                  selectedSubscription.merchant_key,
                  selectedSubscription.merchant
                )
              }
              className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-sm font-medium text-ink hover:bg-surface-subtle"
            >
              <Flag className="h-4 w-4 text-warning" aria-hidden="true" />
              {isFlaggedForReview ? "Clear review flag" : "Mark for review"}
            </button>
          </div>
        </div>
      ) : null}
    </ModalDialog>
  );
}
