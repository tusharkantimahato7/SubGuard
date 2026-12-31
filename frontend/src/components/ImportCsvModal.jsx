import React, { useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  Lock,
  Upload,
} from "lucide-react";
import { ModalDialog } from "./ModalDialog";
import { useSecurityData } from "../context/SecurityDataContext";
import {
  autoMapColumns,
  buildMappedBackendCsv,
  parseCsvTextPreview,
  validateMappedRowsClient,
} from "../services/format";

export function ImportCsvModal() {
  const {
    importModalOpen,
    setImportModalOpen,
    busyAction,
    handleUploadCsvFile,
    handleLoadSampleDataset,
  } = useSecurityData();

  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);
  const [fileName, setFileName] = useState("");
  const [headers, setHeaders] = useState([]);
  const [rows, setRows] = useState([]);
  const [mapping, setMapping] = useState({
    transaction_id: "",
    date: "",
    merchant: "",
    amount: "",
    payment_type: "",
    category: "",
  });
  const [fileError, setFileError] = useState("");
  const [serverErrors, setServerErrors] = useState([]);
  const [resultMessage, setResultMessage] = useState("");

  const resetState = () => {
    setFileName("");
    setHeaders([]);
    setRows([]);
    setMapping({
      transaction_id: "",
      date: "",
      merchant: "",
      amount: "",
      payment_type: "",
      category: "",
    });
    setFileError("");
    setServerErrors([]);
    setResultMessage("");
  };

  const handleClose = () => {
    setImportModalOpen(false);
    resetState();
  };

  const processSelectedFile = async (file) => {
    setFileError("");
    setServerErrors([]);
    setResultMessage("");

    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setFileError("Select a UTF-8 .csv file. Binary spreadsheets or images are not supported.");
      return;
    }
    if (file.size === 0) {
      setFileError("The selected CSV file is empty.");
      return;
    }

    try {
      const text = await file.text();
      if (text.includes("\0")) {
        setFileError("Selected file contains binary NUL bytes and is not a valid UTF-8 text CSV.");
        return;
      }
      const parsed = parseCsvTextPreview(text);
      if (parsed.headers.length === 0) {
        setFileError("Could not detect a header row in this CSV.");
        return;
      }
      if (parsed.rows.length === 0) {
        setFileError("The CSV contains a header row but no transaction rows.");
        return;
      }
      setFileName(file.name);
      setHeaders(parsed.headers);
      setRows(parsed.rows);
      setMapping(autoMapColumns(parsed.headers));
    } catch {
      setFileError("Unable to read the selected file as UTF-8 text.");
    }
  };

  const clientIssues = useMemo(() => {
    if (!rows.length) return [];
    return validateMappedRowsClient(rows, mapping);
  }, [rows, mapping]);

  const handleConfirmImport = async () => {
    setServerErrors([]);
    setFileError("");
    setResultMessage("");

    if (!rows.length) return;
    const csvText = buildMappedBackendCsv(rows, mapping);
    const mappedFile = new File([csvText], fileName || "mapped_upload.csv", {
      type: "text/csv",
    });

    try {
      const { uploadRes, analysisRes } = await handleUploadCsvFile(mappedFile);
      setResultMessage(
        uploadRes.duplicate_upload
          ? `All ${uploadRes.rows_skipped} row(s) were already stored. Re-ran analysis (${analysisRes.alerts_active} active alerts).`
          : `Imported ${uploadRes.rows_inserted} transactions and detected ${analysisRes.subscriptions_saved} tracked recurring merchants with ${analysisRes.alerts_active} alert(s).`
      );
      setTimeout(() => {
        handleClose();
      }, 1100);
    } catch (err) {
      if (err?.payload?.errors && Array.isArray(err.payload.errors)) {
        setServerErrors(err.payload.errors);
      } else {
        setFileError(err?.message || "CSV upload failed.");
      }
    }
  };

  const handleDemoLoad = async (dataset) => {
    setFileError("");
    setServerErrors([]);
    await handleLoadSampleDataset(dataset);
    handleClose();
  };

  return (
    <ModalDialog
      open={importModalOpen}
      onClose={handleClose}
      title="Import transaction CSV"
      subtitle="Upload a bank or UPI statement export to run rule-based subscription and mandate checks."
      maxWidthClass="max-w-3xl"
    >
      <div className="space-y-5">
        <div className="flex items-start gap-2.5 rounded-control border border-line bg-canvas px-4 py-3 text-xs text-muted">
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <p>
            <span className="font-medium text-ink">Privacy guarantee:</span> Never enter banking
            passwords, UPI PINs, OTPs, or card CVVs. SubGuard inspects uploaded CSV files locally
            and does not connect to live bank accounts or block payments.
          </p>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            const dropped = e.dataTransfer.files?.[0];
            processSelectedFile(dropped);
          }}
          className={`flex flex-col items-center justify-center rounded-card border-2 border-dashed px-6 py-8 text-center ${
            dragOver
              ? "border-accent bg-accent-soft/60"
              : "border-line bg-canvas hover:border-accent/50"
          }`}
        >
          <Upload className="h-7 w-7 text-accent" aria-hidden="true" />
          <p className="mt-2.5 text-sm font-medium text-ink">
            {fileName ? `Loaded: ${fileName} (${rows.length} rows)` : "Drag and drop a CSV statement here"}
          </p>
          <p className="mt-1 text-xs text-muted">
            Supports columns: transaction_id, date / txn_date, merchant, amount, payment_method / payment_type, category
          </p>
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover"
            >
              <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
              Browse CSV file
            </button>
            <button
              type="button"
              disabled={busyAction}
              onClick={() => handleDemoLoad("clean")}
              className="inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-control border border-line bg-surface px-3.5 text-sm font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
            >
              <Database className="h-4 w-4 text-muted" aria-hidden="true" />
              Load demo (clean)
            </button>
            <button
              type="button"
              disabled={busyAction}
              onClick={() => handleDemoLoad("messy")}
              className="inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-control border border-line bg-surface px-3.5 text-sm font-medium text-ink hover:bg-surface-subtle disabled:opacity-50"
            >
              Load demo (messy)
            </button>
          </div>
          <input
            ref={inputRef}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={(e) => processSelectedFile(e.target.files?.[0])}
          />
        </div>

        {fileError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-control border border-danger/30 bg-danger-soft px-4 py-3 text-sm text-danger"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{fileError}</span>
          </div>
        ) : null}

        {headers.length > 0 ? (
          <>
            <div>
              <h2 className="text-sm font-semibold text-ink">Column mapping</h2>
              <p className="mt-0.5 text-xs text-muted">
                Verify how your CSV columns map to SubGuard&apos;s required fields before importing.
              </p>
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {[
                  { key: "date", label: "Date (YYYY-MM-DD)", required: true },
                  { key: "merchant", label: "Merchant name", required: true },
                  { key: "amount", label: "Amount (INR)", required: true },
                  { key: "payment_type", label: "Payment method", required: true },
                  { key: "transaction_id", label: "Transaction ID (optional)", required: false },
                  { key: "category", label: "Category (optional)", required: false },
                ].map((field) => (
                  <label key={field.key} className="block text-xs font-medium text-ink">
                    <span>
                      {field.label}
                      {field.required ? <span className="text-danger"> *</span> : null}
                    </span>
                    <select
                      value={mapping[field.key]}
                      onChange={(e) =>
                        setMapping((prev) => ({ ...prev, [field.key]: e.target.value }))
                      }
                      className="mt-1 block h-9 w-full rounded-control border border-line bg-surface px-2.5 text-sm text-ink"
                    >
                      <option value="">
                        {field.required ? "Select column..." : "Not mapped"}
                      </option>
                      {headers.map((h) => (
                        <option key={h} value={h}>
                          {h}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
            </div>

            {clientIssues.length > 0 ? (
              <div
                role="alert"
                className="rounded-control border border-warning/40 bg-warning-soft px-4 py-3 text-xs text-ink"
              >
                <div className="font-semibold text-warning">Pre-upload validation checks</div>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {clientIssues.map((msg) => (
                    <li key={msg}>{msg}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            {serverErrors.length > 0 ? (
              <div
                role="alert"
                className="rounded-control border border-danger/30 bg-danger-soft px-4 py-3 text-xs text-danger"
              >
                <div className="font-semibold">
                  Backend rejected CSV (all-or-nothing policy — 0 rows inserted)
                </div>
                <ul className="mt-1 list-disc space-y-0.5 pl-4">
                  {serverErrors.slice(0, 8).map((err, i) => (
                    <li key={`${err.row}-${err.field}-${i}`}>
                      Row {err.row} ({err.field}): {err.reason}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div>
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink">
                  Preview (first {Math.min(rows.length, 6)} of {rows.length} rows)
                </h2>
              </div>
              <div className="mt-2 overflow-x-auto rounded-control border border-line">
                <table className="w-full min-w-[460px] border-collapse text-left text-xs">
                  <thead className="border-b border-line bg-canvas font-medium text-muted">
                    <tr>
                      <th scope="col" className="px-3 py-2">Date</th>
                      <th scope="col" className="px-3 py-2">Merchant</th>
                      <th scope="col" className="px-3 py-2">Payment method</th>
                      <th scope="col" className="px-3 py-2 text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line bg-surface">
                    {rows.slice(0, 6).map((row) => (
                      <tr key={row.__line}>
                        <td className="px-3 py-2 tabular-nums text-ink">
                          {mapping.date ? row[mapping.date] : "—"}
                        </td>
                        <td className="px-3 py-2 text-ink">
                          {mapping.merchant ? row[mapping.merchant] : "—"}
                        </td>
                        <td className="px-3 py-2 text-muted">
                          {mapping.payment_type ? row[mapping.payment_type] : "—"}
                        </td>
                        <td className="px-3 py-2 text-right font-medium tabular-nums text-ink">
                          {mapping.amount ? row[mapping.amount] : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        ) : null}

        {resultMessage ? (
          <div
            role="status"
            className="flex items-start gap-2 rounded-control border border-success/30 bg-success-soft px-4 py-3 text-sm text-success"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{resultMessage}</span>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line pt-4">
          <button
            type="button"
            onClick={handleClose}
            className="inline-flex h-9 items-center rounded-control border border-line bg-surface px-4 text-sm font-medium text-ink hover:bg-surface-subtle"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={busyAction || rows.length === 0 || !mapping.date || !mapping.merchant || !mapping.amount || !mapping.payment_type}
            onClick={handleConfirmImport}
            className="inline-flex h-9 items-center gap-1.5 rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover disabled:opacity-50"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            {busyAction ? "Importing & analyzing..." : `Confirm import (${rows.length} rows)`}
          </button>
        </div>
      </div>
    </ModalDialog>
  );
}
