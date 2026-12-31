# SubGuard (Recurring-Mandate & Subscription-Trap Firewall)

## 1. Project Overview

**SubGuard** is a local-first financial security web application that analyzes uploaded CSV bank and UPI transaction statements to surface recurring subscriptions, unexpected price increases, suspected free-trial traps, and sharp unexplained debits from unknown merchants—while protecting essential household bills from false alerts.

> **Security & privacy boundary:** SubGuard operates solely on user-uploaded CSV files and synthetic demo datasets. It does **not** connect to banks, never requests passwords, UPI PINs, OTPs, or card CVVs, and never blocks or cancels live payments.

---

## 2. Problem Statement

Automatic recurring mandates (UPI AutoPay, debit/credit card standing instructions) make it easy to lose track of small monthly charges, free trials that silently convert into expensive subscriptions, and gradual or sudden price increases buried inside messy bank statement descriptions (such as `UPI-NETFLIX.COM*8823` or `FOCUSCRAFT PRO*1102`). Generic expense trackers categorize past spending, but rarely separate recurring traps from normal irregular purchases or routine utility bill fluctuations.

SubGuard addresses this gap with a transparent, rule-based detection engine and a dedicated financial security dashboard that explains every alert with exact rupee and percentage evidence.

---

## 3. Key Features

- **Strict CSV Import & Column Mapping:** Drag-and-drop or browse UTF-8 CSV files with interactive column mapping, preview, all-or-nothing row validation, exact integer-paise parsing (`Decimal`), SQLite overflow guards, binary NUL rejection, and idempotent duplicate-upload handling.
- **Merchant Name Normalization:** Cleans messy UPI/POS/BBPS prefixes, domains, and reference numbers so variations of the same merchant group accurately.
- **Recurring Mandate Detection:** Detects weekly (`7±2d`), monthly (`30±4d`), and annual (`365±10d`) recurring billing schedules and projects upcoming renewal dates without misclassifying annual charges as monthly.
- **Price Increase Monitoring:** Computes exact `Decimal` percentage changes against earlier median baselines (for example, Spotify rising from `₹119` to `₹179`, `+50.42%`) with full payment history timelines.
- **Free-Trial Trap & Suspicious Jump Alerts:** Flags tiny initial debits (`<= ₹50`) followed `3–14` days later by a sharp charge (`>= 5x` and `>= ₹100`), as well as unknown merchants jumping over `150%`, with explainable reasons and review controls (`Mark as Safe`, `Mark for Review`, `Add to Trusted Merchants`).
- **Essential Payment Protection:** Protects household bills (`Rent`, `Electricity`, `Wi-Fi & Broadband`, `Water`, `Gas`, `Insurance & EMI`) via configured keywords and a persistent SQLite whitelist (`essential_whitelist`), tolerating routine bill fluctuations up to `40%`.
- **Interactive Analytics & Reports:** Multi-series Chart.js spending trends and stacked category breakdowns (`7d`, `30d`, `6m`, `1y`), searchable/sortable transaction ledger, and downloadable CSV/JSON audit summaries.

---

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 6, Tailwind CSS 3, Chart.js 4 (`react-chartjs-2`), React Router 6, Lucide React |
| **Backend API** | Python 3, Flask 3, `python-dotenv`, PyYAML |
| **Detection Engine** | Pure Python (`decimal`, `datetime`, `re`) configured via `config/settings.yaml` |
| **Database** | SQLite 3 (parameterized SQL queries, exact positive integer paise) |
| **Testing & QA** | Pytest (`224` automated tests), synthetic evaluation harness (`scripts/evaluate.py`) |

---

## 5. Project Architecture Overview

SubGuard separates UI presentation, HTTP routing, SQLite persistence, and rule-based financial detection into four clean layers:

```text
SubGuard/
├── .github/                      # CI workflow, PR template, bug report template
├── config/settings.yaml          # Externalized thresholds, cycles, and essential keywords
├── backend/
│   ├── app.py                    # Flask app factory, /health, /api prefix, SPA static serving
│   ├── db.py                     # SQLite schema & integer-paise storage constraints
│   ├── schemas.py                # Shared data contracts & environment validation
│   ├── routes/api.py             # Thin Flask REST endpoints (zero SQL or detection math)
│   ├── services/                 # csv_validation.py, storage.py, analysis.py
│   └── engine/                   # Pure detection engine (zero Flask/DB imports)
├── frontend/                     # React + Tailwind + Chart.js responsive dashboard
├── data/
│   ├── sample/                   # Synthetic transactions_clean.csv & transactions_messy.csv
│   └── answer_key/               # Expected synthetic evaluation labels
├── scripts/                      # Data generator, evaluator & test report generator
├── tests/                        # 224 pytest tests (engine, pipeline, API, schemas, CSV QA, reports)
├── docs/                         # Architecture, limitations, team workflow, demo script, screenshots
├── requirements.txt              # Runtime + test Python dependencies
└── requirements-dev.txt          # Dev/CI lint tool (ruff)
```

See [docs/architecture.md](docs/architecture.md) for the full architecture diagram, database schema, and rule precedence details.

---

## 6. Installation Requirements

- **Python** 3.10 or newer (tested on Python 3.14 in `.venv`)
- **Node.js** 18+ and **npm** (tested on Node.js 24)
- **Git** (optional, for cloning)

---

## 7. Setup Instructions

### Backend Setup (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### Backend Setup (macOS / Linux)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Frontend Setup
```powershell
Set-Location frontend
npm install --include=dev
npm run build
Set-Location ..
```

---

## 8. How to Run the Backend

From the project root (`SubGuard/`):

```powershell
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m backend.app
```

Flask starts on `http://127.0.0.1:5000`. Verify it is healthy:

```powershell
curl.exe http://127.0.0.1:5000/health
```

When `frontend/dist/` has been built with `npm run build`, opening `http://127.0.0.1:5000/` serves the full dashboard directly from Flask alongside the REST API.

---

## 9. How to Run the Frontend

For local frontend development with Vite hot reload (proxying `/api/*` to Flask on port `5000`):

```powershell
# Terminal 1 — Backend API (project root)
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m backend.app

# Terminal 2 — Frontend Dev Server
Set-Location frontend
npm run dev
```

Open `http://127.0.0.1:5173/` in your browser.

---

## 10. How to Import CSV Transactions

### Option A — Through the Dashboard UI
1. Click **Import Transactions** (on Overview) or **Import CSV** (on Transactions).
2. Drag and drop or browse a UTF-8 `.csv` file—or click **Load demo (clean)** / **Load demo (messy)** to test with the built-in synthetic datasets.
3. Confirm the column mapping for required fields:
   - `date` (or `txn_date`) — strict `YYYY-MM-DD`
   - `merchant` — non-empty merchant name
   - `amount` — positive decimal up to 2 decimal places (no `₹` symbol or commas)
   - `payment_type` (or `payment_method`) — e.g. `UPI AutoPay`, `Credit Card`, `NEFT`
4. Click **Confirm import** to upload to `POST /api/upload` and automatically run `GET /api/analyze`.

### Option B — Through the REST API (`curl.exe`)
```powershell
curl.exe -sS -F "file=@data/sample/transactions_clean.csv" http://127.0.0.1:5000/upload
curl.exe -sS http://127.0.0.1:5000/analyze
```

See [docs/COMMANDS_GUIDE.md](docs/COMMANDS_GUIDE.md) for every copy-pasteable `curl.exe` endpoint example.

---

## 11. Testing Instructions

Always run Python tests using the virtual environment interpreter:

```powershell
# Run the complete 224-test suite (engine, pipeline, API, schemas, CSV QA, reports)
.\.venv\Scripts\python.exe -m pytest -v

# Run only the Clean / Messy / 10 Edge-Case CSV QA test suite
.\.venv\Scripts\python.exe -m pytest -v tests/test_csv_qa.py

# Run synthetic benchmark evaluation (clean & messy datasets)
.\.venv\Scripts\python.exe scripts\evaluate.py

# Regenerate docs/TEST_REPORT.md
.\.venv\Scripts\python.exe scripts\generate_test_report.py
```

Latest verified results: **224/224 pytest tests passing (100.0%)** and **16/16 (100.0%)** synthetic evaluation hits with `0` misses and `0` false flags on both `transactions_clean.csv` and `transactions_messy.csv`. See [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md) (or generate a local `docs/TEST_REPORT.md` using `scripts\generate_test_report.py`).

---

## 12. Dashboard Preview

All screenshots below were captured directly from the live React + Flask application using the synthetic `data/sample/transactions_clean.csv` dataset (`1440 × 900` desktop viewport and `390 × 844` mobile viewport).

### Main Dashboard
![Dashboard Overview](docs/screenshots/dashboard-overview.png)

### Transaction Management
![Transactions](docs/screenshots/transactions.png)

### Subscription Management
![Subscriptions](docs/screenshots/subscriptions.png)

### Suspicious Payment Detection
![Suspicious Payments](docs/screenshots/suspicious-payments.png)

### Price Change Monitoring
![Price Changes](docs/screenshots/price-changes.png)

### Essential Payment Protection
![Essential Payments](docs/screenshots/essential-payments.png)

### Mobile Dashboard
![Mobile Dashboard](docs/screenshots/mobile-dashboard.png)

---

## 13. Current Limitations

- **CSV imports only:** Only strict UTF-8 CSV files are accepted (`YYYY-MM-DD` dates, plain numeric amounts without currency symbols or commas); bank PDFs and Excel files are not supported.
- **No live bank or UPI integration:** Transactions must be exported and uploaded manually; there is no live bank API sync.
- **Warn-only (no automatic payment blocking):** SubGuard alerts users for manual review and cannot block payments or revoke UPI mandates.
- **History-dependent rule accuracy:** Detecting recurring schedules requires at least 3 charges (and 3 years of history for annual mandates); skipped months or radically changing merchant descriptors can cause missed or split detections.
- **Synthetic evaluation data & local scope:** Included demo data is synthetic, and authentication/outbound email-SMS notifications are not implemented.

See [docs/limitations.md](docs/limitations.md) for the complete analysis of limitations and false-positive/false-negative trade-offs.

---

## Contributing

SubGuard uses a protected-`main`, feature-branch workflow. Full details: **[docs/TEAM_WORKFLOW.md](docs/TEAM_WORKFLOW.md)**.

- **Feature branches:** branch from an up-to-date `main` using `feat/`, `fix/`, `docs/`, `test/`, or `chore/` prefixes (e.g. `feat/transaction-import`). Never push directly to `main` and never force-push shared branches.
- **Pull requests:** every change enters `main` through a PR that follows [.github/pull_request_template.md](.github/pull_request_template.md), gets at least one teammate review, passes CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)), and is merged with **Squash and Merge**.
- **Coding standards:** keep Flask routes thin, keep `backend/engine/` free of Flask/SQLite imports, store money as integer paise (never `float`), keep thresholds in `config/settings.yaml`, and exchange data through the shared contracts in [backend/schemas.py](backend/schemas.py).
- **Testing requirements:** before opening a PR, run `python -m pytest -q`, `python scripts/evaluate.py --strict`, and (for frontend changes) `npm ci --include=dev && npm run build` in `frontend/`. CI runs the same checks on Python 3.12 and 3.14.
- **Dependency management:** runtime dependencies go in `requirements.txt`, dev tools (`ruff`) in `requirements-dev.txt`, and frontend packages in `frontend/package.json` with the committed `package-lock.json`. Justify every new dependency in the PR.
- **Environment configuration:** copy `.env.example` to `.env` and adjust locally. Never commit `.env`, secrets, or `*.db` files. Validate settings with `python -c "from backend.schemas import validate_environment; print(validate_environment())"`.

---

## Documentation Index

- [Dashboard Documentation](docs/DASHBOARD_DOCUMENTATION.md) — Detailed UI component guide with screenshots
- [System Architecture](docs/architecture.md) — System layers, Mermaid diagram, database schema, and rule workflows
- [Current Limitations](docs/limitations.md) — Honest engineering limitations and edge cases
- [90-Second Demo Script](docs/demo_script.md) — Timed college demonstration walkthrough
- [Validation Report](docs/VALIDATION_REPORT.md) — Test coverage, evaluation tables, and edge-case probes
- [Commands Guide](docs/COMMANDS_GUIDE.md) — Verified PowerShell & `curl.exe` reference
- [Team Workflow](docs/TEAM_WORKFLOW.md) — Branching, module ownership, shared schemas, PR and CI rules
- [Project Status](PROJECT_STATUS.md) — Module completion, QA results, and remaining items

## License

Licensed under the MIT License. See [LICENSE](LICENSE).
