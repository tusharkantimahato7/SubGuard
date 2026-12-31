# SubGuard — System Architecture

SubGuard (**Recurring-Mandate & Subscription-Trap Firewall**) uses a layered local-first architecture that separates the React dashboard, thin Flask HTTP handlers, SQLite storage, and pure-Python rule detection.

```mermaid
flowchart LR
    UI["React + Tailwind + Chart.js Frontend<br/>(frontend/src)"]
    API["Thin Flask REST API<br/>(backend/app.py, backend/routes/api.py)"]
    SVC["Backend Services<br/>(csv_validation, storage, analysis)"]
    ENG["Pure Detection Engine<br/>(backend/engine/)"]
    CFG["YAML Thresholds<br/>(config/settings.yaml)"]
    DB["SQLite Database<br/>(backend/db.py)"]

    UI -->|"JSON & Multipart CSV (/api/*)"| API
    API --> SVC
    SVC -->|"Parameterized SQL (integer paise)"| DB
    SVC -->|"In-memory transactions & whitelist"| ENG
    CFG --> ENG
```

---

## 1. Frontend Architecture

The user interface lives under `frontend/` and is built with **React 18**, **React Router 6**, **Tailwind CSS 3**, **Chart.js 4** (`react-chartjs-2`), and **Lucide React** using **Vite 6**.

- **API Layer (`frontend/src/services/api.js`):** Centralizes HTTP calls to `/api/health`, `/api/upload`, `/api/analyze`, `/api/transactions`, `/api/subscriptions`, `/api/alerts`, `/api/whitelist`, and `/api/sample-csv`.
- **Formatting & CSV Preview (`frontend/src/services/format.js`):** Formats integer paise into Indian Rupees (`₹`) without floating-point rounding drift, calculates basis-point percentage deltas, infers display categories, parses client-side CSV previews, auto-maps columns, and runs pre-upload calendar/amount checks.
- **Shared State (`frontend/src/context/SecurityDataContext.jsx`):** Loads live backend state on startup, handles loading/empty/error states, and refreshes dashboard metrics after uploads, whitelist edits, or alert reviews.
- **Pages & Components (`frontend/src/pages/`, `frontend/src/components/`):** Eight routed views (`Overview`, `Transactions`, `Subscriptions`, `Suspicious Payments`, `Price Changes`, `Essential Payments`, `Reports`, `Settings`), Chart.js Spending Analytics, accessible sortable tables, native `<dialog>` modals (`ImportCsvModal`, `SubscriptionDetailModal`), and responsive sidebar/mobile drawer navigation.
- **Delivery:** During development, Vite runs on `127.0.0.1:5173` and proxies `/api/*` to Flask (`127.0.0.1:5000`). For single-server local execution, `npm run build` compiles `frontend/dist/`, which `backend/app.py` serves at `/`.

---

## 2. Backend Architecture

The backend lives under `backend/` and enforces strict separation of concerns:

- **App Factory (`backend/app.py`):** Exposes `create_app(db_path=None)` for isolated testing and production execution, initializes SQLite, mounts the API blueprint at both `/` and `/api`, serves `GET /health` and built frontend static assets, and returns consistent JSON error responses (`400`, `404`, `405`, `500`).
- **Thin Route Layer (`backend/routes/api.py`):** Handles HTTP request parsing and status codes only. Routes contain zero inline SQL, zero loops or comprehensions, and zero detection logic (verified by an AST guard test in `tests/test_api.py`).
- **Service Layer (`backend/services/`):**
  - `csv_validation.py` — Strictly validates CSV headers, UTF-8 encoding, binary NUL rejection, `YYYY-MM-DD` calendar dates, non-empty merchants, and positive `Decimal` rupee amounts converted to integer paise.
  - `storage.py` — Executes parameterized SQLite queries for idempotent transaction inserts, transaction/subscription/alert listing, alert review toggles, whitelist CRUD, and sample CSV reads.
  - `analysis.py` — Exposes `run_detection(conn)`, which reads stored transactions and whitelist rows, invokes `backend.engine.pipeline.run_pipeline`, upserts `subscriptions` and `alerts`, and clears stale alerts.
- **Pure Detection Engine (`backend/engine/`):** Pure Python modules (`normalize.py`, `recurrence.py`, `price_hike.py`, `trial_trap.py`, `essentials.py`, `pipeline.py`) that never import Flask or SQLite and read all thresholds from `config/settings.yaml`.

---

## 3. Database Structure

`backend/db.py` manages a local SQLite database (configurable via `DB_PATH`, defaulting to `data/subguard.db`) with `PRAGMA foreign_keys = ON` and `sqlite3.Row`. All monetary values are stored as exact positive integer paise (`CHECK (amount_paise > 0)`).

| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `transactions` | Imported transaction ledger | `id`, `txn_date`, `merchant`, `merchant_key`, `amount_paise`, `payment_type`, `occurrence_index`, `created_at`; unique index on `(txn_date, merchant_key, amount_paise, payment_type, occurrence_index)` |
| `subscriptions` | Detected recurring & flagged mandates | `id`, `merchant_key` (UNIQUE), `merchant`, `previous_amount_paise`, `current_amount_paise`, `frequency_days`, `last_paid_date`, `next_expected_date`, `status`, `notes`, `updated_at` |
| `essential_whitelist` | User-protected essential merchants | `id`, `merchant_key` (UNIQUE), `merchant`, `category`, `added_at` |
| `alerts` | Active security warnings | `id`, `merchant_key`, `merchant`, `alert_type`, `message`, `is_read`, `created_at`; unique constraint on `(merchant_key, alert_type)` |

---

## 4. CSV Processing Workflow

1. **Client Preview & Mapping (UI flow):** Users drop or browse a `.csv` file in `ImportCsvModal.jsx`. The browser rejects non-`.csv`, empty, header-only, or binary NUL files, previews rows, maps columns (`date`/`txn_date`, `merchant`, `amount`, `payment_type`/`payment_method`, plus optional display columns), and sends standard CSV to `POST /api/upload`.
2. **All-or-Nothing Server Validation (`validate_upload_csv_text`):** Checks UTF-8 decoding, rejects NUL bytes and malformed CSV quoting, verifies required headers (`date` or `txn_date`, `merchant`, `amount`, `payment_type`), validates strict `YYYY-MM-DD` dates, non-empty merchants/payment types, and parses amounts via `Decimal` into exact integer paise bounded by `MAX_AMOUNT_PAISE` (`9,007,199,254,740,991` paise) to prevent SQLite 64-bit integer overflow. Any single row error aborts the entire upload (`HTTP 400`) without altering existing database records.
3. **Idempotent Persistence (`insert_transactions`):** Each row receives a normalized `merchant_key` and a 1-based batch `occurrence_index` for `(txn_date, merchant_key, amount_paise, payment_type)`. `INSERT OR IGNORE` preserves genuinely repeated same-day charges within one CSV while cleanly skipping duplicates when the same CSV is re-uploaded.

---

## 5. Subscription Detection Workflow

1. **Merchant Normalization (`normalize.py`):** Strips bank/UPI prefixes (`UPI/`, `POS`, `BBPS`, `NEFT`, `AUTOPAY`), domains (`.COM`), and trailing reference codes (`*8823`, `#4611`), normalizing casing and spacing so messy statements group cleanly.
2. **Recurrence Check (`recurrence.py`):** Requires at least `min_occurrences` (`3`) charges. Computes consecutive date gaps and checks whether at least `80%` match a configured cycle in `config/settings.yaml`:
   - **Weekly:** `7 ± 2` days
   - **Monthly:** `30 ± 4` days
   - **Yearly:** `365 ± 10` days
3. **Amount Consistency & Projection:** Checks whether charges remain within `±5%` of the integer median amount using exact integer cross-multiplication. Confirmed subscriptions record `frequency_days` (median matching gap) and project `next_expected_date = last_charge_date + frequency_days`.

---

## 6. Price Increase & Suspicious Jump Detection

`backend/engine/pipeline.py` evaluates rules in deterministic precedence order:

`essential` → `trial_trap` → `suspicious` → `price_hike` → `subscription` / `not_enough_data` / `not_subscription`

- **Free-Trial Traps (`trial_trap.py`):** Flags new merchants whose initial charge is `<= ₹50` followed `3–14` days later by a debit `>= 5x` larger and `>= ₹100`.
- **Unknown Merchant Suspicious Jumps (`pipeline.py`):** Flags merchants not in `suspicious.known_merchants` whose latest recurring charge jumps strictly above `150%` and `>= ₹100` over the earlier integer median.
- **Price Hikes (`price_hike.py`):** Compares the latest charge against the earlier median using exact `Decimal` percentage arithmetic (`compute_exact_pct()`). Increases strictly above `15%` and `>= ₹20` produce a `price_hike` status and an active alert with exact percentage and rupee deltas.

---

## 7. Essential Payment Protection

`backend/engine/essentials.py` runs **first** in pipeline precedence so critical household bills are protected from false subscription-trap alerts:

- Matches normalized merchant names against word-boundary keywords configured in `config/settings.yaml` (such as `rent`, `electricity`, `broadband`, `wifi`, `water`, `gas`, `insurance`, `emi`, `loan`, `utility`) **or** against merchants saved by the user in `essential_whitelist`.
- Routine bill fluctuations up to `40%` (`essentials.ignore_change_below_pct`) are tolerated and classified as `essential` rather than `price_hike` or `suspicious`.
- When a user whitelists a merchant via `POST /api/whitelist` and triggers `GET /api/analyze`, `run_detection()` re-evaluates the merchant as `essential` and automatically deletes any stale warning alerts for that merchant.
