import React, { useMemo, useState } from "react";
import { Edit2, Eye, Plus, ShieldCheck, Trash2 } from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { StatusBadge } from "../components/StatusBadge";
import { ApiErrorPanel, LoadingSkeleton } from "../components/StatePanels";
import { formatInrFromPaise, formatShortDate, inferCategory } from "../services/format";

const ESSENTIAL_CATEGORIES = [
  "Rent",
  "Electricity",
  "Wi-Fi & Broadband",
  "Water Bills",
  "Gas Bills",
  "Insurance & EMI",
  "Trusted Service",
];

export function EssentialsPage() {
  const {
    loading,
    busyAction,
    error,
    isLocalMode,
    subscriptions,
    whitelist,
    setSelectedSubKey,
    handleAddWhitelist,
    handleRemoveWhitelist,
    refreshAll,
  } = useSecurityData();

  const [merchantInput, setMerchantInput] = useState("");
  const [categoryInput, setCategoryInput] = useState("Rent");
  const [editingKey, setEditingKey] = useState(null);
  const [formError, setFormError] = useState("");

  const essentialSubs = useMemo(
    () => subscriptions.filter((s) => s.status === "essential"),
    [subscriptions]
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError("");
    if (!merchantInput.trim()) {
      setFormError("Enter a merchant name to protect as essential.");
      return;
    }
    try {
      await handleAddWhitelist(merchantInput.trim(), categoryInput);
      setMerchantInput("");
      setEditingKey(null);
    } catch (err) {
      setFormError(err?.message || "Unable to save essential merchant.");
    }
  };

  if (loading) return <LoadingSkeleton />;
  if (error) return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-ink">Essential payment protection</h2>
        <p className="text-sm text-muted">
          Protect household bills (rent, electricity, Wi-Fi, water, gas) and trusted merchants from
          suspicious-payment alerts. Routine utility variance up to 40% is never flagged.
        </p>
      </div>

      {/* Add / edit essential merchant */}
      <section className="rounded-card border border-line bg-surface p-5 shadow-card">
        <h3 className="text-base font-semibold text-ink">
          {editingKey ? "Edit essential merchant classification" : "Add essential merchant"}
        </h3>
        <p className="mt-0.5 text-sm text-muted">
          {isLocalMode
            ? "Adding or editing a merchant saves to browser storage and automatically re-runs security analysis."
            : "Adding or editing a merchant persists to SQLite and automatically re-runs security analysis."}
        </p>

        <form onSubmit={handleSubmit} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-12">
          <label className="sm:col-span-5">
            <span className="block text-xs font-medium text-ink">Merchant name</span>
            <input
              type="text"
              value={merchantInput}
              onChange={(e) => setMerchantInput(e.target.value)}
              placeholder="e.g., BESCOM Electricity, House Rent, Society Maintenance"
              className="mt-1 block h-10 w-full rounded-control border border-line bg-canvas px-3 text-sm text-ink placeholder:text-muted focus:border-accent focus:bg-surface"
            />
          </label>

          <label className="sm:col-span-4">
            <span className="block text-xs font-medium text-ink">Category</span>
            <select
              value={categoryInput}
              onChange={(e) => setCategoryInput(e.target.value)}
              className="mt-1 block h-10 w-full rounded-control border border-line bg-surface px-3 text-sm text-ink"
            >
              {ESSENTIAL_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </label>

          <div className="flex items-end gap-2 sm:col-span-3">
            <button
              type="submit"
              disabled={busyAction}
              className="inline-flex h-10 flex-1 items-center justify-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover disabled:opacity-50"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              {editingKey ? "Save change" : "Protect merchant"}
            </button>
            {editingKey ? (
              <button
                type="button"
                onClick={() => {
                  setEditingKey(null);
                  setMerchantInput("");
                }}
                className="inline-flex h-10 items-center rounded-control border border-line bg-surface px-3 text-xs font-medium text-muted hover:text-ink"
              >
                Cancel
              </button>
            ) : null}
          </div>
        </form>

        {formError ? (
          <p role="alert" className="mt-2 text-xs text-danger">
            {formError}
          </p>
        ) : null}
      </section>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        {/* Detected essential bills */}
        <section className="rounded-card border border-line bg-surface shadow-card xl:col-span-7">
          <div className="border-b border-line px-5 py-4">
            <h3 className="text-base font-semibold text-ink">
              Active protected essential bills ({essentialSubs.length})
            </h3>
            <p className="text-sm text-muted">
              Matched via configured essential keywords or your custom whitelist
            </p>
          </div>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Protected essential bills">
            <table className="w-full min-w-[540px] border-collapse text-left text-sm">
              <thead className="border-b border-line bg-canvas text-xs font-medium text-muted">
                <tr>
                  <th scope="col" className="px-4 py-3">Merchant</th>
                  <th scope="col" className="px-4 py-3">Category</th>
                  <th scope="col" className="whitespace-nowrap px-4 py-3 text-right">Latest bill</th>
                  <th scope="col" className="whitespace-nowrap px-4 py-3">Next due</th>
                  <th scope="col" className="px-4 py-3 text-right">History</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {essentialSubs.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-8 text-center text-muted">
                      No essential bills detected yet. Upload a CSV or whitelist a merchant above.
                    </td>
                  </tr>
                ) : (
                  essentialSubs.map((sub) => (
                    <tr key={sub.id} className="hover:bg-canvas/70">
                      <th scope="row" className="px-4 py-3">
                        <div className="font-medium text-ink">{sub.merchant}</div>
                        <div className="mt-0.5 text-xs font-normal text-muted">
                          {sub.notes}
                        </div>
                      </th>
                      <td className="px-4 py-3 text-muted">
                        {inferCategory(sub.merchant, "essential")}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums text-ink">
                        {formatInrFromPaise(sub.current_amount_paise)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 tabular-nums text-muted">
                        {formatShortDate(sub.next_expected_date)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => setSelectedSubKey(sub.merchant_key)}
                          className="inline-flex h-8 items-center gap-1 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle"
                        >
                          <Eye className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                          View
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* User-managed whitelist */}
        <section className="rounded-card border border-line bg-surface shadow-card xl:col-span-5">
          <div className="border-b border-line px-5 py-4">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-success" aria-hidden="true" />
              <h3 className="text-base font-semibold text-ink">
                Your trusted whitelist ({whitelist.length})
              </h3>
            </div>
            <p className="mt-0.5 text-sm text-muted">
              Custom merchants saved in your local protection list
            </p>
          </div>

          <div className="divide-y divide-line">
            {whitelist.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-muted">
                No custom merchants whitelisted yet. Built-in keywords (rent, electricity,
                broadband, insurance, EMI) are always protected automatically.
              </div>
            ) : (
              whitelist.map((entry) => (
                <div
                  key={entry.id}
                  className="flex items-center justify-between gap-3 px-5 py-3.5"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-medium text-ink">
                        {entry.merchant}
                      </span>
                      <StatusBadge
                        status="essential"
                        labelOverride={entry.category || "Trusted"}
                      />
                    </div>
                    <div className="mt-0.5 text-xs text-muted">
                      Normalized key: {entry.merchant_key}
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        setMerchantInput(entry.merchant);
                        setCategoryInput(entry.category || "Trusted Service");
                        setEditingKey(entry.merchant_key);
                      }}
                      aria-label={`Edit ${entry.merchant}`}
                      className="flex h-8 w-8 items-center justify-center rounded-control border border-line text-muted hover:bg-surface-subtle hover:text-ink"
                    >
                      <Edit2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      disabled={busyAction}
                      onClick={() => handleRemoveWhitelist(entry.id, entry.merchant)}
                      aria-label={`Remove ${entry.merchant} from whitelist`}
                      className="flex h-8 w-8 items-center justify-center rounded-control border border-line text-danger hover:bg-danger-soft disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
