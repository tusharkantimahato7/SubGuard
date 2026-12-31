/**
 * Exact integer-paise formatting, percentage math, date helpers, and
 * lightweight client-side CSV preview/mapping helpers for SubGuard.
 */

const indianNumberFormatter = new Intl.NumberFormat("en-IN");

/**
 * Format integer paise (e.g. 1200000 -> "₹12,000.00") without float drift.
 */
export function formatInrFromPaise(paise, { showDecimals = true } = {}) {
  if (paise === null || paise === undefined || Number.isNaN(Number(paise))) {
    return "—";
  }
  const intVal = Math.trunc(Number(paise));
  const negative = intVal < 0;
  const absVal = Math.abs(intVal);
  const rupees = Math.floor(absVal / 100);
  const rem = absVal % 100;
  const rupeesFormatted = indianNumberFormatter.format(rupees);
  const sign = negative ? "-" : "";
  if (!showDecimals && rem === 0) {
    return `${sign}₹${rupeesFormatted}`;
  }
  return `${sign}₹${rupeesFormatted}.${String(rem).padStart(2, "0")}`;
}

/**
 * Exact percentage increase/decrease from integer paise using integer math
 * scaled to basis points (2 decimal places).
 */
export function computePctChange(previousPaise, currentPaise) {
  if (!previousPaise || previousPaise <= 0 || currentPaise === null || currentPaise === undefined) {
    return null;
  }
  const diff = currentPaise - previousPaise;
  const bps = Math.round((diff * 10000) / previousPaise);
  const sign = bps > 0 ? "+" : bps < 0 ? "-" : "";
  const absBps = Math.abs(bps);
  const whole = Math.floor(absBps / 100);
  const frac = String(absBps % 100).padStart(2, "0");
  return {
    diffPaise: diff,
    bps,
    label: `${sign}${whole}.${frac}%`,
    isIncrease: diff > 0,
    isDecrease: diff < 0,
  };
}

export function formatCadence(frequencyDays) {
  if (!frequencyDays) return "Variable";
  if (frequencyDays <= 10) return `Weekly (~${frequencyDays}d)`;
  if (frequencyDays >= 24 && frequencyDays <= 35) return `Monthly (~${frequencyDays}d)`;
  if (frequencyDays >= 350) return `Yearly (~${frequencyDays}d)`;
  return `Every ${frequencyDays} days`;
}

export function formatShortDate(isoStr) {
  if (!isoStr) return "—";
  const match = String(isoStr).match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return isoStr;
  const [, year, month, day] = match;
  const dateObj = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(dateObj);
}

export function formatTimestamp(isoStr) {
  if (!isoStr) return "Not analyzed yet";
  const dateObj = new Date(isoStr);
  if (Number.isNaN(dateObj.getTime())) return isoStr;
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dateObj);
}

export function daysBetweenIso(fromIso, toIso) {
  if (!fromIso || !toIso) return null;
  const a = new Date(`${fromIso}T00:00:00Z`).getTime();
  const b = new Date(`${toIso}T00:00:00Z`).getTime();
  if (Number.isNaN(a) || Number.isNaN(b)) return null;
  return Math.round((b - a) / 86400000);
}

export function inferCategory(merchant, status) {
  const name = String(merchant || "").toLowerCase();
  if (name.includes("rent") || name.includes("mortgage")) return "Housing";
  if (name.includes("electric") || name.includes("bescom") || name.includes("power")) return "Electricity";
  if (name.includes("broadband") || name.includes("wifi") || name.includes("fiber") || name.includes("airtel") || name.includes("jio")) return "Internet & Telecom";
  if (name.includes("water") || name.includes("gas") || name.includes("utility")) return "Utilities";
  if (name.includes("insurance") || name.includes("lic") || name.includes("emi") || name.includes("loan")) return "Insurance & EMI";
  if (name.includes("netflix") || name.includes("spotify") || name.includes("prime") || name.includes("hotstar") || name.includes("youtube")) return "Entertainment";
  if (name.includes("google") || name.includes("apple") || name.includes("microsoft") || name.includes("adobe")) return "Cloud & Software";
  if (name.includes("swiggy") || name.includes("zomato") || name.includes("blinkit")) return "Food & Groceries";
  if (name.includes("uber") || name.includes("ola")) return "Transport";
  if (name.includes("amazon") || name.includes("croma") || name.includes("decathlon")) return "Retail";
  if (name.includes("pharmacy") || name.includes("apollo")) return "Healthcare";
  if (status === "essential") return "Essential Bill";
  if (status === "trial_trap" || status === "suspicious") return "Unverified App";
  return "Digital Service";
}

export function classifyTransactionDisplay(classification) {
  switch (classification) {
    case "essential":
      return "Essential";
    case "subscription":
    case "price_hike":
      return "Subscription";
    case "suspicious":
    case "trial_trap":
      return "Suspicious";
    default:
      return "Regular";
  }
}

export function parseCsvLine(line) {
  const cells = [];
  let current = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      cells.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  cells.push(current.trim());
  return cells;
}

export function parseCsvTextPreview(text) {
  const cleaned = text.replace(/^\uFEFF/, "");
  const lines = cleaned.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length === 0) {
    return { headers: [], rows: [] };
  }
  const headers = parseCsvLine(lines[0]);
  const rows = lines.slice(1).map((line, idx) => {
    const values = parseCsvLine(line);
    const obj = { __line: idx + 2 };
    headers.forEach((h, i) => {
      obj[h] = values[i] ?? "";
    });
    return obj;
  });
  return { headers, rows };
}

export function autoMapColumns(headers) {
  const lowerMap = new Map(headers.map((h) => [h.toLowerCase().trim(), h]));
  const pick = (candidates) => {
    for (const c of candidates) {
      if (lowerMap.has(c)) return lowerMap.get(c);
    }
    return "";
  };
  return {
    transaction_id: pick(["transaction_id", "txn_id", "id"]),
    date: pick(["date", "txn_date", "transaction_date"]),
    merchant: pick(["merchant", "merchant_name", "vendor", "description"]),
    amount: pick(["amount", "amount_inr", "value", "debit"]),
    payment_type: pick(["payment_type", "payment_method", "method", "mode"]),
    category: pick(["category", "type"]),
  };
}

function escapeCsvCell(value) {
  const str = String(value ?? "");
  if (str.includes(",") || str.includes('"') || str.includes("\n")) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function buildMappedBackendCsv(rows, mapping) {
  const header = "date,merchant,amount,payment_type";
  const body = rows.map((row) =>
    [
      escapeCsvCell(row[mapping.date] ?? ""),
      escapeCsvCell(row[mapping.merchant] ?? ""),
      escapeCsvCell(row[mapping.amount] ?? ""),
      escapeCsvCell(row[mapping.payment_type] ?? ""),
    ].join(",")
  );
  return `${header}\n${body.join("\n")}\n`;
}

function isValidIsoCalendarDate(str) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(str);
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const dt = new Date(Date.UTC(year, month - 1, day));
  return (
    dt.getUTCFullYear() === year &&
    dt.getUTCMonth() === month - 1 &&
    dt.getUTCDate() === day
  );
}

export function validateMappedRowsClient(rows, mapping) {
  const issues = [];
  const decimalRe = /^\d+(\.\d{1,2})?$/;
  const MAX_RUPEES = 90071992547409.91;

  if (!mapping.date || !mapping.merchant || !mapping.amount || !mapping.payment_type) {
    issues.push("Map all four required fields: Date, Merchant, Amount, and Payment Method.");
    return issues;
  }

  for (const row of rows.slice(0, 200)) {
    const lineNum = row.__line;
    const d = String(row[mapping.date] ?? "").trim();
    const m = String(row[mapping.merchant] ?? "").trim();
    const a = String(row[mapping.amount] ?? "").trim();
    const p = String(row[mapping.payment_type] ?? "").trim();

    if (!isValidIsoCalendarDate(d)) {
      issues.push(`Row ${lineNum}: date '${d}' must be a valid YYYY-MM-DD calendar date.`);
    }
    if (!m) {
      issues.push(`Row ${lineNum}: merchant is empty.`);
    }
    if (!decimalRe.test(a) || Number(a) <= 0 || Number(a) > MAX_RUPEES) {
      issues.push(`Row ${lineNum}: amount '${a}' must be a valid positive decimal (up to 2 decimals, no ₹ or commas).`);
    }
    if (!p) {
      issues.push(`Row ${lineNum}: payment method is empty.`);
    }
    if (issues.length >= 6) break;
  }
  return issues;
}
