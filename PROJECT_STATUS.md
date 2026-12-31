# Project Status — SubGuard (Recurring-Mandate & Subscription-Trap Firewall)

**Status Labels Used:** `Completed` | `Tested` | `Partially Implemented` | `Not Implemented` | `Known Limitation`

---

## 1. Current Project Status

**Overall Readiness:** `Tested` (Demonstration-ready local financial security application)

- Backend rule engine, SQLite integer-paise storage, thin Flask REST API, and React + Tailwind CSS + Chart.js dashboard are integrated and verified end-to-end.
- All **220** automated `pytest` tests pass (`100.0%`), `vite build` succeeds cleanly, synthetic dataset evaluation achieves `16/16` hits (`0` misses, `0` false flags) on both clean and messy datasets, and all 7 real application screenshots are captured with `0` browser console errors.

---

## 2. Completed Modules

| Module | Path | Status | Notes |
|---|---|---|---|
| Configuration & Thresholds | `config/settings.yaml` | `Completed` | Externalized recurrence windows, price-hike, trial-trap, suspicious-jump, and essential keywords |
| Synthetic Data & Evaluator | `scripts/generate_sample_data.py`, `scripts/evaluate.py` | `Tested` | Clean & messy 106-row datasets (`16/16` hits, `0` false flags on both) |
| Merchant Normalization | `backend/engine/normalize.py` | `Tested` | Strips bank/UPI prefixes, domains, reference numbers; case/whitespace normalization |
| Recurrence Detection | `backend/engine/recurrence.py` | `Tested` | Weekly (`7±2d`), monthly (`30±4d`), and annual (`365±10d`) cycle checks + `5%` integer tolerance |
| Price-Hike Detection | `backend/engine/price_hike.py` | `Tested` | Exact `Decimal` percentage increase vs earlier median |
| Trial-Trap Detection | `backend/engine/trial_trap.py` | `Tested` | Detects tiny debit (`<= ₹50`) followed `3–14d` later by `>= 5x` and `>= ₹100` |
| Essential Protection | `backend/engine/essentials.py` | `Tested` | Word-boundary keyword matching + user whitelist precedence + `40%` utility swing tolerance |
| Classification Pipeline | `backend/engine/pipeline.py` | `Tested` | Pure Python (zero Flask/DB imports) with canonical rule precedence |
| SQLite Storage & Schema | `backend/db.py`, `backend/services/storage.py` | `Tested` | Parameterized SQL, positive integer paise constraints, idempotent deduplication |
| CSV Validation Service | `backend/services/csv_validation.py` | `Tested` | All-or-nothing strict validation, SQLite overflow guard, binary NUL rejection |
| Thin Flask REST API | `backend/app.py`, `backend/routes/api.py`, `backend/services/analysis.py` | `Tested` | All REST routes verified + AST thin-route guard test (`/` and `/api` prefixes) |
| React Security Dashboard | `frontend/src/` | `Tested` | 8 sidebar pages, Chart.js analytics, sortable ledger, CSV mapper modal, detail modal, responsive mobile layout |
| CSV Column Mapping Persistence | `frontend/src/components/ImportCsvModal.jsx` | `Partially Implemented` | Maps required 4 fields to backend; optional `transaction_id` and `category` are previewed in UI only and not stored in SQLite |
| Bank / UPI Live Integration | — | `Not Implemented` | Out of scope for local CSV firewall prototype |
| Automatic Payment Blocking | — | `Not Implemented` | Advisory warnings only; no bank/mandate cancellation API |
| User Auth & Outbound Notifications | — | `Not Implemented` | Single-user local workspace; email/SMS/push alert delivery not built |

---

## 3. Tested CSV Scenarios (Step 5 QA)

Executed via `.venv\Scripts\python.exe -m pytest -v tests/test_csv_qa.py` (`18/18` passed):

| Category / Scenario | Result | Observed Behavior |
|---|---|---|
| **A. Clean CSV** (monthly, annual, essential, normal + `transactions_clean.csv`) | `Tested` | Imported cleanly; monthly (`~31d`) and annual (`365d`) subscriptions classified separately; essentials protected; irregular spending excluded |
| **B. Messy CSV** (extra spaces, empty optional columns, inconsistent case, `transactions_messy.csv`) | `Tested` | Trimmed whitespace, ignored blank optional cells, unified merchant case into single canonical keys, deduplicated re-uploads |
| **B. Messy CSV** (non-ISO dates `05/07/2026`, currency symbols `₹149`, `Rs 179`, commas) | `Tested` | Rejected cleanly with HTTP `400` and per-row field error reasons; zero existing rows corrupted |
| **C1. Empty CSV file (`0` bytes)** | `Tested` | HTTP `400` (`Uploaded CSV file is empty.`), existing DB untouched |
| **C2. Header-only CSV** | `Tested` | HTTP `400` (`CSV file contains no transaction rows.`), existing DB untouched |
| **C3. Missing required columns** | `Tested` | HTTP `400` naming each missing required column, existing DB untouched |
| **C4. Duplicate transaction rows** | `Tested` | Repeated same-day rows inside one CSV preserved via `occurrence_index`; re-uploading identical CSV skips all duplicates (`HTTP 200`, `rows_inserted: 0`) |
| **C5. Invalid dates (`2026-02-30`, `2026-13-01`, `not-a-date`)** | `Tested` | HTTP `400` listing each invalid date row, existing DB untouched |
| **C6. Negative & zero amounts (`-149.00`, `0`, `-0.01`)** | `Tested` | HTTP `400` listing each invalid amount row, existing DB untouched |
| **C7. Missing merchant names (`""`, `"   "`)** | `Tested` | HTTP `400` listing each empty merchant row, existing DB untouched |
| **C8. Annual subscription payments (including leap year 2024)** | `Tested` | Classified as `subscription` with `frequency_days` `365–366` (`yearly` in reason), never misclassified as monthly |
| **C9. Extremely large transaction amounts** | `Tested` | Large realistic values (`9999999999.99`) store exact integer paise; SQLite 64-bit overflow values (`99999999999999999.00`, `1e500`) return HTTP `400` instead of crashing |
| **C10. Incorrect file formats (`.png`, `.xlsx`, `.json`, binary NUL `.csv`)** | `Tested` | All rejected cleanly with HTTP `400`, zero crashes, existing DB untouched |

---

## 4. Known Bugs (Found & Resolved in Step 5)

1. **SQLite `OverflowError` crash on extreme transaction amounts (Fixed — `Tested`):** Uploading `99999999999999999.00` or `1e500` previously passed CSV parsing and crashed `sqlite3` `executemany()` with HTTP `500 OverflowError`. Fixed in `backend/services/csv_validation.py` by enforcing `MAX_AMOUNT_PAISE = 9_007_199_254_740_991` during upload validation (`max_paise`) while keeping arbitrary-precision `parse_rupees_to_paise()` intact for unit tests, plus matching client-side range checks in `frontend/src/services/format.js`.
2. **Silent acceptance of binary NUL bytes in CSV uploads (Fixed — `Tested`):** UTF-8 payloads containing embedded `\x00` bytes were accepted (`201`) into SQLite on Python 3.14. Fixed by rejecting `\x00` and handling `csv.Error` cleanly with HTTP `400` in `backend/services/csv_validation.py` and in `frontend/src/components/ImportCsvModal.jsx`.
3. **Flask direct-URL reload on SPA sub-routes (`Known Limitation`):** When serving the built `frontend/dist` directly from Flask (`http://127.0.0.1:5000/`), client-side sidebar navigation works across all 8 views, whereas hard-reloading a deep SPA URL like `/suspicious` returns JSON `404` because Flask reserves non-root routes strictly for the REST API (`backend/app.py` routes are locked by AST contract tests). Using the Vite dev server (`http://127.0.0.1:5173/`) supports direct reload on every route.

---

## 5. Remaining Limitations

- **CSV-only input & strict formatting:** `Known Limitation` — Only UTF-8 CSVs with `YYYY-MM-DD` dates and plain positive decimals are accepted.
- **No direct bank/UPI API or payment blocking:** `Known Limitation` — Advisory analysis on local uploads only.
- **History requirements & calendar gaps:** `Known Limitation` — Needs 3 charges for recurrence (3 years for annual subscriptions); skipped months (`~60d` gap) can break regular-gap matching.
- **Merchant descriptor drift & curated known-merchant list:** `Known Limitation` — Radically different merchant strings for one vendor are not merged automatically.
- **Synthetic test data only:** `Known Limitation` — Benchmark metrics reflect synthetic planted scenarios rather than real banking statements.

See `docs/limitations.md` for full details.

---

## 6. Documentation Completion

| Document | Path | Status |
|---|---|---|
| Main README (13 sections + 7 screenshots) | `README.md` | `Completed` |
| System Architecture & Mermaid Diagram | `docs/architecture.md` | `Completed` |
| Current Limitations | `docs/limitations.md` | `Completed` |
| 90-Second Demonstration Script | `docs/demo_script.md` | `Completed` |
| Dashboard Documentation (14 sections + gallery) | `docs/DASHBOARD_DOCUMENTATION.md` | `Completed` |
| Dashboard Screenshots (6 desktop + 1 mobile PNG) | `docs/screenshots/` | `Tested` |
| Judge-Facing Validation Report | `docs/VALIDATION_REPORT.md` | `Completed` |
| PowerShell & API Commands Guide | `docs/COMMANDS_GUIDE.md` | `Completed` |
| Automated Test Report | `docs/TEST_REPORT.md` | `Completed` |

---

## 7. Known Issues Requiring Future Attention

- **Multi-format statement ingestion (PDF / XLSX / locale date normalization):** `Not Implemented` — Would reduce friction when importing real bank exports.
- **Persisting optional CSV `transaction_id` & `category` columns in SQLite:** `Partially Implemented` — Currently mapped for UI preview only.
- **Skipped-month tolerance & price-revert detection:** `Known Limitation` — Recurrence and median-baseline rules should be refined in a future phase to handle billing pauses and reverts after sustained hikes.
- **Direct SPA route fallback on single-server Flask mode:** `Known Limitation` — Deep-linking `/suspicious` or `/price-changes` directly on port `5000` (outside Vite dev server) currently requires opening `/` first.
- **Authentication & outbound renewal alerts (email/SMS/push):** `Not Implemented` — Required before any multi-user or hosted deployment.
