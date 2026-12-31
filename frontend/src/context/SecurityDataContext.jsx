import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  checkHealth,
  deleteWhitelist,
  fetchAlerts,
  fetchSampleCsv,
  fetchSubscriptions,
  fetchTransactions,
  fetchWhitelist,
  getExecutionMode,
  markAlertRead,
  resetDemoWorkspace,
  runAnalysis,
  uploadTransactionsCsv,
  upsertWhitelist,
} from "../services/api";

const SecurityDataContext = createContext(null);

export function SecurityDataProvider({ children }) {
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [error, setError] = useState(null);
  const [health, setHealth] = useState(null);
  const [executionMode, setExecutionMode] = useState(() => getExecutionMode());
  const [analysis, setAnalysis] = useState(null);
  const [subscriptions, setSubscriptions] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [whitelist, setWhitelist] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [globalSearch, setGlobalSearch] = useState("");
  const [dateRange, setDateRange] = useState("6m");
  const [selectedMonth, setSelectedMonth] = useState("all");
  const [isDemoData, setIsDemoData] = useState(false);
  const [toast, setToast] = useState(null);
  const [importModalOpen, setImportModalOpen] = useState(false);
  const [selectedSubKey, setSelectedSubKey] = useState(null);
  const [markedForReview, setMarkedForReview] = useState(() => new Set());

  const showToast = useCallback((type, message) => {
    setToast({ type, message, id: Date.now() });
  }, []);

  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(timer);
  }, [toast]);

  const refreshAll = useCallback(async ({ triggerAnalyze = false } = {}) => {
    setError(null);
    try {
      const healthData = await checkHealth();
      setHealth(healthData);
      const activeMode = healthData?.mode || getExecutionMode();
      setExecutionMode(activeMode);
      if (activeMode === "local") {
        setIsDemoData(true);
      }

      let analysisData = null;
      if (triggerAnalyze) {
        analysisData = await runAnalysis();
        setAnalysis(analysisData);
      }

      const [subsData, alertsData, wlData, txData] = await Promise.all([
        fetchSubscriptions(),
        fetchAlerts(),
        fetchWhitelist(),
        fetchTransactions(),
      ]);

      // If transactions exist in SQLite but subscriptions haven't been analyzed yet, run analyze automatically
      if (!triggerAnalyze && txData.length > 0 && subsData.length === 0) {
        const autoAnalysis = await runAnalysis();
        setAnalysis(autoAnalysis);
        const [freshSubs, freshAlerts, freshTx] = await Promise.all([
          fetchSubscriptions(),
          fetchAlerts(),
          fetchTransactions(),
        ]);
        setSubscriptions(freshSubs);
        setAlerts(freshAlerts);
        setWhitelist(wlData);
        setTransactions(freshTx);
      } else {
        setSubscriptions(subsData);
        setAlerts(alertsData);
        setWhitelist(wlData);
        setTransactions(txData);
        if (!analysisData && txData.length > 0) {
          // Synthesize summary counts from current persisted records until user re-runs analyze
          setAnalysis((prev) =>
            prev || {
              analyzed_at: subsData[0]?.updated_at || new Date().toISOString(),
              transactions_analyzed: txData.length,
              merchants_analyzed: new Set(txData.map((t) => t.merchant_key)).size,
              subscriptions_saved: subsData.length,
              alerts_active: alertsData.length,
              alerts_created: 0,
              counts_by_status: {
                essential: subsData.filter((s) => s.status === "essential").length,
                subscription: subsData.filter((s) => s.status === "subscription").length,
                price_hike: subsData.filter((s) => s.status === "price_hike").length,
                trial_trap: subsData.filter((s) => s.status === "trial_trap").length,
                suspicious: subsData.filter((s) => s.status === "suspicious").length,
              },
            }
          );
        }
      }
    } catch (err) {
      setError(
        err?.message ||
          "Unable to reach the SubGuard API. Ensure Flask is running on http://127.0.0.1:5000."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const handleRunAnalysis = useCallback(async () => {
    setBusyAction(true);
    try {
      await refreshAll({ triggerAnalyze: true });
      showToast("success", "Security analysis completed against stored transactions.");
    } catch (err) {
      showToast("error", err?.message || "Failed to run analysis.");
    } finally {
      setBusyAction(false);
    }
  }, [refreshAll, showToast]);

  const handleUploadCsvFile = useCallback(
    async (file, { demo = false } = {}) => {
      setBusyAction(true);
      try {
        const uploadRes = await uploadTransactionsCsv(file);
        const analysisRes = await runAnalysis();
        setAnalysis(analysisRes);
        await refreshAll();
        if (demo) setIsDemoData(true);
        showToast(
          "success",
          uploadRes.duplicate_upload
            ? `No duplicate rows added (${uploadRes.rows_skipped} already stored). Analysis refreshed.`
            : `Imported ${uploadRes.rows_inserted} transactions and detected ${analysisRes.alerts_active} alert(s).`
        );
        return { uploadRes, analysisRes };
      } finally {
        setBusyAction(false);
      }
    },
    [refreshAll, showToast]
  );

  const handleLoadSampleDataset = useCallback(
    async (dataset = "clean") => {
      setBusyAction(true);
      try {
        const sample = await fetchSampleCsv(dataset);
        const blob = new Blob([sample.csv_text], { type: "text/csv" });
        const file = new File([blob], sample.filename, { type: "text/csv" });
        await handleUploadCsvFile(file, { demo: true });
      } catch (err) {
        showToast("error", err?.message || "Failed to load synthetic sample dataset.");
      } finally {
        setBusyAction(false);
      }
    },
    [handleUploadCsvFile, showToast]
  );

  const handleResetDemoData = useCallback(async () => {
    setBusyAction(true);
    try {
      const res = await resetDemoWorkspace();
      setAnalysis(res.analysis);
      setSelectedMonth("all");
      setGlobalSearch("");
      setMarkedForReview(new Set());
      setIsDemoData(true);
      await refreshAll();
      showToast(
        "success",
        res.mode === "local"
          ? "Demo data reset in browser storage with fresh detection results."
          : "Synthetic demo dataset reloaded and re-analyzed."
      );
    } catch (err) {
      showToast("error", err?.message || "Failed to reset demo data.");
    } finally {
      setBusyAction(false);
    }
  }, [refreshAll, showToast]);

  const handleMarkAlertReviewed = useCallback(
    async (alertId, isRead = true) => {
      setBusyAction(true);
      try {
        const updated = await markAlertRead(alertId, isRead);
        setAlerts((prev) => prev.map((a) => (a.id === alertId ? updated : a)));
        showToast(
          "success",
          isRead ? "Alert marked as reviewed." : "Alert reopened as unread."
        );
      } catch (err) {
        showToast("error", err?.message || "Failed to update alert status.");
      } finally {
        setBusyAction(false);
      }
    },
    [showToast]
  );

  const handleAddWhitelist = useCallback(
    async (merchant, category = "") => {
      setBusyAction(true);
      try {
        const saved = await upsertWhitelist(merchant, category);
        await refreshAll({ triggerAnalyze: true });
        showToast(
          "success",
          `Protected "${saved.merchant}" as an essential payment and re-ran analysis.`
        );
        return saved;
      } catch (err) {
        showToast("error", err?.message || "Failed to add essential merchant.");
        throw err;
      } finally {
        setBusyAction(false);
      }
    },
    [refreshAll, showToast]
  );

  const handleRemoveWhitelist = useCallback(
    async (whitelistId, merchantName) => {
      setBusyAction(true);
      try {
        await deleteWhitelist(whitelistId);
        await refreshAll({ triggerAnalyze: true });
        showToast(
          "success",
          `Removed "${merchantName}" from essential whitelist and re-ran analysis.`
        );
      } catch (err) {
        showToast("error", err?.message || "Failed to remove whitelist entry.");
      } finally {
        setBusyAction(false);
      }
    },
    [refreshAll, showToast]
  );

  const toggleFlagForReview = useCallback(
    (merchantKey, merchantName) => {
      setMarkedForReview((prev) => {
        const next = new Set(prev);
        if (next.has(merchantKey)) {
          next.delete(merchantKey);
          showToast("success", `Cleared review hold on ${merchantName}.`);
        } else {
          next.add(merchantKey);
          showToast("success", `Flagged ${merchantName} for manual follow-up review.`);
        }
        return next;
      });
    },
    [showToast]
  );

  const availableMonths = useMemo(() => {
    const months = new Set();
    for (const tx of transactions) {
      if (tx.txn_date && tx.txn_date.length >= 7) {
        months.add(tx.txn_date.slice(0, 7));
      }
    }
    return Array.from(months).sort().reverse();
  }, [transactions]);

  const latestDataDate = useMemo(() => {
    if (!transactions.length) return null;
    return transactions.reduce(
      (max, tx) => (tx.txn_date > max ? tx.txn_date : max),
      transactions[0].txn_date
    );
  }, [transactions]);

  const selectedSubscription = useMemo(
    () => subscriptions.find((s) => s.merchant_key === selectedSubKey) || null,
    [subscriptions, selectedSubKey]
  );

  const value = useMemo(
    () => ({
      loading,
      busyAction,
      error,
      health,
      executionMode,
      isLocalMode: executionMode === "local",
      analysis,
      subscriptions,
      alerts,
      whitelist,
      transactions,
      availableMonths,
      latestDataDate,
      globalSearch,
      setGlobalSearch,
      dateRange,
      setDateRange,
      selectedMonth,
      setSelectedMonth,
      isDemoData,
      toast,
      setToast,
      showToast,
      importModalOpen,
      setImportModalOpen,
      selectedSubKey,
      setSelectedSubKey,
      selectedSubscription,
      markedForReview,
      toggleFlagForReview,
      refreshAll,
      handleRunAnalysis,
      handleUploadCsvFile,
      handleLoadSampleDataset,
      handleResetDemoData,
      handleMarkAlertReviewed,
      handleAddWhitelist,
      handleRemoveWhitelist,
    }),
    [
      loading,
      busyAction,
      error,
      health,
      executionMode,
      analysis,
      subscriptions,
      alerts,
      whitelist,
      transactions,
      availableMonths,
      latestDataDate,
      globalSearch,
      dateRange,
      selectedMonth,
      isDemoData,
      toast,
      showToast,
      importModalOpen,
      selectedSubKey,
      selectedSubscription,
      markedForReview,
      toggleFlagForReview,
      refreshAll,
      handleRunAnalysis,
      handleUploadCsvFile,
      handleLoadSampleDataset,
      handleResetDemoData,
      handleMarkAlertReviewed,
      handleAddWhitelist,
      handleRemoveWhitelist,
    ]
  );

  return (
    <SecurityDataContext.Provider value={value}>
      {children}
    </SecurityDataContext.Provider>
  );
}

export function useSecurityData() {
  const ctx = useContext(SecurityDataContext);
  if (!ctx) {
    throw new Error("useSecurityData must be used inside SecurityDataProvider");
  }
  return ctx;
}
