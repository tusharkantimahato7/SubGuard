/**
 * Client-side SubGuard detection engine + localStorage persistence for
 * zero-backend GitHub Pages execution.
 *
 * Mirrors backend/engine/ rules, config/settings.yaml thresholds, strict CSV
 * validation (backend/services/csv_validation.py), and SQLite deduplication
 * semantics using exact integer paise (never floating-point currency math).
 */

export type CanonicalLabel =
  | "essential"
  | "trial_trap"
  | "suspicious"
  | "price_hike"
  | "subscription"
  | "not_enough_data"
  | "not_subscription";

export interface TransactionRecord {
  id: number;
  txn_date: string;
  merchant: string;
  merchant_key: string;
  amount_paise: number;
  amount_rupees: string;
  payment_type: string;
  occurrence_index: number;
  classification: string;
  created_at: string;
}

export interface SubscriptionRecord {
  id: number;
  merchant_key: string;
  merchant: string;
  previous_amount_paise: number | null;
  current_amount_paise: number;
  previous_amount_rupees: string | null;
  current_amount_rupees: string;
  frequency_days: number | null;
  last_paid_date: string;
  next_expected_date: string | null;
  status: CanonicalLabel;
  notes: string;
  updated_at: string;
}

export interface AlertRecord {
  id: number;
  merchant_key: string;
  merchant: string;
  alert_type: "price_hike" | "trial_trap" | "suspicious";
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface WhitelistRecord {
  id: number;
  merchant_key: string;
  merchant: string;
  category: string | null;
  added_at: string;
}

export interface AnalysisSummary {
  analyzed_at: string;
  transactions_analyzed: number;
  merchants_analyzed: number;
  subscriptions_saved: number;
  counts_by_status: Record<CanonicalLabel, number>;
  alerts_created: number;
  alerts_active: number;
}

export interface CsvFieldError {
  row: number;
  field: string;
  reason: string;
}

export interface UploadResponse {
  status: number;
  message: string;
  rows_inserted: number;
  rows_skipped: number;
  duplicate_upload: boolean;
  date_column: string;
  policy: "all_or_nothing";
}

export interface FirewallMetrics {
  upcoming30DayCount: number;
  monthlyDiscretionaryPaise: number;
  yearlyDiscretionaryPaise: number;
  estimatedAnnualizedPaise: number;
}

export class LocalCsvValidationError extends Error {
  status = 400;
  payload: { error: string; policy: string; errors: CsvFieldError[] };

  constructor(errors: CsvFieldError[], message = "CSV validation failed; no rows were imported.") {
    super(message);
    this.name = "LocalCsvValidationError";
    this.payload = {
      error: message,
      policy: "all_or_nothing",
      errors,
    };
  }
}

// ---------------------------------------------------------------------------
// Configuration mirrored from config/settings.yaml
// ---------------------------------------------------------------------------

const MAX_AMOUNT_PAISE = 9_007_199_254_740_991; // JS safe integer & SQLite 64-bit safe
const STORAGE_KEY = "subguard_local_firewall_v1";

const STRIP_PREFIXES = [
  "UPI/", "UPI-", "UPI ",
  "POS/", "POS-", "POS ",
  "AUTOPAY/", "AUTOPAY-", "AUTOPAY ",
  "BBPS/", "BBPS-", "BBPS ",
  "NEFT/", "NEFT-", "NEFT ",
  "IMPS/", "IMPS-", "IMPS ",
  "ECS/", "ECS-", "ECS ",
  "ACH/", "ACH-", "ACH ",
];

const STRIP_DOMAINS = [".co.in", ".com", ".in", ".io", ".net", ".org"];

const RECURRENCE_CFG = {
  minOccurrences: 3,
  amountTolerancePct: 5,
  minMatchingGapPct: 80,
  cycles: {
    weekly: { targetDays: 7, toleranceDays: 2 },
    monthly: { targetDays: 30, toleranceDays: 4 },
    yearly: { targetDays: 365, toleranceDays: 10 },
  },
} as const;

const PRICE_HIKE_CFG = {
  minOccurrences: 3,
  minIncreasePct: 15,
  minIncreasePaise: 1000, // Rs 10.00
  requireRegularGaps: true,
} as const;

const TRIAL_TRAP_CFG = {
  minOccurrences: 2,
  maxNewMerchantCharges: 3,
  maxInitialAmountPaise: 5000, // Rs 50.00
  minJumpMultiplier: 5,
  minConvertedAmountPaise: 10000, // Rs 100.00
  minTrialDays: 3,
  maxTrialDays: 14,
  assumedRenewalDays: 30,
} as const;

const SUSPICIOUS_CFG = {
  minOccurrences: 3,
  minIncreasePct: 150,
  minIncreasePaise: 10000, // Rs 100.00
  knownMerchants: new Set([
    "netflix",
    "spotify",
    "amazon prime",
    "hotstar",
    "disney+ hotstar",
    "youtube",
    "apple",
    "google",
    "microsoft",
    "adobe",
    "jio",
    "airtel",
  ]),
};

const ESSENTIAL_KEYWORDS = [
  "rent",
  "electricity",
  "bescom",
  "power",
  "broadband",
  "wifi",
  "fiber",
  "internet",
  "insurance",
  "lic",
  "emi",
  "loan",
  "mortgage",
  "water bill",
  "gas bill",
  "utility",
];

const ESSENTIAL_SMALL_CHANGE_TOLERANCE_PCT = 40;

const PERSISTED_SUB_STATUSES = new Set<CanonicalLabel>([
  "essential",
  "subscription",
  "price_hike",
  "trial_trap",
  "suspicious",
]);

const ALERT_STATUSES = new Set<CanonicalLabel>([
  "price_hike",
  "trial_trap",
  "suspicious",
]);

// ---------------------------------------------------------------------------
// Synthetic sample datasets (identical to data/sample/transactions_*.csv)
// ---------------------------------------------------------------------------

export const SAMPLE_CLEAN_CSV = `date,merchant,amount,payment_type
2026-07-01,House Rent,12000.00,NetBanking
2026-07-01,Zomato,393.00,UPI
2026-07-03,Blinkit,222.00,UPI
2026-07-05,Netflix,149.00,UPI AutoPay
2026-07-07,Swiggy,682.00,UPI
2026-07-07,Uber,150.00,Credit Card
2026-07-08,Airtel Broadband,799.00,UPI AutoPay
2026-07-08,Swiggy,768.00,Credit Card
2026-07-09,Swiggy,449.00,UPI
2026-07-10,BESCOM Electricity,1420.00,UPI
2026-07-12,Spotify,119.00,Credit Card
2026-07-18,ZyloSync App,99.00,Debit Card
2026-07-19,Blinkit,255.00,UPI
2026-07-20,Amazon,2503.00,Credit Card
2026-07-23,Swiggy,554.00,UPI
2026-07-24,Swiggy,635.00,UPI
2026-07-27,Swiggy,798.00,Credit Card
2026-07-28,Zomato,190.00,Debit Card
2026-07-29,Swiggy,398.00,Credit Card
2026-08-01,House Rent,12000.00,NetBanking
2026-08-03,Blinkit,281.00,UPI
2026-08-05,Amazon,930.00,UPI
2026-08-05,Netflix,149.00,UPI AutoPay
2026-08-05,Swiggy,449.00,Credit Card
2026-08-08,Airtel Broadband,799.00,UPI AutoPay
2026-08-10,Uber,330.00,Credit Card
2026-08-10,Zomato,504.00,UPI
2026-08-11,BESCOM Electricity,1685.00,UPI
2026-08-11,Uber,432.00,UPI
2026-08-12,Spotify,119.00,Credit Card
2026-08-15,Uber,237.00,Credit Card
2026-08-15,Zomato,687.00,UPI
2026-08-16,Amazon,489.00,Credit Card
2026-08-18,ZyloSync App,99.00,Debit Card
2026-08-22,Decathlon,1899.00,Credit Card
2026-08-25,Swiggy,379.00,Credit Card
2026-08-27,Swiggy,415.00,UPI
2026-08-29,Swiggy,735.00,UPI
2026-09-01,House Rent,12000.00,NetBanking
2026-09-01,Swiggy,488.00,Credit Card
2026-09-02,Amazon,3460.00,UPI
2026-09-02,Uber,109.00,UPI
2026-09-04,Netflix,149.00,UPI AutoPay
2026-09-06,Blinkit,426.00,UPI
2026-09-06,Zomato,676.00,UPI
2026-09-07,Uber,150.00,Credit Card
2026-09-08,Airtel Broadband,799.00,UPI AutoPay
2026-09-09,Swiggy,487.00,UPI
2026-09-10,Amazon,1026.00,UPI
2026-09-10,BESCOM Electricity,1940.00,UPI
2026-09-12,Spotify,119.00,Credit Card
2026-09-14,Apollo Pharmacy,465.00,UPI
2026-09-14,Zomato,395.00,Debit Card
2026-09-15,Blinkit,279.00,UPI
2026-09-15,Zomato,652.00,UPI
2026-09-17,ZyloSync App,99.00,Debit Card
2026-09-19,Blinkit,390.00,UPI
2026-09-24,Uber,356.00,UPI
2026-10-01,House Rent,12000.00,NetBanking
2026-10-05,Netflix,149.00,UPI AutoPay
2026-10-08,Airtel Broadband,799.00,UPI AutoPay
2026-10-10,BESCOM Electricity,1530.00,UPI
2026-10-10,Blinkit,553.00,UPI
2026-10-12,Spotify,119.00,Credit Card
2026-10-14,Uber,457.00,Credit Card
2026-10-17,Amazon,3312.00,UPI
2026-10-17,Swiggy,436.00,UPI
2026-10-18,ZyloSync App,99.00,Debit Card
2026-10-20,Zomato,211.00,UPI
2026-10-22,Amazon,2424.00,Credit Card
2026-10-23,Amazon,2686.00,Credit Card
2026-10-25,Zomato,250.00,UPI
2026-10-26,Blinkit,388.00,UPI
2026-10-27,Amazon,2582.00,Credit Card
2026-10-27,BookMyShow,640.00,UPI
2026-11-01,House Rent,12000.00,NetBanking
2026-11-05,Netflix,149.00,UPI AutoPay
2026-11-06,Zomato,716.00,UPI
2026-11-07,Zomato,325.00,Debit Card
2026-11-08,Airtel Broadband,799.00,UPI AutoPay
2026-11-10,BESCOM Electricity,1310.00,UPI
2026-11-12,Spotify,179.00,Credit Card
2026-11-15,Amazon,2941.00,UPI
2026-11-17,Swiggy,573.00,Credit Card
2026-11-18,ZyloSync App,299.00,Debit Card
2026-11-22,Blinkit,129.00,UPI
2026-11-29,Croma,4299.00,Credit Card
2026-11-29,Swiggy,258.00,UPI
2026-12-01,House Rent,12000.00,NetBanking
2026-12-03,Zomato,286.00,UPI
2026-12-04,FocusCraft Pro,2.00,UPI AutoPay
2026-12-05,Netflix,149.00,UPI AutoPay
2026-12-07,Blinkit,498.00,UPI
2026-12-08,Airtel Broadband,799.00,UPI AutoPay
2026-12-08,Zomato,610.00,Debit Card
2026-12-10,BESCOM Electricity,1495.00,UPI
2026-12-11,FocusCraft Pro,499.00,UPI AutoPay
2026-12-11,Swiggy,597.00,UPI
2026-12-11,Zomato,602.00,Debit Card
2026-12-12,Spotify,179.00,Credit Card
2026-12-13,Blinkit,493.00,UPI
2026-12-18,ZyloSync App,299.00,Debit Card
2026-12-19,Blinkit,225.00,UPI
2026-12-19,Uber,130.00,Credit Card
2026-12-21,Swiggy,422.00,UPI
2026-12-27,Uber,248.00,Credit Card
`;

export const SAMPLE_MESSY_CSV = `date,merchant,amount,payment_type
2026-07-01,NEFT HOUSE RENT 7001,12000.00,NetBanking
2026-07-01,UPI-ZOMATO 9837,393.00,UPI
2026-07-03,BLINKIT #9288,222.00,UPI
2026-07-05,NETFLIX.COM*8823,149.00,UPI AutoPay
2026-07-07,UPI-SWIGGY #4611,682.00,UPI
2026-07-07,UPI/UBER.COM*4644,150.00,Credit Card
2026-07-08,AIRTEL BROADBAND*7712,799.00,UPI AutoPay
2026-07-08,UPI/SWIGGY #7924,768.00,Credit Card
2026-07-09,UPI-SWIGGY*2674,449.00,UPI
2026-07-10,BBPS BESCOM ELECTRICITY*401,1420.00,UPI
2026-07-12,SPOTIFY*1029,119.00,Credit Card
2026-07-18,ZYLOSYNC APP*3104,99.00,Debit Card
2026-07-19,UPI/BLINKIT #7054,255.00,UPI
2026-07-20,UPI/AMAZON*2528,2503.00,Credit Card
2026-07-23,POS SWIGGY*5333,554.00,UPI
2026-07-24,SWIGGY 5803,635.00,UPI
2026-07-27,UPI-SWIGGY 1750,798.00,Credit Card
2026-07-28,UPI-ZOMATO #2832,190.00,Debit Card
2026-07-29,UPI/SWIGGY #2654,398.00,Credit Card
2026-08-01,UPI/HOUSE RENT*8002,12000.00,NetBanking
2026-08-03,BLINKIT*9666,281.00,UPI
2026-08-05,POS AMAZON.COM #4502,930.00,UPI
2026-08-05,UPI-NETFLIX.COM*4190,149.00,UPI AutoPay
2026-08-05,POS SWIGGY #7065,449.00,Credit Card
2026-08-08,BBPS AIRTEL BROADBAND 441,799.00,UPI AutoPay
2026-08-10,POS UBER*4652,330.00,Credit Card
2026-08-10,UPI/ZOMATO*2290,504.00,UPI
2026-08-11,UPI-BESCOM ELECTRICITY 992,1685.00,UPI
2026-08-11,POS UBER.COM*5564,432.00,UPI
2026-08-12,UPI/SPOTIFY*8841,119.00,Credit Card
2026-08-15,UBER.COM #9785,237.00,Credit Card
2026-08-15,ZOMATO 3103,687.00,UPI
2026-08-16,POS AMAZON #7396,489.00,Credit Card
2026-08-18,UPI-ZYLOSYNC APP*7821,99.00,Debit Card
2026-08-22,POS DECATHLON*8812,1899.00,Credit Card
2026-08-25,UPI/SWIGGY 9751,379.00,Credit Card
2026-08-27,SWIGGY 5422,415.00,UPI
2026-08-29,POS SWIGGY*4752,735.00,UPI
2026-09-01,NEFT HOUSE RENT 9003,12000.00,NetBanking
2026-09-01,POS SWIGGY 4456,488.00,Credit Card
2026-09-02,POS AMAZON.COM*8973,3460.00,UPI
2026-09-02,POS UBER*5349,109.00,UPI
2026-09-04,AUTOPAY NETFLIX*7712,149.00,UPI AutoPay
2026-09-06,UPI/BLINKIT*2891,426.00,UPI
2026-09-06,UPI-ZOMATO.COM 4470,676.00,UPI
2026-09-07,POS UBER.COM 8149,150.00,Credit Card
2026-09-08,UPI-AIRTEL BROADBAND*209,799.00,UPI AutoPay
2026-09-09,SWIGGY*8517,487.00,UPI
2026-09-10,UPI/AMAZON*9883,1026.00,UPI
2026-09-10,BESCOM ELECTRICITY*118,1940.00,UPI
2026-09-12,SPOTIFY.COM*5520,119.00,Credit Card
2026-09-14,UPI-APOLLO PHARMACY*3301,465.00,UPI
2026-09-14,UPI-ZOMATO.COM 8177,395.00,Debit Card
2026-09-15,UPI-BLINKIT*6617,279.00,UPI
2026-09-15,UPI/ZOMATO #2049,652.00,UPI
2026-09-17,ZYLOSYNC APP.COM*4490,99.00,Debit Card
2026-09-19,UPI-BLINKIT 2512,390.00,UPI
2026-09-24,POS UBER*5173,356.00,UPI
2026-10-01,UPI-HOUSE RENT*1004,12000.00,NetBanking
2026-10-05,NETFLIX.COM*3304,149.00,UPI AutoPay
2026-10-08,AIRTEL BROADBAND #512,799.00,UPI AutoPay
2026-10-10,BBPS BESCOM ELECTRICITY 604,1530.00,UPI
2026-10-10,UPI/BLINKIT*6464,553.00,UPI
2026-10-12,AUTOPAY SPOTIFY*6190,119.00,Credit Card
2026-10-14,UPI/UBER #6967,457.00,Credit Card
2026-10-17,UPI/AMAZON 8811,3312.00,UPI
2026-10-17,UPI-SWIGGY 8019,436.00,UPI
2026-10-18,AUTOPAY ZYLOSYNC APP 1182,99.00,Debit Card
2026-10-20,ZOMATO*1117,211.00,UPI
2026-10-22,UPI/AMAZON*4044,2424.00,Credit Card
2026-10-23,AMAZON*7615,2686.00,Credit Card
2026-10-25,UPI/ZOMATO*6413,250.00,UPI
2026-10-26,BLINKIT 8007,388.00,UPI
2026-10-27,AMAZON #2343,2582.00,Credit Card
2026-10-27,BOOKMYSHOW.COM*19204,640.00,UPI
2026-11-01,NEFT HOUSE RENT 1105,12000.00,NetBanking
2026-11-05,POS NETFLIX*5120,149.00,UPI AutoPay
2026-11-06,UPI-ZOMATO.COM 4510,716.00,UPI
2026-11-07,UPI/ZOMATO.COM*7669,325.00,Debit Card
2026-11-08,BBPS AIRTEL BROADBAND*834,799.00,UPI AutoPay
2026-11-10,UPI/BESCOM ELECTRICITY*775,1310.00,UPI
2026-11-12,SPOTIFY #4412,179.00,Credit Card
2026-11-15,POS AMAZON*6147,2941.00,UPI
2026-11-17,UPI-SWIGGY #9348,573.00,Credit Card
2026-11-18,ZYLOSYNC APP #6603,299.00,Debit Card
2026-11-22,UPI/BLINKIT*9938,129.00,UPI
2026-11-29,POS CROMA*5501,4299.00,Credit Card
2026-11-29,UPI/SWIGGY 3621,258.00,UPI
2026-12-01,UPI/HOUSE RENT*1206,12000.00,NetBanking
2026-12-03,ZOMATO.COM #6804,286.00,UPI
2026-12-04,FOCUSCRAFT PRO*1102,2.00,UPI AutoPay
2026-12-05,NETFLIX.COM*6049,149.00,UPI AutoPay
2026-12-07,UPI-BLINKIT #1685,498.00,UPI
2026-12-08,UPI/AIRTEL BROADBAND 918,799.00,UPI AutoPay
2026-12-08,ZOMATO*2612,610.00,Debit Card
2026-12-10,BESCOM ELECTRICITY #209,1495.00,UPI
2026-12-11,UPI/FOCUSCRAFT PRO*8874,499.00,UPI AutoPay
2026-12-11,SWIGGY 8668,597.00,UPI
2026-12-11,UPI/ZOMATO*4139,602.00,Debit Card
2026-12-12,SPOTIFY.COM*9031,179.00,Credit Card
2026-12-13,UPI-BLINKIT 5088,493.00,UPI
2026-12-18,POS ZYLOSYNC APP*9241,299.00,Debit Card
2026-12-19,BLINKIT*3532,225.00,UPI
2026-12-19,UBER.COM 3041,130.00,Credit Card
2026-12-21,UPI/SWIGGY*6573,422.00,UPI
2026-12-27,UBER.COM #6344,248.00,Credit Card
`;

// ---------------------------------------------------------------------------
// Exact integer paise, date, and percentage utilities
// ---------------------------------------------------------------------------

export function formatPaise(amountPaise: number): string {
  const intVal = Math.trunc(amountPaise);
  const sign = intVal < 0 ? "-" : "";
  const abs = Math.abs(intVal);
  const rupees = Math.floor(abs / 100);
  const rem = abs % 100;
  return `${sign}${rupees}.${String(rem).padStart(2, "0")}`;
}

export function parseStrictIsoDate(raw: string): string {
  const cleaned = raw.trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(cleaned);
  if (!match) {
    throw new Error(`Invalid date '${raw}': expected strict YYYY-MM-DD format.`);
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const dt = new Date(Date.UTC(year, month - 1, day));
  if (
    dt.getUTCFullYear() !== year ||
    dt.getUTCMonth() !== month - 1 ||
    dt.getUTCDate() !== day
  ) {
    throw new Error(`Invalid calendar date '${raw}'.`);
  }
  return cleaned;
}

export function parseRupeesToPaise(raw: string): number {
  const cleaned = raw.trim();
  if (!cleaned) {
    throw new Error("Amount must not be empty.");
  }
  if (cleaned.includes("_")) {
    throw new Error(`Invalid amount '${raw}': underscores are not allowed.`);
  }
  if (!/^\d+(?:\.\d+)?$/.test(cleaned)) {
    throw new Error(
      `Invalid amount '${raw}': must be a positive plain decimal (no currency symbol or commas).`
    );
  }
  const [wholePart, fracPart = ""] = cleaned.split(".");
  if (fracPart.length > 2) {
    throw new Error(`Invalid amount '${raw}': at most 2 decimal places are allowed.`);
  }
  const paddedFrac = fracPart.padEnd(2, "0");
  const normalizedWhole = wholePart.replace(/^0+/, "") || "0";
  if (normalizedWhole.length > 15) {
    throw new Error(`Invalid amount '${raw}': exceeds maximum supported transaction amount.`);
  }
  const paise = Number(normalizedWhole) * 100 + Number(paddedFrac);
  if (!Number.isSafeInteger(paise) || paise <= 0) {
    throw new Error(`Invalid amount '${raw}': amount must be positive.`);
  }
  if (paise > MAX_AMOUNT_PAISE) {
    throw new Error(`Invalid amount '${raw}': exceeds maximum supported transaction amount.`);
  }
  return paise;
}

function isoToDayNumber(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return Math.floor(Date.UTC(y, m - 1, d) / 86_400_000);
}

function addDaysIso(iso: string, days: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

function intMedian(values: number[]): number {
  const ordered = [...values].sort((a, b) => a - b);
  const n = ordered.length;
  const mid = Math.floor(n / 2);
  if (n % 2 === 1) return ordered[mid];
  return Math.floor((ordered[mid - 1] + ordered[mid] + 1) / 2);
}

function computeExactPct(diffPaise: number, baselinePaise: number): {
  pctStr: string;
  pctBps: number;
} {
  if (baselinePaise <= 0) return { pctStr: "0.00%", pctBps: 0 };
  const sign = diffPaise < 0 ? -1 : 1;
  const absDiff = Math.abs(diffPaise);
  const bpsAbs = Math.floor((absDiff * 10000 + Math.floor(baselinePaise / 2)) / baselinePaise);
  const pctBps = sign * bpsAbs;
  const whole = Math.floor(bpsAbs / 100);
  const frac = String(bpsAbs % 100).padStart(2, "0");
  const signStr = pctBps < 0 ? "-" : "";
  return { pctStr: `${signStr}${whole}.${frac}%`, pctBps };
}

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// ---------------------------------------------------------------------------
// Merchant normalization (mirrors backend/engine/normalize.py)
// ---------------------------------------------------------------------------

export function normalizeMerchant(rawMerchant: string): string {
  if (!rawMerchant) return "";
  let text = rawMerchant.trim().toLowerCase();
  if (!text) return "";

  // Repeatedly strip known bank/UPI prefixes
  let stripped = true;
  while (stripped) {
    stripped = false;
    for (const prefix of STRIP_PREFIXES) {
      const low = prefix.toLowerCase();
      if (text.startsWith(low)) {
        text = text.slice(low.length).trim();
        stripped = true;
      }
    }
  }

  // Strip trailing *reference or #reference tokens
  text = text.replace(/[*#][a-z0-9_-]+$/gi, "").trim();

  // Strip known domain endings
  for (const dom of STRIP_DOMAINS) {
    const re = new RegExp(`${escapeRegExp(dom)}(?=\\b|\\s|$)`, "gi");
    text = text.replace(re, "").trim();
  }

  // Strip trailing numeric reference tokens (e.g. " 7001", " 992")
  text = text.replace(/(?:\s+|[*-])\d{2,}$/g, "").trim();

  // Normalize punctuation & whitespace
  text = text.replace(/[_/]+/g, " ");
  text = text.replace(/\s+/g, " ").trim();
  return text;
}

// ---------------------------------------------------------------------------
// Strict CSV parser & validator (mirrors backend/services/csv_validation.py)
// ---------------------------------------------------------------------------

function parseCsvRows(csvText: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let inQuotes = false;

  for (let i = 0; i < csvText.length; i += 1) {
    const ch = csvText[i];
    if (inQuotes) {
      if (ch === '"') {
        if (csvText[i + 1] === '"') {
          cell += '"';
          i += 1;
        } else {
          inQuotes = false;
        }
      } else {
        cell += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(cell);
      cell = "";
    } else if (ch === "\r" || ch === "\n") {
      if (ch === "\r" && csvText[i + 1] === "\n") i += 1;
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += ch;
    }
  }

  if (inQuotes) {
    throw new LocalCsvValidationError([
      { row: rows.length + 1, field: "file", reason: "Malformed CSV format: unclosed quote." },
    ]);
  }
  if (cell.length > 0 || row.length > 0) {
    row.push(cell);
    rows.push(row);
  }
  return rows;
}

export function validateUploadCsvText(csvText: string): {
  rows: Array<{ txn_date: string; merchant: string; amount_paise: number; payment_type: string }>;
  dateColumn: string;
} {
  if (typeof csvText !== "string") {
    throw new LocalCsvValidationError([{ row: 1, field: "file", reason: "CSV input is empty." }]);
  }
  if (csvText.includes("\0")) {
    throw new LocalCsvValidationError([
      { row: 1, field: "file", reason: "File contains binary NUL bytes and is not a valid text CSV." },
    ]);
  }
  const cleanText = csvText.startsWith("\uFEFF") ? csvText.slice(1) : csvText;
  if (!cleanText.trim()) {
    throw new LocalCsvValidationError([{ row: 1, field: "file", reason: "CSV input is empty." }]);
  }

  const parsed = parseCsvRows(cleanText);
  // Drop trailing purely empty line caused by final newline
  while (parsed.length > 0 && parsed[parsed.length - 1].length === 1 && parsed[parsed.length - 1][0] === "") {
    parsed.pop();
  }
  if (parsed.length === 0) {
    throw new LocalCsvValidationError([
      { row: 1, field: "header", reason: "CSV is missing a header row." },
    ]);
  }

  const headers = parsed[0].map((c) => c.trim());
  const headerErrors: CsvFieldError[] = [];
  if (headers.some((h) => h === "")) {
    headerErrors.push({
      row: 1,
      field: "header",
      reason: "CSV header contains an empty column name.",
    });
  }

  const seenCols = new Set<string>();
  const duplicates = new Set<string>();
  for (const h of headers) {
    if (!h) continue;
    if (seenCols.has(h)) duplicates.add(h);
    seenCols.add(h);
  }
  for (const dup of duplicates) {
    headerErrors.push({ row: 1, field: dup, reason: `Duplicate CSV column '${dup}'.` });
  }

  const dateCandidates = ["date", "txn_date"].filter((c) => seenCols.has(c));
  let dateColumn = "";
  if (dateCandidates.length === 0) {
    headerErrors.push({
      row: 1,
      field: "date",
      reason: "Missing required date column: expected 'date' or 'txn_date'.",
    });
  } else if (dateCandidates.length > 1) {
    headerErrors.push({
      row: 1,
      field: "date",
      reason: "Conflicting date columns: provide either 'date' or 'txn_date', not both.",
    });
  } else {
    dateColumn = dateCandidates[0];
  }

  for (const col of ["merchant", "amount", "payment_type"]) {
    if (!seenCols.has(col)) {
      headerErrors.push({ row: 1, field: col, reason: `Missing required column '${col}'.` });
    }
  }
  if (headerErrors.length > 0) {
    throw new LocalCsvValidationError(headerErrors);
  }

  const idxDate = headers.indexOf(dateColumn);
  const idxMerchant = headers.indexOf("merchant");
  const idxAmount = headers.indexOf("amount");
  const idxPayment = headers.indexOf("payment_type");

  const validRows: Array<{
    txn_date: string;
    merchant: string;
    amount_paise: number;
    payment_type: string;
  }> = [];
  const rowErrors: CsvFieldError[] = [];

  for (let i = 1; i < parsed.length; i += 1) {
    const lineNum = i + 1;
    const cols = parsed[i];
    if (cols.length !== headers.length) {
      rowErrors.push({ row: lineNum, field: "row", reason: "Malformed row column count." });
      continue;
    }

    let hasErr = false;
    let txnDate = "";
    try {
      txnDate = parseStrictIsoDate(cols[idxDate]);
    } catch (err) {
      rowErrors.push({
        row: lineNum,
        field: dateColumn,
        reason: err instanceof Error ? err.message : "Invalid date.",
      });
      hasErr = true;
    }

    const merchant = cols[idxMerchant].trim();
    if (!merchant) {
      rowErrors.push({ row: lineNum, field: "merchant", reason: "Merchant must not be empty." });
      hasErr = true;
    }

    let amountPaise = 0;
    try {
      amountPaise = parseRupeesToPaise(cols[idxAmount]);
    } catch (err) {
      rowErrors.push({
        row: lineNum,
        field: "amount",
        reason: err instanceof Error ? err.message : "Invalid amount.",
      });
      hasErr = true;
    }

    const paymentType = cols[idxPayment].trim();
    if (!paymentType) {
      rowErrors.push({
        row: lineNum,
        field: "payment_type",
        reason: "Payment type must not be empty.",
      });
      hasErr = true;
    }

    if (!hasErr) {
      validRows.push({
        txn_date: txnDate,
        merchant,
        amount_paise: amountPaise,
        payment_type: paymentType,
      });
    }
  }

  if (rowErrors.length > 0) {
    throw new LocalCsvValidationError(rowErrors);
  }
  if (validRows.length === 0) {
    throw new LocalCsvValidationError([
      { row: 2, field: "file", reason: "CSV file contains no transaction rows." },
    ]);
  }

  return { rows: validRows, dateColumn };
}

// ---------------------------------------------------------------------------
// Rule Engine (essentials -> trial_trap -> suspicious -> price_hike -> recurrence)
// ---------------------------------------------------------------------------

interface GapRegularity {
  hasRegularGaps: boolean;
  cadence: "weekly" | "monthly" | "yearly" | null;
  medianGapDays: number | null;
}

function checkGapRegularity(sortedDates: string[]): GapRegularity {
  const gaps: number[] = [];
  for (let i = 1; i < sortedDates.length; i += 1) {
    gaps.push(isoToDayNumber(sortedDates[i]) - isoToDayNumber(sortedDates[i - 1]));
  }
  if (gaps.length === 0) {
    return { hasRegularGaps: false, cadence: null, medianGapDays: null };
  }

  let best: {
    matchCount: number;
    negDist: number;
    cadence: "weekly" | "monthly" | "yearly";
    matching: number[];
  } | null = null;

  for (const [name, spec] of Object.entries(RECURRENCE_CFG.cycles) as Array<
    ["weekly" | "monthly" | "yearly", { targetDays: number; toleranceDays: number }]
  >) {
    const lo = spec.targetDays - spec.toleranceDays;
    const hi = spec.targetDays + spec.toleranceDays;
    const matching = gaps.filter((g) => g >= lo && g <= hi);
    if (matching.length * 100 >= gaps.length * RECURRENCE_CFG.minMatchingGapPct) {
      const dist = matching.reduce((acc, g) => acc + Math.abs(g - spec.targetDays), 0);
      const cand = { matchCount: matching.length, negDist: -dist, cadence: name, matching };
      if (
        !best ||
        cand.matchCount > best.matchCount ||
        (cand.matchCount === best.matchCount && cand.negDist > best.negDist)
      ) {
        best = cand;
      }
    }
  }

  if (!best) {
    return { hasRegularGaps: false, cadence: null, medianGapDays: intMedian(gaps) };
  }
  return {
    hasRegularGaps: true,
    cadence: best.cadence,
    medianGapDays: intMedian(best.matching),
  };
}

function checkEssential(
  merchantKey: string,
  amounts: number[],
  userWhitelistKeys: Set<string>
): { isEssential: boolean; reason: string } {
  let matchedBy: string | null = null;
  if (userWhitelistKeys.has(merchantKey)) {
    matchedBy = `Whitelisted by user ('${merchantKey}')`;
  } else {
    for (const kw of ESSENTIAL_KEYWORDS) {
      const re = new RegExp(`\\b${escapeRegExp(kw)}\\b`, "i");
      if (re.test(merchantKey)) {
        matchedBy = `Essential bill (matched keyword '${kw}')`;
        break;
      }
    }
  }
  if (!matchedBy) return { isEssential: false, reason: "" };

  let detail = `${matchedBy} — not flagged as a subscription trap.`;
  if (amounts.length >= 2) {
    const earlierMedian = intMedian(amounts.slice(0, -1));
    const latest = amounts[amounts.length - 1];
    const diff = latest - earlierMedian;
    if (diff !== 0) {
      const { pctStr } = computeExactPct(diff, earlierMedian);
      const absDiff = Math.abs(diff);
      if (absDiff * 100 <= earlierMedian * ESSENTIAL_SMALL_CHANGE_TOLERANCE_PCT) {
        detail += ` Normal amount variation (${pctStr}) is within the ${ESSENTIAL_SMALL_CHANGE_TOLERANCE_PCT}% essentials tolerance and not flagged.`;
      } else {
        detail += ` Noticeable bill change (${pctStr}, Rs ${formatPaise(earlierMedian)} to Rs ${formatPaise(latest)}) noted for review, but kept protected as essential.`;
      }
    }
  }
  return { isEssential: true, reason: detail };
}

function detectTrialTrap(sortedTxs: TransactionRecord[]): {
  isTrap: boolean;
  reason: string;
  previousPaise: number | null;
  nextExpectedDate: string | null;
} {
  const count = sortedTxs.length;
  if (
    count < TRIAL_TRAP_CFG.minOccurrences ||
    count > TRIAL_TRAP_CFG.maxNewMerchantCharges
  ) {
    return { isTrap: false, reason: "", previousPaise: null, nextExpectedDate: null };
  }

  const first = sortedTxs[0];
  const second = sortedTxs[1];
  const gapDays = isoToDayNumber(second.txn_date) - isoToDayNumber(first.txn_date);
  const isTinyFirst = first.amount_paise <= TRIAL_TRAP_CFG.maxInitialAmountPaise;
  const isInWindow =
    gapDays >= TRIAL_TRAP_CFG.minTrialDays && gapDays <= TRIAL_TRAP_CFG.maxTrialDays;
  const isLargeJump =
    second.amount_paise >= first.amount_paise * TRIAL_TRAP_CFG.minJumpMultiplier &&
    second.amount_paise >= TRIAL_TRAP_CFG.minConvertedAmountPaise;

  if (isTinyFirst && isInWindow && isLargeJump) {
    const latestDate = sortedTxs[count - 1].txn_date;
    return {
      isTrap: true,
      previousPaise: first.amount_paise,
      nextExpectedDate: addDaysIso(latestDate, TRIAL_TRAP_CFG.assumedRenewalDays),
      reason: `Possible free-trial trap: new merchant charged a tiny Rs ${formatPaise(
        first.amount_paise
      )} on ${first.txn_date}, followed ${gapDays} days later by Rs ${formatPaise(
        second.amount_paise
      )} on ${second.txn_date}.`,
    };
  }
  return { isTrap: false, reason: "", previousPaise: null, nextExpectedDate: null };
}

interface MerchantClassification {
  merchantKey: string;
  merchant: string;
  label: CanonicalLabel;
  reason: string;
  previousAmountPaise: number | null;
  latestAmountPaise: number;
  frequencyDays: number | null;
  lastPaidDate: string;
  nextExpectedDate: string | null;
}

function classifyMerchant(
  merchantKey: string,
  txs: TransactionRecord[],
  userWhitelistKeys: Set<string>
): MerchantClassification {
  const ordered = [...txs].sort((a, b) =>
    a.txn_date !== b.txn_date ? a.txn_date.localeCompare(b.txn_date) : a.id - b.id
  );
  const dates = ordered.map((t) => t.txn_date);
  const amounts = ordered.map((t) => t.amount_paise);
  const count = ordered.length;
  const latest = ordered[count - 1];
  const displayName = latest.merchant;
  const gapInfo = count >= 2 ? checkGapRegularity(dates) : { hasRegularGaps: false, cadence: null, medianGapDays: null };
  const freqDays = gapInfo.hasRegularGaps && gapInfo.medianGapDays !== null ? gapInfo.medianGapDays : null;
  const projectedNext =
    freqDays !== null ? addDaysIso(latest.txn_date, freqDays) : null;

  // 1. Essential protection takes highest precedence
  const ess = checkEssential(merchantKey, amounts, userWhitelistKeys);
  if (ess.isEssential) {
    return {
      merchantKey,
      merchant: displayName,
      label: "essential",
      reason: ess.reason,
      previousAmountPaise: count >= 2 ? amounts[count - 2] : null,
      latestAmountPaise: latest.amount_paise,
      frequencyDays: freqDays,
      lastPaidDate: latest.txn_date,
      nextExpectedDate: projectedNext,
    };
  }

  // 2. Free-trial trap
  const trap = detectTrialTrap(ordered);
  if (trap.isTrap) {
    return {
      merchantKey,
      merchant: displayName,
      label: "trial_trap",
      reason: trap.reason,
      previousAmountPaise: trap.previousPaise,
      latestAmountPaise: latest.amount_paise,
      frequencyDays: freqDays,
      lastPaidDate: latest.txn_date,
      nextExpectedDate: trap.nextExpectedDate,
    };
  }

  // Minimum occurrences check for recurring / jump rules
  if (count < RECURRENCE_CFG.minOccurrences) {
    return {
      merchantKey,
      merchant: displayName,
      label: "not_enough_data",
      reason: `Not enough data: only ${count} charge(s) found (need at least ${RECURRENCE_CFG.minOccurrences} to confirm recurrence).`,
      previousAmountPaise: count >= 2 ? amounts[count - 2] : null,
      latestAmountPaise: latest.amount_paise,
      frequencyDays: null,
      lastPaidDate: latest.txn_date,
      nextExpectedDate: null,
    };
  }

  const earlierMedian = intMedian(amounts.slice(0, -1));
  const diffPaise = latest.amount_paise - earlierMedian;
  const { pctStr } = computeExactPct(diffPaise, earlierMedian);

  // 3. Suspicious unknown-merchant jump
  if (
    !SUSPICIOUS_CFG.knownMerchants.has(merchantKey) &&
    gapInfo.hasRegularGaps &&
    diffPaise > 0 &&
    diffPaise * 100 > earlierMedian * SUSPICIOUS_CFG.minIncreasePct &&
    diffPaise >= SUSPICIOUS_CFG.minIncreasePaise
  ) {
    return {
      merchantKey,
      merchant: displayName,
      label: "suspicious",
      reason: `Suspicious sharp unexplained jump from unknown merchant: latest charge Rs ${formatPaise(
        latest.amount_paise
      )} is ${pctStr} (+Rs ${formatPaise(diffPaise)}) above the earlier median of Rs ${formatPaise(
        earlierMedian
      )}.`,
      previousAmountPaise: earlierMedian,
      latestAmountPaise: latest.amount_paise,
      frequencyDays: freqDays,
      lastPaidDate: latest.txn_date,
      nextExpectedDate: projectedNext,
    };
  }

  // 4. Recurring price hike
  if (
    (!PRICE_HIKE_CFG.requireRegularGaps || gapInfo.hasRegularGaps) &&
    diffPaise > 0 &&
    diffPaise * 100 > earlierMedian * PRICE_HIKE_CFG.minIncreasePct &&
    diffPaise >= PRICE_HIKE_CFG.minIncreasePaise
  ) {
    return {
      merchantKey,
      merchant: displayName,
      label: "price_hike",
      reason: `Price hike detected: latest charge Rs ${formatPaise(
        latest.amount_paise
      )} is ${pctStr} (+Rs ${formatPaise(diffPaise)}) above the earlier median of Rs ${formatPaise(
        earlierMedian
      )}.`,
      previousAmountPaise: earlierMedian,
      latestAmountPaise: latest.amount_paise,
      frequencyDays: freqDays,
      lastPaidDate: latest.txn_date,
      nextExpectedDate: projectedNext,
    };
  }

  // 5. Steady recurring subscription
  const allMedian = intMedian(amounts);
  const amountsConsistent = amounts.every(
    (a) => Math.abs(a - allMedian) * 100 <= allMedian * RECURRENCE_CFG.amountTolerancePct
  );
  if (gapInfo.hasRegularGaps && amountsConsistent && gapInfo.cadence && freqDays !== null) {
    return {
      merchantKey,
      merchant: displayName,
      label: "subscription",
      reason: `${count} ${gapInfo.cadence} charges about every ${freqDays} days for ~Rs ${formatPaise(
        allMedian
      )}.`,
      previousAmountPaise: amounts[count - 2],
      latestAmountPaise: latest.amount_paise,
      frequencyDays: freqDays,
      lastPaidDate: latest.txn_date,
      nextExpectedDate: projectedNext,
    };
  }

  return {
    merchantKey,
    merchant: displayName,
    label: "not_subscription",
    reason: `Irregular date gaps and varying amounts (Rs ${formatPaise(
      Math.min(...amounts)
    )}-${formatPaise(Math.max(...amounts))}) across ${count} charges — not a subscription.`,
    previousAmountPaise: amounts[count - 2],
    latestAmountPaise: latest.amount_paise,
    frequencyDays: null,
    lastPaidDate: latest.txn_date,
    nextExpectedDate: null,
  };
}

export function computeFirewallMetrics(
  subscriptions: SubscriptionRecord[],
  latestDataDate: string | null
): FirewallMetrics {
  const upcoming30DayCount = latestDataDate
    ? subscriptions.filter((s) => {
        if (!s.next_expected_date) return false;
        const diff = isoToDayNumber(s.next_expected_date) - isoToDayNumber(latestDataDate);
        return diff >= 0 && diff <= 30;
      }).length
    : 0;

  const recurring = subscriptions.filter((s) => s.status !== "essential");
  const monthlyDiscretionaryPaise = recurring
    .filter((s) => !s.frequency_days || s.frequency_days <= 45)
    .reduce((acc, s) => acc + s.current_amount_paise, 0);
  const yearlyDiscretionaryPaise = recurring
    .filter((s) => s.frequency_days !== null && s.frequency_days >= 350)
    .reduce((acc, s) => acc + s.current_amount_paise, 0);

  return {
    upcoming30DayCount,
    monthlyDiscretionaryPaise,
    yearlyDiscretionaryPaise,
    estimatedAnnualizedPaise: monthlyDiscretionaryPaise * 12 + yearlyDiscretionaryPaise,
  };
}

// ---------------------------------------------------------------------------
// localStorage state store (mirrors backend/services/storage.py & analysis.py)
// ---------------------------------------------------------------------------

interface LocalStoreState {
  version: number;
  nextTxId: number;
  nextSubId: number;
  nextAlertId: number;
  nextWhitelistId: number;
  transactions: Omit<TransactionRecord, "classification">[];
  subscriptions: SubscriptionRecord[];
  alerts: AlertRecord[];
  whitelist: WhitelistRecord[];
  lastAnalysis: AnalysisSummary | null;
}

let memoryFallbackStore: LocalStoreState | null = null;

function nowIso(): string {
  return new Date().toISOString();
}

function createEmptyStore(): LocalStoreState {
  return {
    version: 1,
    nextTxId: 1,
    nextSubId: 1,
    nextAlertId: 1,
    nextWhitelistId: 1,
    transactions: [],
    subscriptions: [],
    alerts: [],
    whitelist: [],
    lastAnalysis: null,
  };
}

function saveStore(state: LocalStoreState): void {
  memoryFallbackStore = state;
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    }
  } catch {
    // Ignore private-browsing quota errors; memoryFallbackStore stays active
  }
}

function seedDemoStore(): LocalStoreState {
  const state = createEmptyStore();
  insertValidatedRowsIntoStore(state, validateUploadCsvText(SAMPLE_CLEAN_CSV).rows);
  upsertWhitelistInStore(state, "House Rent", "Rent");
  upsertWhitelistInStore(state, "Airtel Broadband", "Wi-Fi & Broadband");
  runDetectionOnStore(state);
  saveStore(state);
  return state;
}

function loadStore(): LocalStoreState {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as LocalStoreState;
        if (parsed && parsed.version === 1 && Array.isArray(parsed.transactions)) {
          memoryFallbackStore = parsed;
          return parsed;
        }
      }
    }
  } catch {
    // Fall through to memory/seed
  }
  if (memoryFallbackStore) return memoryFallbackStore;
  return seedDemoStore();
}

function insertValidatedRowsIntoStore(
  state: LocalStoreState,
  rows: Array<{ txn_date: string; merchant: string; amount_paise: number; payment_type: string }>
): { rows_inserted: number; rows_skipped: number } {
  const existingKeys = new Set(
    state.transactions.map(
      (t) => `${t.txn_date}|${t.merchant_key}|${t.amount_paise}|${t.payment_type}|${t.occurrence_index}`
    )
  );
  const batchCounts = new Map<string, number>();
  let inserted = 0;
  let skipped = 0;
  const ts = nowIso();

  for (const row of rows) {
    const merchantKey = normalizeMerchant(row.merchant) || row.merchant.trim().toLowerCase();
    const baseKey = `${row.txn_date}|${merchantKey}|${row.amount_paise}|${row.payment_type}`;
    const occ = (batchCounts.get(baseKey) || 0) + 1;
    batchCounts.set(baseKey, occ);
    const dedupKey = `${baseKey}|${occ}`;

    if (existingKeys.has(dedupKey)) {
      skipped += 1;
      continue;
    }

    existingKeys.add(dedupKey);
    state.transactions.push({
      id: state.nextTxId++,
      txn_date: row.txn_date,
      merchant: row.merchant,
      merchant_key: merchantKey,
      amount_paise: row.amount_paise,
      amount_rupees: formatPaise(row.amount_paise),
      payment_type: row.payment_type,
      occurrence_index: occ,
      created_at: ts,
    });
    inserted += 1;
  }

  return { rows_inserted: inserted, rows_skipped: skipped };
}

function upsertWhitelistInStore(
  state: LocalStoreState,
  merchant: string,
  category: string | null
): WhitelistRecord {
  const cleaned = merchant.trim();
  if (!cleaned) {
    throw new Error("Field 'merchant' must be a non-empty string.");
  }
  const cleanedCat = category && category.trim() ? category.trim() : null;
  const merchantKey = normalizeMerchant(cleaned) || cleaned.toLowerCase();
  const ts = nowIso();

  const existing = state.whitelist.find((w) => w.merchant_key === merchantKey);
  if (existing) {
    existing.merchant = cleaned;
    existing.category = cleanedCat;
    existing.added_at = ts;
    return { ...existing };
  }

  const record: WhitelistRecord = {
    id: state.nextWhitelistId++,
    merchant_key: merchantKey,
    merchant: cleaned,
    category: cleanedCat,
    added_at: ts,
  };
  state.whitelist.push(record);
  return { ...record };
}

function runDetectionOnStore(state: LocalStoreState): AnalysisSummary {
  const grouped = new Map<string, TransactionRecord[]>();
  for (const tx of state.transactions) {
    const list = grouped.get(tx.merchant_key) || [];
    list.push({ ...tx, classification: "regular" });
    grouped.set(tx.merchant_key, list);
  }

  const wlKeys = new Set(state.whitelist.map((w) => w.merchant_key));
  const counts: Record<CanonicalLabel, number> = {
    essential: 0,
    trial_trap: 0,
    suspicious: 0,
    price_hike: 0,
    subscription: 0,
    not_enough_data: 0,
    not_subscription: 0,
  };

  const prevSubsByKey = new Map(state.subscriptions.map((s) => [s.merchant_key, s]));
  const prevAlertsByPair = new Map(
    state.alerts.map((a) => [`${a.merchant_key}|${a.alert_type}`, a])
  );

  const nextSubs: SubscriptionRecord[] = [];
  const nextAlerts: AlertRecord[] = [];
  let alertsCreated = 0;
  const ts = nowIso();

  const sortedKeys = Array.from(grouped.keys()).sort();
  for (const key of sortedKeys) {
    const txs = grouped.get(key)!;
    const res = classifyMerchant(key, txs, wlKeys);
    counts[res.label] += 1;

    if (PERSISTED_SUB_STATUSES.has(res.label)) {
      const existingSub = prevSubsByKey.get(key);
      nextSubs.push({
        id: existingSub ? existingSub.id : state.nextSubId++,
        merchant_key: key,
        merchant: res.merchant,
        previous_amount_paise: res.previousAmountPaise,
        current_amount_paise: res.latestAmountPaise,
        previous_amount_rupees:
          res.previousAmountPaise !== null ? formatPaise(res.previousAmountPaise) : null,
        current_amount_rupees: formatPaise(res.latestAmountPaise),
        frequency_days: res.frequencyDays,
        last_paid_date: res.lastPaidDate,
        next_expected_date: res.nextExpectedDate,
        status: res.label,
        notes: res.reason,
        updated_at: ts,
      });
    }

    if (ALERT_STATUSES.has(res.label)) {
      const alertType = res.label as AlertRecord["alert_type"];
      const pair = `${key}|${alertType}`;
      const existingAlert = prevAlertsByPair.get(pair);
      if (!existingAlert) {
        alertsCreated += 1;
        nextAlerts.push({
          id: state.nextAlertId++,
          merchant_key: key,
          merchant: res.merchant,
          alert_type: alertType,
          message: res.reason,
          is_read: false,
          created_at: ts,
        });
      } else {
        nextAlerts.push({
          ...existingAlert,
          merchant: res.merchant,
          message: res.reason,
          is_read: existingAlert.message !== res.reason ? false : existingAlert.is_read,
        });
      }
    }
  }

  nextSubs.sort((a, b) => a.merchant.localeCompare(b.merchant) || a.id - b.id);
  nextAlerts.sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);

  state.subscriptions = nextSubs;
  state.alerts = nextAlerts;

  const summary: AnalysisSummary = {
    analyzed_at: ts,
    transactions_analyzed: state.transactions.length,
    merchants_analyzed: grouped.size,
    subscriptions_saved: nextSubs.length,
    counts_by_status: counts,
    alerts_created: alertsCreated,
    alerts_active: nextAlerts.length,
  };
  state.lastAnalysis = summary;
  return summary;
}

// ---------------------------------------------------------------------------
// Public Local Browser Mode API (1:1 contract with Flask endpoints)
// ---------------------------------------------------------------------------

export function localCheckHealth(): { status: string; service: string; mode: "local" } {
  loadStore(); // Ensures demo data is preloaded on first visit
  return { status: "ok", service: "subguard-browser", mode: "local" };
}

export async function localUploadTransactionsCsv(file: File): Promise<UploadResponse> {
  const csvText = await file.text();
  const { rows, dateColumn } = validateUploadCsvText(csvText);
  const state = loadStore();
  const { rows_inserted, rows_skipped } = insertValidatedRowsIntoStore(state, rows);
  saveStore(state);

  const duplicate_upload = rows_inserted === 0 && rows_skipped > 0;
  const status = duplicate_upload ? 200 : 201;
  const message = duplicate_upload
    ? `No new transactions imported; skipped ${rows_skipped} duplicate row(s).`
    : rows_skipped === 0
    ? `Uploaded ${rows_inserted} transactions.`
    : `Uploaded ${rows_inserted} transactions (${rows_skipped} duplicate row(s) skipped).`;

  return {
    status,
    message,
    rows_inserted,
    rows_skipped,
    duplicate_upload,
    date_column: dateColumn,
    policy: "all_or_nothing",
  };
}

export function localRunAnalysis(): AnalysisSummary {
  const state = loadStore();
  const summary = runDetectionOnStore(state);
  saveStore(state);
  return summary;
}

export function localFetchSubscriptions(statusFilter = ""): SubscriptionRecord[] {
  const state = loadStore();
  const cleaned = statusFilter.trim();
  const list = cleaned
    ? state.subscriptions.filter((s) => s.status === cleaned)
    : state.subscriptions;
  return list.map((s) => ({ ...s }));
}

export function localFetchAlerts(unreadOnly = false): AlertRecord[] {
  const state = loadStore();
  const list = unreadOnly ? state.alerts.filter((a) => !a.is_read) : state.alerts;
  return list.map((a) => ({ ...a }));
}

export function localMarkAlertRead(alertId: number, isRead = true): AlertRecord {
  const state = loadStore();
  const found = state.alerts.find((a) => a.id === alertId);
  if (!found) {
    throw new Error("Alert not found.");
  }
  found.is_read = Boolean(isRead);
  saveStore(state);
  return { ...found };
}

export function localFetchWhitelist(): WhitelistRecord[] {
  const state = loadStore();
  return [...state.whitelist]
    .sort((a, b) => a.merchant.localeCompare(b.merchant) || a.id - b.id)
    .map((w) => ({ ...w }));
}

export function localUpsertWhitelist(merchant: string, category = ""): WhitelistRecord {
  const state = loadStore();
  const saved = upsertWhitelistInStore(state, merchant, category || null);
  saveStore(state);
  return saved;
}

export function localDeleteWhitelist(whitelistId: number): { deleted: WhitelistRecord } {
  const state = loadStore();
  const idx = state.whitelist.findIndex((w) => w.id === whitelistId);
  if (idx === -1) {
    throw new Error("Whitelist entry not found.");
  }
  const [deleted] = state.whitelist.splice(idx, 1);
  saveStore(state);
  return { deleted: { ...deleted } };
}

export function localFetchTransactions(params: {
  merchantKey?: string;
  status?: string;
  search?: string;
} = {}): TransactionRecord[] {
  const state = loadStore();
  const statusByKey = new Map(state.subscriptions.map((s) => [s.merchant_key, s.status]));

  let items: TransactionRecord[] = state.transactions.map((t) => ({
    ...t,
    classification: statusByKey.get(t.merchant_key) || "regular",
  }));

  if (params.merchantKey && params.merchantKey.trim()) {
    const mk = params.merchantKey.trim().toLowerCase();
    items = items.filter((t) => t.merchant_key === mk);
  }
  if (params.status && params.status.trim()) {
    const st = params.status.trim();
    if (st === "regular") {
      items = items.filter((t) => t.classification === "regular");
    } else {
      items = items.filter((t) => t.classification === st);
    }
  }
  if (params.search && params.search.trim()) {
    const q = params.search.trim().toLowerCase();
    items = items.filter(
      (t) =>
        t.merchant.toLowerCase().includes(q) ||
        t.payment_type.toLowerCase().includes(q) ||
        t.txn_date.toLowerCase().includes(q)
    );
  }

  return items.sort((a, b) =>
    b.txn_date !== a.txn_date ? b.txn_date.localeCompare(a.txn_date) : b.id - a.id
  );
}

export function localFetchSampleCsv(dataset = "clean"): {
  filename: string;
  dataset: string;
  csv_text: string;
} {
  const key = dataset.trim().toLowerCase();
  if (key === "messy") {
    return {
      filename: "transactions_messy.csv",
      dataset: "messy",
      csv_text: SAMPLE_MESSY_CSV,
    };
  }
  return {
    filename: "transactions_clean.csv",
    dataset: "clean",
    csv_text: SAMPLE_CLEAN_CSV,
  };
}

export function localResetDemoData(): AnalysisSummary {
  const state = seedDemoStore();
  return state.lastAnalysis!;
}
