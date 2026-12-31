# SubGuard (Subscription-Trap Firewall)

> **Status:** Pre-scaffold (docs only — only `README.md` and `LICENSE` are committed so far). Once Step 0 files are added, progress will be tracked in `PROJECT_STATUS.md`.

SubGuard scans an uploaded CSV of transactions (`date`, `merchant`, `amount`, `payment_type`) to warn about recurring charges, price hikes, free-trial traps, and suspicious recurring jumps. It acts strictly as an early-warning layer—it does **not** block payments and has **no** real bank or UPI integration. All data used is synthetic.

## Setup (Virtual Environment)

Requires Python 3.10+. Run from the repository root once the Step 0 files (`requirements.txt`, `.env.example`, `backend/app.py`) are added.

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
If activation is blocked by PowerShell policy, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or invoke `.\.venv\Scripts\python.exe` directly.

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Run the backend (Step 0)

Run from the repository root with your virtual environment active:

```bash
python -m backend.app
```

Check the health route:

```bash
# macOS / Linux
curl http://127.0.0.1:5000/health
```

```powershell
# Windows (PowerShell 5.1 — `curl` aliases Invoke-WebRequest)
curl.exe http://127.0.0.1:5000/health
```

## Project Layout

Planned structure (currently only `README.md` and `LICENSE` exist in this repo):

```text
SubGuard/
├── README.md                  # What it is, how to run, limitations
├── PROJECT_STATUS.md          # Done / In progress / Blocked (planned)
├── requirements.txt
├── .env.example               # No real secrets committed
├── .gitignore                 # .venv, *.db, __pycache__, .env
├── LICENSE                    # MIT License
├── config/
│   └── settings.yaml          # Thresholds, gap windows, essential keywords (stub)
├── data/
│   ├── sample/                # Demo CSVs (clean, messy, edge cases)
│   └── answer_key/            # Expected labels for planted cases
├── scripts/                   # Data generation & evaluation scripts (upcoming)
├── backend/
│   ├── app.py                 # Flask entry point + /health route
│   ├── db.py                  # SQLite connection + schema setup (stub)
│   ├── routes/                # upload, analyze, subscriptions, whitelist (stub)
│   ├── services/              # CSV validation, saving results (stub)
│   └── engine/                # Detection core (no Flask, no DB imports)
│       ├── normalize.py       # Clean merchant names (stub)
│       ├── recurrence.py      # Gap and regularity checks (stub)
│       ├── price_hike.py      # Price hike & recurring jump checks (stub)
│       ├── trial_trap.py      # Trial trap checks (stub)
│       ├── essentials.py      # Essential-merchant whitelist logic (stub)
│       └── pipeline.py        # Runs all rules, returns labels + reasons (stub)
├── frontend/                  # Plain HTML/CSS/JS + Chart.js UI (upcoming)
│   └── static/
│       ├── css/
│       └── js/
├── tests/                     # Pytest test suite (upcoming)
│   └── fixtures/
└── docs/                      # Architecture, limitations, demo script, screenshots
    └── screenshots/
```

## Limitations

- Works only on uploaded CSV files (synthetic data only — do **not** upload real bank or UPI statements).
- Does **not** connect to real bank or UPI accounts.
- Only warns—does **not** block or cancel payments.
- Rule-based checks may produce false positives or false negatives on irregular or noisy transactions.

## License

Licensed under the MIT License. See [LICENSE](LICENSE).