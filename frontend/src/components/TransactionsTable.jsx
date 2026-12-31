import React, { useId, useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { StatusBadge } from "./StatusBadge";
import {
  classifyTransactionDisplay,
  formatInrFromPaise,
  formatShortDate,
} from "../services/format";

const textCollator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

const CLASSIFICATION_FILTERS = [
  { id: "all", label: "All classifications" },
  { id: "Subscription", label: "Subscription" },
  { id: "Essential", label: "Essential" },
  { id: "Regular", label: "Regular" },
  { id: "Suspicious", label: "Suspicious" },
];

export function TransactionsTable({
  transactions,
  globalSearch = "",
  pageSize = 10,
  title = "Recent transactions",
  subtitle = "Search, sort, and filter imported statement rows",
  onSelectMerchant,
}) {
  const captionId = useId();
  const [localSearch, setLocalSearch] = useState("");
  const [classFilter, setClassFilter] = useState("all");
  const [sortCol, setSortCol] = useState("txn_date");
  const [sortDir, setSortDir] = useState("descending");
  const [page, setPage] = useState(1);
  const [sortAnnouncement, setSortAnnouncement] = useState("");

  const effectiveSearch = (localSearch || globalSearch).trim().toLowerCase();

  const filtered = useMemo(() => {
    return transactions.filter((tx) => {
      const displayClass = classifyTransactionDisplay(tx.classification);
      if (classFilter !== "all" && displayClass !== classFilter) {
        return false;
      }
      if (effectiveSearch) {
        const hay = `${tx.id} ${tx.merchant} ${tx.txn_date} ${tx.payment_type} ${displayClass}`.toLowerCase();
        if (!hay.includes(effectiveSearch)) return false;
      }
      return true;
    });
  }, [transactions, classFilter, effectiveSearch]);

  const sorted = useMemo(() => {
    const factor = sortDir === "ascending" ? 1 : -1;
    const copy = [...filtered];
    copy.sort((a, b) => {
      if (sortCol === "id") return factor * (a.id - b.id);
      if (sortCol === "amount_paise") return factor * (a.amount_paise - b.amount_paise);
      if (sortCol === "txn_date") return factor * a.txn_date.localeCompare(b.txn_date);
      if (sortCol === "classification") {
        return (
          factor *
          textCollator.compare(
            classifyTransactionDisplay(a.classification),
            classifyTransactionDisplay(b.classification)
          )
        );
      }
      return factor * textCollator.compare(String(a[sortCol] || ""), String(b[sortCol] || ""));
    });
    return copy;
  }, [filtered, sortCol, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pageRows = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return sorted.slice(start, start + pageSize);
  }, [sorted, safePage, pageSize]);

  const handleSort = (columnKey, columnLabel) => {
    let nextDir = "ascending";
    if (sortCol === columnKey) {
      nextDir = sortDir === "ascending" ? "descending" : "ascending";
    }
    setSortCol(columnKey);
    setSortDir(nextDir);
    setPage(1);
    setSortAnnouncement(`Sorted by ${columnLabel}, ${nextDir}, ${filtered.length} rows`);
  };

  const renderSortIcon = (columnKey) => {
    if (sortCol !== columnKey) {
      return <ArrowUpDown className="h-3.5 w-3.5 text-muted/70" aria-hidden="true" />;
    }
    return sortDir === "ascending" ? (
      <ArrowUp className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
    ) : (
      <ArrowDown className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
    );
  };

  return (
    <section className="rounded-card border border-line bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4">
        <div>
          <h2 id={captionId} className="text-base font-semibold text-ink">
            {title}
          </h2>
          <p className="text-sm text-muted">{subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="relative">
            <span className="sr-live">Filter transactions</span>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={localSearch}
              onChange={(e) => {
                setLocalSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Filter rows..."
              className="h-9 w-44 rounded-control border border-line bg-canvas pl-8 pr-3 text-xs text-ink placeholder:text-muted focus:border-accent focus:bg-surface sm:w-52"
            />
          </label>

          <select
            aria-label="Filter by classification"
            value={classFilter}
            onChange={(e) => {
              setClassFilter(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-control border border-line bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-subtle"
          >
            {CLASSIFICATION_FILTERS.map((opt) => (
              <option key={opt.id} value={opt.id}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div role="status" className="sr-live">
        {sortAnnouncement}
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby={captionId}
        className="overflow-x-auto"
      >
        <table className="w-full min-w-[740px] border-collapse text-left text-sm">
          <caption className="sr-live">{title}</caption>
          <thead className="border-b border-line bg-canvas text-xs font-medium text-muted">
            <tr>
              {[
                { key: "id", label: "Transaction ID", align: "left" },
                { key: "merchant", label: "Merchant", align: "left" },
                { key: "txn_date", label: "Date", align: "left" },
                { key: "amount_paise", label: "Amount", align: "right" },
                { key: "payment_type", label: "Payment type", align: "left" },
                { key: "classification", label: "Classification", align: "left" },
              ].map((col) => (
                <th
                  key={col.key}
                  scope="col"
                  aria-sort={sortCol === col.key ? sortDir : undefined}
                  className="p-0"
                >
                  <button
                    type="button"
                    aria-description="Sortable"
                    onClick={() => handleSort(col.key, col.label)}
                    className={`flex min-h-[40px] w-full items-center gap-1.5 px-4 py-2.5 text-xs font-medium text-muted hover:text-ink ${
                      col.align === "right" ? "justify-end" : "justify-start"
                    }`}
                  >
                    <span>{col.label}</span>
                    {renderSortIcon(col.key)}
                  </button>
                </th>
              ))}
              <th scope="col" className="px-4 py-2.5 text-xs font-medium text-muted">
                Status
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {pageRows.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-sm text-muted">
                  No transactions match the current filter.
                </td>
              </tr>
            ) : (
              pageRows.map((tx) => {
                const displayClass = classifyTransactionDisplay(tx.classification);
                const statusKey =
                  tx.classification === "regular" ? "regular" : tx.classification;
                return (
                  <tr key={tx.id} className="hover:bg-canvas/70">
                    <td className="px-4 py-3 text-xs tabular-nums text-muted">
                      TXN-{String(tx.id).padStart(4, "0")}
                    </td>
                    <th scope="row" className="px-4 py-3 font-medium text-ink">
                      {onSelectMerchant && tx.classification !== "regular" ? (
                        <button
                          type="button"
                          onClick={() => onSelectMerchant(tx.merchant_key)}
                          className="text-left hover:text-accent"
                        >
                          {tx.merchant}
                        </button>
                      ) : (
                        tx.merchant
                      )}
                    </th>
                    <td className="px-4 py-3 tabular-nums text-muted">
                      {formatShortDate(tx.txn_date)}
                    </td>
                    <td className="px-4 py-3 text-right font-medium tabular-nums text-ink">
                      {formatInrFromPaise(tx.amount_paise)}
                    </td>
                    <td className="px-4 py-3 text-muted">{tx.payment_type}</td>
                    <td className="px-4 py-3 text-ink">{displayClass}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={statusKey} />
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-5 py-3 text-xs text-muted">
        <span className="tabular-nums">
          Showing {sorted.length === 0 ? 0 : (safePage - 1) * pageSize + 1} to{" "}
          {Math.min(safePage * pageSize, sorted.length)} of {sorted.length} transactions
        </span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            disabled={safePage <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="inline-flex h-8 items-center gap-1 rounded-control border border-line bg-surface px-2.5 font-medium text-ink hover:bg-surface-subtle disabled:opacity-40"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Previous
          </button>
          <span className="px-2 tabular-nums text-ink">
            Page {safePage} / {totalPages}
          </span>
          <button
            type="button"
            disabled={safePage >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            className="inline-flex h-8 items-center gap-1 rounded-control border border-line bg-surface px-2.5 font-medium text-ink hover:bg-surface-subtle disabled:opacity-40"
          >
            Next
            <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>
    </section>
  );
}
