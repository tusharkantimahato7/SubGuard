import React, { useMemo } from "react";
import { RefreshCw, Upload } from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { TransactionsTable } from "../components/TransactionsTable";
import {
  ApiErrorPanel,
  EmptyWorkspaceBanner,
  LoadingSkeleton,
} from "../components/StatePanels";
import { formatInrFromPaise } from "../services/format";

export function TransactionsPage() {
  const {
    loading,
    busyAction,
    error,
    transactions,
    globalSearch,
    setImportModalOpen,
    setSelectedSubKey,
    handleRunAnalysis,
    handleLoadSampleDataset,
    refreshAll,
  } = useSecurityData();

  const totals = useMemo(() => {
    let totalPaise = 0;
    let essentialPaise = 0;
    let flaggedCount = 0;
    for (const tx of transactions) {
      const p = Number(tx.amount_paise) || 0;
      totalPaise += p;
      if (tx.classification === "essential") essentialPaise += p;
      if (
        tx.classification === "price_hike" ||
        tx.classification === "trial_trap" ||
        tx.classification === "suspicious"
      ) {
        flaggedCount += 1;
      }
    }
    return { totalPaise, essentialPaise, flaggedCount };
  }, [transactions]);

  if (loading) return <LoadingSkeleton />;
  if (error) return <ApiErrorPanel message={error} onRetry={() => refreshAll()} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-ink">All transactions</h2>
          <p className="text-sm text-muted">
            Full imported statement ledger stored in exact integer paise
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={busyAction}
            onClick={handleRunAnalysis}
            className="inline-flex h-9 items-center gap-1.5 rounded-control border border-line bg-surface px-3.5 text-sm font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Re-analyze
          </button>
          <button
            type="button"
            onClick={() => setImportModalOpen(true)}
            className="inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Import CSV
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
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Total statement volume</div>
              <div className="mt-1.5 text-2xl font-semibold tabular-nums text-ink">
                {formatInrFromPaise(totals.totalPaise)}
              </div>
              <p className="mt-1 text-xs text-muted">{transactions.length} imported rows</p>
            </div>
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Protected essentials volume</div>
              <div className="mt-1.5 text-2xl font-semibold tabular-nums text-success">
                {formatInrFromPaise(totals.essentialPaise)}
              </div>
              <p className="mt-1 text-xs text-muted">Excluded from trap alerts</p>
            </div>
            <div className="rounded-card border border-line bg-surface p-4 shadow-card">
              <div className="text-xs font-medium text-muted">Flagged-merchant rows</div>
              <div className="mt-1.5 text-2xl font-semibold tabular-nums text-warning">
                {totals.flaggedCount}
              </div>
              <p className="mt-1 text-xs text-muted">Click any merchant to inspect history</p>
            </div>
          </div>

          <TransactionsTable
            transactions={transactions}
            globalSearch={globalSearch}
            pageSize={15}
            title="Transaction ledger"
            subtitle="Sortable by ID, merchant, date, exact amount, method, or classification"
            onSelectMerchant={(key) => setSelectedSubKey(key)}
          />
        </>
      )}
    </div>
  );
}
