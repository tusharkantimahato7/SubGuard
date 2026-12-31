# SubGuard Commands Guide

## 0. How to use this guide

Run every command from the SubGuard project root (the folder that contains `config/settings.yaml`, `backend/`, and `tests/`).
Always run Python through `.venv\Scripts\python.exe` on Windows PowerShell rather than bare `python` or `pytest`.
Always use `curl.exe` instead of `curl`, because Windows PowerShell maps `curl` to `Invoke-WebRequest`.
Set `DB_PATH` to a temporary file under `$env:TEMP` before starting the API server so your regular local database stays untouched.
Record IDs and timestamps (`analyzed_at`, `added_at`, `updated_at`) in your real outputs will differ from the sample outputs shown below.

## 1. Quick start (the 5 commands that matter)

Run these five commands from the project root in Windows PowerShell:

```powershell
# 1. Set up virtual environment and install packages
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Run the automated test suite
.\.venv\Scripts\python.exe -m pytest -v

# 3. Run the synthetic dataset evaluation check
.\.venv\Scripts\python.exe scripts/evaluate.py --strict

# 4. Start the API server against a temporary database (keep this terminal open)
$env:DB_PATH = Join-Path $env:TEMP "subguard_demo.db"; .\.venv\Scripts\python.exe -m backend.app

# 5. In a second PowerShell window from the project root, upload and analyze
curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -F "file=@data/sample/transactions_clean.csv" http://127.0.0.1:5000/upload
curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/analyze
```

## 2. Setup and environment

### Verify you are in the project root

- **What it does:** Checks that `config\settings.yaml` exists in your current folder.
- **Why we run it:** Run this before any setup, test, or server command to confirm you are in the repository root.
- **How it helps:** Prevents relative path failures (`file not found` or missing Python modules).
- **Command:**
  ```powershell
  Test-Path config\settings.yaml
  ```
- **Real output:**
  ```text
  True
  ```
- **What to look for:** `True`.
- **If it fails:** Output is `False`. Change directory (`cd <path-to-SubGuard>`) until `config\settings.yaml` is present.

### Create the virtual environment

- **What it does:** Creates an isolated Python virtual environment in `.venv` inside the project root.
- **Why we run it:** Run once after cloning the repository or after deleting `.venv`.
- **How it helps:** Isolates project dependencies from system-wide Python packages.
- **Command:**
  ```powershell
  python -m venv .venv
  ```
- **Real output:**
  ```text
  (exits with code 0 and prints no output on success)
  ```
- **What to look for:** Exit code `0` and a new `.venv\Scripts\python.exe` binary.
- **If it fails:** `python` is missing from `PATH`. Install Python 3.11+ or invoke `py -3 -m venv .venv`.

### Verify the virtual environment Python

- **What it does:** Prints the Python version inside `.venv`.
- **Why we run it:** Run right after creating `.venv` or when debugging import errors.
- **How it helps:** Confirms you are executing the virtual environment interpreter rather than system Python.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe --version
  ```
- **Real output:**
  ```text
  Python 3.14.3
  ```
- **What to look for:** `Python 3.x.y` printed without errors.
- **If it fails:** `.venv` does not exist yet; run `python -m venv .venv` first.

### Install project dependencies

- **What it does:** Installs Flask, PyYAML, python-dotenv, and pytest from `requirements.txt` into `.venv`.
- **Why we run it:** Run right after creating `.venv` and whenever `requirements.txt` changes.
- **How it helps:** Ensures every required runtime and test package is available at compatible versions.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  ```
- **Real output:**
  ```text
  Requirement already satisfied: Flask<4.0,>=3.0 in .venv\lib\site-packages (from -r requirements.txt (line 1)) (3.1.3)
  Requirement already satisfied: PyYAML<7.0,>=6.0 in .venv\lib\site-packages (from -r requirements.txt (line 2)) (6.0.5)
  Requirement already satisfied: python-dotenv<2.0,>=1.0 in .venv\lib\site-packages (from -r requirements.txt (line 3)) (1.2.5)
  Requirement already satisfied: pytest<9.0,>=8.0 in .venv\lib\site-packages (from -r requirements.txt (line 4)) (8.4.2)
  Requirement already satisfied: blinker>=1.9.0 in .venv\lib\site-packages (from Flask<4.0,>=3.0->-r requirements.txt (line 1)) (1.9.0)
  Requirement already satisfied: click>=8.1.3 in .venv\lib\site-packages (from Flask<4.0,>=3.0->-r requirements.txt (line 1)) (8.5.1)
  Requirement already satisfied: itsdangerous>=2.2.0 in .venv\lib\site-packages (from Flask<4.0,>=3.0->-r requirements.txt (line 1)) (2.2.0)
  Requirement already satisfied: jinja2>=3.1.2 in .venv\lib\site-packages (from Flask<4.0,>=3.0->-r requirements.txt (line 1)) (3.1.6)
  Requirement already satisfied: markupsafe>=2.1.1 in .venv\lib\site-packages (from Flask<4.0,>=3.0->-r requirements.txt (line 1)) (3.0.4)
  Requirement already satisfied: werkzeug>=3.1.0 in .venv\lib\site-packages (from Flask<4.0,>=3.0->-r requirements.txt (line 1)) (3.1.9)
  Requirement already satisfied: colorama>=0.4 in .venv\lib\site-packages (from pytest<9.0,>=8.0->-r requirements.txt (line 4)) (0.4.6)
  Requirement already satisfied: iniconfig>=1 in .venv\lib\site-packages (from pytest<9.0,>=8.0->-r requirements.txt (line 4)) (2.3.1)
  Requirement already satisfied: packaging>=20 in .venv\lib\site-packages (from pytest<9.0,>=8.0->-r requirements.txt (line 4)) (26.4)
  Requirement already satisfied: pluggy<2,>=1.5 in .venv\lib\site-packages (from pytest<9.0,>=8.0->-r requirements.txt (line 4)) (1.7.0)
  Requirement already satisfied: pygments>=2.7.2 in .venv\lib\site-packages (from pytest<9.0,>=8.0->-r requirements.txt (line 4)) (2.21.1)
  ```
- **What to look for:** `Successfully installed ...` or `Requirement already satisfied` for `Flask`, `PyYAML`, `python-dotenv`, and `pytest`.
- **If it fails:** Check network access or verify you are running from the project root where `requirements.txt` lives.

## 3. Test and evaluation commands

### Run the full test suite

- **What it does:** Executes every automated unit, integration, evaluation, and report test with verbose per-test output.
- **Why we run it:** Run after any code change and before demos or commits.
- **How it helps:** Verifies all detection rules, CSV validation checks, SQLite storage, REST routes, and architectural boundaries pass together.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Real output:**
  ```text
  ============================= test session starts =============================
  platform win32 -- Python 3.14.3, pytest-8.4.2, pluggy-1.7.0 -- .venv\Scripts\python.exe
  cachedir: .pytest_cache
  rootdir: .
  collecting ... collected 201 items

  tests/test_api.py::test_health_endpoint_returns_ok PASSED                [  0%]
  tests/test_api.py::test_init_db_creates_schema_enforces_paise_and_supports_env_var PASSED [  0%]
  tests/test_api.py::test_upload_valid_csv_with_txn_date_header_stores_integer_paise PASSED [  1%]
  tests/test_api.py::test_upload_valid_sample_csv_with_date_header PASSED  [  1%]
  tests/test_api.py::test_upload_missing_empty_and_non_utf8_files_return_400 PASSED [  2%]
  tests/test_api.py::test_upload_rejects_missing_or_conflicting_date_columns PASSED [  2%]
  tests/test_api.py::test_upload_rejects_bad_rows_atomically_with_per_row_errors PASSED [  3%]
  tests/test_api.py::test_duplicate_csv_upload_is_idempotent_and_preserves_analysis PASSED [  3%]
  tests/test_api.py::test_analyze_delegates_to_engine_and_persists_subscriptions_and_alerts PASSED [  4%]
  ... (trimmed: showing first 15 and last 5 of 209 lines) ...
  tests/test_generate_test_report.py::test_end_to_end_main_failing_pytest_with_valid_xml_still_writes_report_and_exits_0 PASSED [ 99%]
  tests/test_generate_test_report.py::test_end_to_end_main_missing_xml_exits_nonzero PASSED [ 99%]
  tests/test_generate_test_report.py::test_end_to_end_main_failing_evaluate_exits_nonzero PASSED [100%]

  ============================= 201 passed in 5.74s =============================
  ```
- **What to look for:** `201 passed` (zero failures, zero errors) and exit code `0`.
- **If it fails:** Never run bare `pytest`; ensure you used `.\.venv\Scripts\python.exe -m pytest -v`, then inspect the failing test traceback.

### Run only the API integration tests

- **What it does:** Runs the Flask REST API and SQLite database test file against temporary per-test databases.
- **Why we run it:** Run for fast feedback when testing routes, CSV upload validation, or SQLite persistence.
- **How it helps:** Catches HTTP status regressions, bad-row upload handling, deduplication bugs, and route-boundary violations in seconds.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest tests/test_api.py -v
  ```
- **Real output:**
  ```text
  ============================= test session starts =============================
  platform win32 -- Python 3.14.3, pytest-8.4.2, pluggy-1.7.0 -- .venv\Scripts\python.exe
  cachedir: .pytest_cache
  rootdir: .
  collecting ... collected 26 items

  tests/test_api.py::test_health_endpoint_returns_ok PASSED                [  3%]
  tests/test_api.py::test_init_db_creates_schema_enforces_paise_and_supports_env_var PASSED [  7%]
  tests/test_api.py::test_upload_valid_csv_with_txn_date_header_stores_integer_paise PASSED [ 11%]
  tests/test_api.py::test_upload_valid_sample_csv_with_date_header PASSED  [ 15%]
  tests/test_api.py::test_upload_missing_empty_and_non_utf8_files_return_400 PASSED [ 19%]
  tests/test_api.py::test_upload_rejects_missing_or_conflicting_date_columns PASSED [ 23%]
  tests/test_api.py::test_upload_rejects_bad_rows_atomically_with_per_row_errors PASSED [ 26%]
  tests/test_api.py::test_duplicate_csv_upload_is_idempotent_and_preserves_analysis PASSED [ 30%]
  tests/test_api.py::test_analyze_delegates_to_engine_and_persists_subscriptions_and_alerts PASSED [ 34%]
  ... (trimmed: showing first 15 and last 5 of 34 lines) ...
  tests/test_api.py::test_whitelist_non_json_body_returns_400 PASSED       [ 92%]
  tests/test_api.py::test_404_and_500_return_clean_json PASSED             [ 96%]
  tests/test_api.py::test_routes_stay_thin_without_direct_sql_or_engine_imports PASSED [100%]

  ============================= 26 passed in 4.37s ==============================
  ```
- **What to look for:** `26 passed` and exit code `0`.
- **If it fails:** Check the failing assertion in `tests/test_api.py` and confirm `Flask` is installed in `.venv`.

### Run sample dataset evaluation

- **What it does:** Runs the detection engine on `data/sample/transactions_clean.csv` and `data/sample/transactions_messy.csv` and compares results against `data/answer_key/expected_labels.json`.
- **Why we run it:** Run whenever checking clean vs messy merchant parity on the synthetic dataset.
- **How it helps:** Verifies hit count, misses, and false flags separately for clean and messy bank strings.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/evaluate.py
  ```
- **Real output:**
  ```text
  ================================================================================
  Dataset: transactions_clean.csv
  CSV Path: data\sample\transactions_clean.csv
  Merchants: 16 | Hits: 16/16 (100.0%) | Misses: 0 | False Flags: 0
  ================================================================================

  Hits (16):
  Merchant           | Expected         | Predicted        | Next Expected Date | Reason
  -------------------+------------------+------------------+--------------------+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Airtel Broadband   | essential        | essential        | 2027-01-08         | Essential bill (matched keyword 'broadband') — not flagged as a subscription trap.
  Amazon             | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges — not a subscription.
  Apollo Pharmacy    | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).
  BESCOM Electricity | essential        | essential        | 2027-01-09         | Essential bill (matched keyword 'electricity') — not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.
  Blinkit            | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges — not a subscription.
  BookMyShow         | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).
  ... (trimmed: showing first 15 and last 5 of 1589 lines) ...
        "not_enough_data": 4,
        "not_subscription": 5
      }
    }
  }
  ```
- **What to look for:** `Hits: 16/16 (100.0%) | Misses: 0 | False Flags: 0` for both `transactions_clean.csv` and `transactions_messy.csv`.
- **If it fails:** Verify `data/sample/transactions_clean.csv`, `data/sample/transactions_messy.csv`, and `data/answer_key/expected_labels.json` exist (regenerate them with `scripts/generate_sample_data.py` if needed).

### Run strict evaluation (non-zero exit on mismatch)

- **What it does:** Runs `scripts/evaluate.py` with `--strict` so any miss or false flag exits with status code `1`.
- **Why we run it:** Use in automated checks or pre-demo verification when you want a hard pass/fail exit code.
- **How it helps:** Guarantees silent accuracy regressions cannot pass unnoticed.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/evaluate.py --strict
  ```
- **Real output:**
  ```text
  ================================================================================
  Dataset: transactions_clean.csv
  CSV Path: data\sample\transactions_clean.csv
  Merchants: 16 | Hits: 16/16 (100.0%) | Misses: 0 | False Flags: 0
  ================================================================================

  Hits (16):
  Merchant           | Expected         | Predicted        | Next Expected Date | Reason
  -------------------+------------------+------------------+--------------------+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Airtel Broadband   | essential        | essential        | 2027-01-08         | Essential bill (matched keyword 'broadband') — not flagged as a subscription trap.
  Amazon             | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges — not a subscription.
  Apollo Pharmacy    | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).
  BESCOM Electricity | essential        | essential        | 2027-01-09         | Essential bill (matched keyword 'electricity') — not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.
  Blinkit            | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges — not a subscription.
  BookMyShow         | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).
  ... (trimmed: showing first 15 and last 5 of 1589 lines) ...
        "not_enough_data": 4,
        "not_subscription": 5
      }
    }
  }
  ```
- **What to look for:** `Hits: 16/16 (100.0%) | Misses: 0 | False Flags: 0` on both datasets and `$LASTEXITCODE` equal to `0`.
- **If it fails:** Check the `Misses` and `False Flags` tables printed by the script to see which merchant label diverged.

### Generate the automated test report

- **What it does:** Runs `pytest` and `scripts/evaluate.py` and writes a formatted Markdown summary report (pass `--output` to write to a temp path, or omit `--output` to update `docs/TEST_REPORT.md`).
- **Why we run it:** Run when refreshing the generated Markdown test report after test updates.
- **How it helps:** Captures synchronized test counts and evaluation scores in one reproducible file.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/generate_test_report.py --output (Join-Path $env:TEMP "subguard_guide_test_report.md")
  ```
- **Real output:**
  ```text
  Generated <TEMP>\subguard_guide_test_report.md (201/201 passed, 100.0%).
  ```
- **What to look for:** `Generated ... (201/201 passed, 100.0%).` and exit code `0`.
- **If it fails:** Ensure `.venv\Scripts\python.exe` is used so JUnit XML generation and `scripts/evaluate.py` both run in the same environment.

### Regenerate synthetic sample data

- **What it does:** Deterministically generates `data/sample/transactions_clean.csv`, `data/sample/transactions_messy.csv`, and `data/answer_key/expected_labels.json` using seed `42`.
- **Why we run it:** Run if sample CSVs were edited or deleted and need to be restored cleanly.
- **How it helps:** Keeps the synthetic demo files and answer key reproducible with integer paise formatting.
- **Command:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/generate_sample_data.py
  ```
- **Real output:**
  ```text
  Wrote 106 rows to data\sample\transactions_clean.csv
  Wrote 106 rows to data\sample\transactions_messy.csv
  Wrote 16 expected merchant labels to data\answer_key\expected_labels.json
  ```
- **What to look for:** `106 rows` written to both CSV files and `16 expected merchant labels` written to `expected_labels.json`.
- **If it fails:** Confirm you are in the project root and that the `data/` directory is writable.

## 4. Start the API server

### Start Flask against a temporary SQLite database

- **What it does:** Starts the local SubGuard Flask server on `http://127.0.0.1:5000` using a temporary SQLite database under `$env:TEMP`.
- **Why we run it:** Run in a dedicated PowerShell terminal before sending any `curl.exe` API requests.
- **How it helps:** Isolates demos and manual testing from your regular local database file.
- **Command:**
  ```powershell
  $env:DB_PATH = Join-Path $env:TEMP "subguard_guide_demo.db"
  .\.venv\Scripts\python.exe -m backend.app
  ```
- **Real output:**
  ```text
   * Serving Flask app 'app'
   * Debug mode: off
  WARNING: This is a development server. Do not use it in a production deployment. Use a production WSGI server instead.
   * Running on http://127.0.0.1:5000
  Press CTRL+C to quit
  ```
- **What to look for:** `* Serving Flask app 'app'` and `* Running on http://127.0.0.1:5000`.
- **How to stop it:** Press `Ctrl+C` in the server terminal. To clean up the temp file afterward, run `Remove-Item $env:DB_PATH -ErrorAction SilentlyContinue`.
- **If it fails:** Port `5000` may already be in use (`WinError 10048`). Stop the older process or set `$env:FLASK_PORT = "5050"` before launching.

## 5. API commands (curl.exe)

Open a second PowerShell window in the project root while the server from Section 4 is running on `http://127.0.0.1:5000`. Run these commands in order.

### GET /health

- **What it does:** Confirms the Flask server is running and serving JSON responses.
- **Why we run it:** Run immediately after starting the server before uploading files.
- **How it helps:** Verifies host, port, and basic app health in one fast check.
- **Command:**
  ```powershell
  curl.exe -sS -i http://127.0.0.1:5000/health
  ```
- **Real output:**
  ```text
  HTTP/1.1 200 OK
  Server: Werkzeug/3.1.9 Python/3.14.3
  Date: Thu, 31 Dec 2026 09:06:49 GMT
  Content-Type: application/json
  Content-Length: 37
  Connection: close

  {"service":"subguard","status":"ok"}
  ```
- **What to look for:** `HTTP/1.1 200 OK` and `{"service":"subguard","status":"ok"}`.
- **If it fails:** `Failed to connect to 127.0.0.1 port 5000` means the server is not running or is listening on a different port.

### POST /upload

- **What it does:** Validates and atomically imports a transaction CSV file (`date` or `txn_date` header) into SQLite using exact integer paise.
- **Why we run it:** Run first in the workflow to load transactions for analysis.
- **How it helps:** Catches malformed headers, dates, or amounts before storing any rows (all-or-nothing policy) and deduplicates re-uploads cleanly.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -F "file=@data/sample/transactions_clean.csv" http://127.0.0.1:5000/upload
  ```
- **Real output:**
  ```text
  {"date_column":"date","duplicate_upload":false,"message":"Uploaded 106 transactions.","policy":"all_or_nothing","rows_inserted":106,"rows_skipped":0}

  HTTP 201
  ```
- **What to look for:** `HTTP 201`, `"rows_inserted":106`, `"rows_skipped":0`, and `"duplicate_upload":false`.
- **If it fails:** `HTTP 400` means the CSV failed validation (check `errors` in the JSON); a `curl` file error means you are not in the project root where `data/sample/transactions_clean.csv` exists.

### POST /upload (duplicate re-upload check)

- **What it does:** Re-uploads the exact same CSV to confirm idempotent deduplication.
- **Why we run it:** Optional check to confirm accidental double-uploads do not corrupt detection.
- **How it helps:** Prevents duplicate same-day rows from introducing `0`-day gaps that would break recurrence detection.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -F "file=@data/sample/transactions_clean.csv" http://127.0.0.1:5000/upload
  ```
- **Real output:**
  ```text
  {"date_column":"date","duplicate_upload":true,"message":"No new transactions imported; skipped 106 duplicate row(s).","policy":"all_or_nothing","rows_inserted":0,"rows_skipped":106}

  HTTP 200
  ```
- **What to look for:** `HTTP 200`, `"rows_inserted":0`, `"rows_skipped":106`, and `"duplicate_upload":true`.
- **If it fails:** If you see `HTTP 201` with `106` inserted again, you pointed the server at a different `DB_PATH`.

### GET /analyze

- **What it does:** Runs the pure detection engine over all stored transactions and whitelisted merchants, then upserts `subscriptions` and `alerts` in SQLite.
- **Why we run it:** Run after uploading transactions and again after changing the whitelist.
- **How it helps:** Produces merchant classifications (`subscription`, `price_hike`, `trial_trap`, `suspicious`, `essential`) and generates actionable trap alerts.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/analyze
  ```
- **Real output:**
  ```text
  {"alerts_active":3,"alerts_created":3,"analyzed_at":"2026-12-31T09:06:50.480376+00:00","counts_by_status":{"essential":3,"not_enough_data":4,"not_subscription":5,"price_hike":1,"subscription":1,"suspicious":1,"trial_trap":1},"merchants_analyzed":16,"subscriptions_saved":7,"transactions_analyzed":106}

  HTTP 200
  ```
- **What to look for:** `HTTP 200`, `"transactions_analyzed":106`, `"subscriptions_saved":7`, `"alerts_created":3`, and `"counts_by_status"` showing `price_hike: 1`, `trial_trap: 1`, `suspicious: 1`, `subscription: 1`, `essential: 3`.
- **If it fails:** If all counts are `0`, upload a CSV first (see Section 10 troubleshooting).

### GET /subscriptions

- **What it does:** Returns all persisted subscriptions (including recurring essentials and flagged traps) as a JSON list with integer paise and formatted rupee strings.
- **Why we run it:** Run after `GET /analyze` to inspect detected recurring charges, cadence (`frequency_days`), and next expected charge dates.
- **How it helps:** Gives the dashboard and reviewers full visibility into every tracked recurring payment and its reason.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/subscriptions
  ```
- **Real output:**
  ```text
  [{"current_amount_paise":79900,"current_amount_rupees":"799.00","frequency_days":31,"id":1,"last_paid_date":"2026-12-08","merchant":"Airtel Broadband","merchant_key":"airtel broadband","next_expected_date":"2027-01-08","notes":"Essential bill (matched keyword 'broadband') \u2014 not flagged as a subscription trap.","previous_amount_paise":79900,"previous_amount_rupees":"799.00","status":"essential","updated_at":"2026-12-31 09:06:50"},{"current_amount_paise":149500,"current_amount_rupees":"1495.00","frequency_days":30,"id":2,"last_paid_date":"2026-12-10","merchant":"BESCOM Electricity","merchant_key":"bescom electricity","next_expected_date":"2027-01-09","notes":"Essential bill (matched keyword 'electricity') \u2014 not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.","previous_amount_paise":131000,"previous_amount_rupees":"1310.00","status":"essential","updated_at":"2026-12-31 09:06:50"},{"current_amount_paise":49900,"current_amount_rupees":"499.00","frequency_days":7,"id":3,"last_paid_date":"2026-12-11","merchant":"FocusCraft Pro","merchant_key":"focuscraft pro","next_expected_date":"2027-01-10","notes":"Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.","previous_amount_paise":200,"previous_amount_rupees":"2.00","status":"trial_trap","updated_at":"2026-12-31 09:06:50"},{"current_amount_paise":1200000,"current_amount_rupees":"12000.00","frequency_days":31,"id":4,"last_paid_date":"2026-12-01","merchant":"House Rent","merchant_key":"house rent","next_expected_date":"2027-01-01","notes":"Essential bill (matched keyword 'rent') \u2014 not flagged as a subscription trap.","previous_amount_paise":1200000,"previous_amount_rupees":"12000.00","status":"essential","updated_at":"2026-12-31 09:06:50"},{"current_amount_paise":14900,"current_amount_rupees":"149.00","frequency_days":31,"id":5,"last_paid_date":"2026-12-05","merchant":"Netflix","merchant_key":"netflix","next_expected_date":"2027-01-05","notes":"6 monthly charges about every 31 days for ~Rs 149.00.","previous_amount_paise":14900,"previous_amount_rupees":"149.00","status":"subscription","updated_at":"2026-12-31 09:06:50"},{"current_amount_paise":17900,"current_amount_rupees":"179.00","frequency_days":31,"id":6,"last_paid_date":"2026-12-12","merchant":"Spotify","merchant_key":"spotify","next_expected_date":"2027-01-12","notes":"Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.","previous_amount_paise":11900,"previous_amount_rupees":"119.00","status":"price_hike","updated_at":"2026-12-31 09:06:50"},{"current_amount_paise":29900,"current_amount_rupees":"299.00","frequency_days":31,"id":7,"last_paid_date":"2026-12-18","merchant":"ZyloSync App","merchant_key":"zylosync app","next_expected_date":"2027-01-18","notes":"Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.","previous_amount_paise":9900,"previous_amount_rupees":"99.00","status":"suspicious","updated_at":"2026-12-31 09:06:50"}]

  HTTP 200
  ```
- **What to look for:** `HTTP 200` and a JSON list containing all `7` tracked merchants (`Airtel Broadband`, `BESCOM Electricity`, `FocusCraft Pro`, `House Rent`, `Netflix`, `Spotify`, `ZyloSync App`).
- **If it fails:** An empty list `[]` means `GET /analyze` has not been run after uploading transactions.

### GET /subscriptions?status=price_hike

- **What it does:** Filters persisted subscriptions by exact status (for example `price_hike`, `trial_trap`, `suspicious`, `subscription`, or `essential`).
- **Why we run it:** Run when drilling into one alert category or checking a specific status bucket.
- **How it helps:** Isolates targeted issues (such as price hikes) quickly; unknown status values like `?status=invalid_status` deterministically return `HTTP 200` with `[]`.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" "http://127.0.0.1:5000/subscriptions?status=price_hike"
  ```
- **Real output:**
  ```text
  [{"current_amount_paise":17900,"current_amount_rupees":"179.00","frequency_days":31,"id":6,"last_paid_date":"2026-12-12","merchant":"Spotify","merchant_key":"spotify","next_expected_date":"2027-01-12","notes":"Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.","previous_amount_paise":11900,"previous_amount_rupees":"119.00","status":"price_hike","updated_at":"2026-12-31 09:06:50"}]

  HTTP 200
  ```
- **What to look for:** `HTTP 200` and a 1-item list showing `Spotify` with `previous_amount_paise: 11900` (`"119.00"`) and `current_amount_paise: 17900` (`"179.00"`).
- **If it fails:** Always quote URLs containing `?` in PowerShell, and check the spelling of the status value.

### GET /alerts

- **What it does:** Returns generated trap alerts (`price_hike`, `trial_trap`, `suspicious`), optionally filtered with `?unread_only=true`.
- **Why we run it:** Run after `GET /analyze` to see which merchants require user attention.
- **How it helps:** Surfaces only actionable warnings while keeping essential bills and steady subscriptions out of alert noise.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" "http://127.0.0.1:5000/alerts?unread_only=true"
  ```
- **Real output:**
  ```text
  [{"alert_type":"suspicious","created_at":"2026-12-31 09:06:50","id":3,"is_read":false,"merchant":"ZyloSync App","merchant_key":"zylosync app","message":"Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00."},{"alert_type":"price_hike","created_at":"2026-12-31 09:06:50","id":2,"is_read":false,"merchant":"Spotify","merchant_key":"spotify","message":"Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00."},{"alert_type":"trial_trap","created_at":"2026-12-31 09:06:50","id":1,"is_read":false,"merchant":"FocusCraft Pro","merchant_key":"focuscraft pro","message":"Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11."}]

  HTTP 200
  ```
- **What to look for:** `HTTP 200` and `3` unread alerts (`ZyloSync App`, `Spotify`, `FocusCraft Pro`), each with `"is_read":false` and a plain-English `message`.
- **If it fails:** Passing an invalid boolean like `?unread_only=maybe` returns `HTTP 400`; use `true` or `false` (or omit the query param for all alerts).

### POST /whitelist

- **What it does:** Saves or updates a merchant in `essential_whitelist` so future analyses treat it as an essential payment.
- **Why we run it:** Run when the user marks a recurring charge as intentional and essential.
- **How it helps:** Protects user-approved merchants from trap flags and clears stale alerts on the next analysis run.
- **Command:**
  ```powershell
  $wlFile = Join-Path $env:TEMP "whitelist.json"
  '{"merchant": "Spotify", "category": "music"}' | Set-Content -Path $wlFile -Encoding Ascii
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -H "Content-Type: application/json" --data-binary "@$wlFile" http://127.0.0.1:5000/whitelist
  ```
- **Real output:**
  ```text
  {"added_at":"2026-12-31 09:06:50","category":"music","id":1,"merchant":"Spotify","merchant_key":"spotify"}

  HTTP 201
  ```
- **What to look for:** `HTTP 201`, `"merchant":"Spotify"`, `"merchant_key":"spotify"`, and `"category":"music"`.
- **If it fails:** `HTTP 400` means the JSON body was malformed or `merchant` was empty; saving the JSON payload to a temp `.json` file and passing `--data-binary "@$wlFile"` avoids PowerShell quote-stripping issues.

### GET /analyze (after whitelisting)

- **What it does:** Re-runs detection after adding `Spotify` to `essential_whitelist` and updates stored subscriptions and alerts.
- **Why we run it:** Run immediately after `POST /whitelist` so the stored labels and alert list reflect the updated whitelist.
- **How it helps:** Confirms that whitelisting actually changes classification and clears stale alerts.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/analyze
  ```
- **Real output:**
  ```text
  {"alerts_active":2,"alerts_created":0,"analyzed_at":"2026-12-31T09:06:50.735792+00:00","counts_by_status":{"essential":4,"not_enough_data":4,"not_subscription":5,"price_hike":0,"subscription":1,"suspicious":1,"trial_trap":1},"merchants_analyzed":16,"subscriptions_saved":7,"transactions_analyzed":106}

  HTTP 200
  ```
- **What to look for:** `HTTP 200`, `"essential":4` (up from `3`), `"price_hike":0` (down from `1`), and `"alerts_active":2` (down from `3`).
- **If it fails:** Confirm `POST /whitelist` returned `HTTP 201` against the same running server and `DB_PATH`.

### Not available yet (API filters)

- **Upcoming-renewals filter on `GET /subscriptions`** (for example `?upcoming_days=7`): **Not available yet.** `backend/routes/api.py` and `backend/services/storage.py` currently support only `?status=` filtering; `next_expected_date` is returned on each subscription item, but date-window filtering is not implemented yet.

## 6. Error cases (curl.exe)

### Analyze before any upload (empty database)

- **What it does:** Calls `GET /analyze` on a brand-new temporary database before any CSV has been uploaded.
- **Why we run it:** Verifies the server handles an empty database gracefully without crashing.
- **How it helps:** Confirms clean `200` zero-count behavior rather than a `500` error on fresh installations.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/analyze
  ```
- **Real output:**
  ```text
  {"alerts_active":0,"alerts_created":0,"analyzed_at":"2026-12-31T09:06:49.682589+00:00","counts_by_status":{"essential":0,"not_enough_data":0,"not_subscription":0,"price_hike":0,"subscription":0,"suspicious":0,"trial_trap":0},"merchants_analyzed":0,"subscriptions_saved":0,"transactions_analyzed":0}

  HTTP 200
  ```
- **What to look for:** `HTTP 200` with `0` for `transactions_analyzed`, `merchants_analyzed`, `subscriptions_saved`, `alerts_created`, and `alerts_active`.
- **If it fails:** If counts are non-zero, your server is using a database file that already contains uploaded rows; start with a fresh `$env:DB_PATH`.

### Bad CSV (per-row validation errors)

- **What it does:** Uploads a CSV containing an invalid date, an empty merchant, and a negative amount.
- **Why we run it:** Tests that strict CSV validation reports exact 1-based row numbers and aborts the entire upload.
- **How it helps:** Guarantees bad data never enters SQLite partially (`policy: all_or_nothing`).
- **Command:**
  ```powershell
  $badCsv = Join-Path $env:TEMP "bad_sample.csv"
  @(
    "date,merchant,amount,payment_type"
    "2026/07/05,Netflix,149.00,UPI"
    "2026-08-05,,149.00,UPI"
    "2026-09-05,Netflix,-50.00,UPI"
  ) | Set-Content -Path $badCsv -Encoding Ascii
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -F "file=@$badCsv" http://127.0.0.1:5000/upload
  ```
- **Real output:**
  ```text
  {"error":"CSV validation failed; no rows were imported.","errors":[{"field":"date","reason":"Invalid date '2026/07/05': expected strict YYYY-MM-DD format.","row":2},{"field":"merchant","reason":"Merchant must not be empty.","row":3},{"field":"amount","reason":"Invalid amount '-50.00': amount must be positive.","row":4}],"policy":"all_or_nothing"}

  HTTP 400
  ```
- **What to look for:** `HTTP 400`, `"policy":"all_or_nothing"`, and `errors` listing rows `2` (`date`), `3` (`merchant`), and `4` (`amount`).
- **If it fails:** Confirm the temp CSV file was written cleanly and the server is running on port `5000`.

### Missing file field

- **What it does:** Sends `POST /upload` without attaching a multipart `file` field.
- **Why we run it:** Verifies missing-upload requests return a structured `400` error instead of a `500` crash.
- **How it helps:** Gives callers an explicit error message naming the required `file` form field.
- **Command:**
  ```powershell
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST http://127.0.0.1:5000/upload
  ```
- **Real output:**
  ```text
  {"error":"Missing file upload under form field 'file'.","errors":[{"field":"file","reason":"Multipart form field 'file' is required.","row":1}],"policy":"all_or_nothing"}

  HTTP 400
  ```
- **What to look for:** `HTTP 400` and `"Missing file upload under form field 'file'."`.
- **If it fails:** Check that you used `-X POST` (a `GET /upload` returns `405 Method not allowed`).

### Wrong file type (binary non-UTF-8 file)

- **What it does:** Uploads binary PNG header bytes instead of a UTF-8 CSV file.
- **Why we run it:** Verifies non-CSV binary files are rejected cleanly with `HTTP 400`.
- **How it helps:** Prevents binary files from crashing the CSV parser. *(Note: SubGuard does not enforce MIME type or filename extensions explicitly yet; binary files fail UTF-8 decoding with `400`, and non-CSV UTF-8 text files fail required-column header validation with `400`.)*
- **Command:**
  ```powershell
  $pngFile = Join-Path $env:TEMP "not_a_csv.png"
  [System.IO.File]::WriteAllBytes($pngFile, [byte[]](0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0xFF, 0xFE))
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -F "file=@$pngFile" http://127.0.0.1:5000/upload
  ```
- **Real output:**
  ```text
  {"error":"Uploaded file must be UTF-8 encoded CSV.","errors":[{"field":"file","reason":"Unable to decode file as UTF-8: 'utf-8' codec can't decode byte 0x89 in position 0: invalid start byte","row":1}],"policy":"all_or_nothing"}

  HTTP 400
  ```
- **What to look for:** `HTTP 400` and `"Uploaded file must be UTF-8 encoded CSV."`.
- **If it fails:** Ensure `$pngFile` was created with raw bytes (`WriteAllBytes`) before running `curl.exe`.

### Empty whitelist merchant

- **What it does:** Sends `POST /whitelist` with an empty `merchant` string.
- **Why we run it:** Confirms blank merchant names cannot pollute `essential_whitelist`.
- **How it helps:** Prevents empty whitelist entries from breaking merchant protection logic.
- **Command:**
  ```powershell
  $badWl = Join-Path $env:TEMP "bad_whitelist.json"
  '{"merchant": "", "category": "music"}' | Set-Content -Path $badWl -Encoding Ascii
  curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -H "Content-Type: application/json" --data-binary "@$badWl" http://127.0.0.1:5000/whitelist
  ```
- **Real output:**
  ```text
  {"error":"Field 'merchant' must be a non-empty string."}

  HTTP 400
  ```
- **What to look for:** `HTTP 400` and `{"error":"Field 'merchant' must be a non-empty string."}`.
- **If it fails:** Check that `-H "Content-Type: application/json"` is included so Flask parses the JSON payload.

### Not available yet (upload limits)

- **Oversized file rejection (`HTTP 413 Payload Too Large`):** **Not available yet.** `backend/app.py` does not currently set Flask's `MAX_CONTENT_LENGTH` limit, so oversized upload rejection is not enforced yet.

## 7. Git commands used (safe versions only)

> **Strict rule:** Never run `git add .` and never force-push (`git push --force`). Always inspect what changed and stage one explicit file at a time.

### Check working tree status

- **What it does:** Shows modified and untracked status for specific paths (or run plain `git status` for the entire repository).
- **Why we run it:** Run before staging any file and after running scripts to confirm no unintended files were modified.
- **How it helps:** Prevents accidentally staging temporary files, local databases, or unrelated edits.
- **Command:**
  ```powershell
  git status --short README.md backend/ tests/
  ```
- **Real output:**
  ```text
   M README.md
  ?? backend/
  ?? tests/
  ```
- **What to look for:** Only the exact files and folders you expect to see changed or untracked.
- **If it fails:** Confirm you are inside the repository root and that `git` is installed on `PATH`.

### View recent commit history

- **What it does:** Prints the latest five commits in compact one-line format.
- **Why we run it:** Run before committing or writing documentation to verify the current branch history.
- **How it helps:** Confirms you are on the expected branch and commit baseline.
- **Command:**
  ```powershell
  git log -n 5 --oneline
  ```
- **Real output:**
  ```text
  0dbeb50 docs: update README.md
  9c55ca3 Initial commit
  ```
- **What to look for:** Clean commit hashes and concise commit messages on your active branch.
- **If it fails:** Make sure you are inside the git working directory.

### Stage and commit one file only (when ready to commit)

- **What it does:** Stages exactly one file, verifies what is staged, and commits only that file.
- **Why we run it:** Use whenever committing reviewed work (never use `git add .`, and never force-push).
- **How it helps:** Keeps every commit small, auditable, and free of accidental untracked files.
- **Command:**
  ```powershell
  git add docs/COMMANDS_GUIDE.md
  git diff --cached --stat
  git commit -m "docs: add SubGuard commands guide"
  ```
- **Real output:**
  ```text
  (Run only after review — git diff --cached --stat shows only the single staged file, and git commit prints the new commit hash and summary.)
  ```
- **What to look for:** Only `1 file changed` in `git diff --cached --stat` before running `git commit`.
- **If it fails:** If more than one file appears in `git diff --cached --stat`, unstage with `git reset HEAD <extra-file>` before committing.

## 8. Safe-to-publish check

### Scan documentation before publishing

- **What it does:** Scans a Markdown document for accidental local Windows user paths, credential keywords, or local environment file references using regex patterns.
- **Why we run it:** Run on any public report or guide before sharing or committing.
- **How it helps:** Catches leaked user directories, credentials, or private paths before they enter version control. *(Add your own personal name or organization name to `$patterns` when scanning locally.)*
- **Command:**
  ```powershell
  $patterns = @("[A-Z]:\\U[s]ers\\", "U[s]ers\\", "[s]ecret", "[t]oken", "a[p]i_key", "\.e[n]v")
  $hits = @(Select-String -Path "docs\COMMANDS_GUIDE.md" -Pattern $patterns)
  "Matches: $($hits.Count)"
  ```
- **Real output:**
  ```text
  Matches: 0
  ```
- **What to look for:** `Matches: 0`. Zero matches means none of the checked local path prefixes, credential markers, or local config filenames appear anywhere in the file.
- **If it fails:** Print `$hits` to inspect exact line numbers, replace any absolute path with a relative path or remove the flagged string, and re-run the scan until `Matches: 0`.

## 9. 60-second demo run

Run command 1 in Terminal A, then run commands 2 through 8 in Terminal B from the project root:

1. **Terminal A — start the server on a fresh temporary database**
   - *Say:* "I am starting the SubGuard API locally against a clean temporary SQLite database; SubGuard only reads uploaded CSVs and never connects to a bank."
   ```powershell
   $env:DB_PATH = Join-Path $env:TEMP "subguard_60s_demo.db"; .\.venv\Scripts\python.exe -m backend.app
   ```
2. **Terminal B — verify server health**
   - *Say:* "First, a quick health check confirms the API is live on port 5000."
   ```powershell
   curl.exe -sS http://127.0.0.1:5000/health
   ```
3. **Upload the synthetic sample statement**
   - *Say:* "Next, I upload a 6-month synthetic CSV of 106 transactions; amounts are parsed as exact integer paise."
   ```powershell
   curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -F "file=@data/sample/transactions_clean.csv" http://127.0.0.1:5000/upload
   ```
4. **Run detection**
   - *Say:* "Now `/analyze` runs the rule engine and finds 7 tracked recurring merchants and 3 alerts: a price hike, a free-trial trap, and a suspicious jump."
   ```powershell
   curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/analyze
   ```
5. **Filter price hikes**
   - *Say:* "Filtering `/subscriptions?status=price_hike` shows Spotify jumped from Rs 119.00 to Rs 179.00 (+50.42%) with the exact math and next expected date."
   ```powershell
   curl.exe -sS -w "`nHTTP %{http_code}`n" "http://127.0.0.1:5000/subscriptions?status=price_hike"
   ```
6. **Inspect unread alerts**
   - *Say:* "The `/alerts` endpoint lists only the 3 actionable warnings while protecting rent, electricity, and broadband as essentials."
   ```powershell
   curl.exe -sS -w "`nHTTP %{http_code}`n" "http://127.0.0.1:5000/alerts?unread_only=true"
   ```
7. **Whitelist Spotify as essential**
   - *Say:* "If the user approves Spotify as essential, they can add it to the whitelist."
   ```powershell
   $wlFile = Join-Path $env:TEMP "demo_wl.json"; '{"merchant": "Spotify", "category": "music"}' | Set-Content -Path $wlFile -Encoding Ascii; curl.exe -sS -w "`nHTTP %{http_code}`n" -X POST -H "Content-Type: application/json" --data-binary "@$wlFile" http://127.0.0.1:5000/whitelist
   ```
8. **Re-run analysis to show the whitelist effect**
   - *Say:* "Re-running `/analyze` moves Spotify to `essential` and automatically clears its stale alert, dropping active alerts from 3 to 2."
   ```powershell
   curl.exe -sS -w "`nHTTP %{http_code}`n" http://127.0.0.1:5000/analyze
   ```

## 10. Troubleshooting table

Problem | Cause | Fix
--- | --- | ---
Bare `pytest` fails with `ModuleNotFoundError` or missing packages | PowerShell invokes system Python's `pytest` instead of `.venv`. | Always run `.\.venv\Scripts\python.exe -m pytest -v` from the project root.
`curl` prompts for `Uri` or rejects `-F` / `-X` flags | In Windows PowerShell 5.1, `curl` is a built-in alias for `Invoke-WebRequest`. | Always type `curl.exe` explicitly instead of `curl`.
JSON POST returns `400` or `curl: (3) URL rejected` in PowerShell | PowerShell strips double quotes or misinterprets backslash escapes in inline `-d` strings. | Write the JSON to a temp file (`'{"merchant": "Spotify"}' \| Set-Content -Path $wlFile -Encoding Ascii`) and pass `--data-binary "@$wlFile"`.
Server fails to start with port already in use (`WinError 10048`) | Another Flask process or local service is already bound to port `5000`. | Press `Ctrl+C` in the older server terminal, or set `$env:FLASK_PORT = "5050"` before starting.
CSV upload fails with `Unable to decode file as UTF-8` or header error | The file was saved as UTF-16 or Windows-1252, or has non-standard headers/bom issues. | Re-save the CSV as UTF-8 with required headers (`date` or `txn_date`, `merchant`, `amount`, `payment_type`); UTF-8 BOM is stripped automatically.
`sqlite3.OperationalError: database is locked` | Another server instance or SQLite viewer holds an open write lock on the same `.db` file. | Close extra server terminals or DB viewers, or set `$env:DB_PATH` to a fresh file under `$env:TEMP`.
`GET /analyze` returns all zeros ("no uploads yet") | The `transactions` table in the active `DB_PATH` is empty (no CSV uploaded yet, or `DB_PATH` differs from where you uploaded). | Upload a CSV with `POST /upload`, confirm `HTTP 201` with `rows_inserted > 0`, then call `GET /analyze`.
