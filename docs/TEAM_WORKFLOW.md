# SubGuard Team Workflow

This guide explains how several developers can work on SubGuard at the same time without breaking `main` or overwriting each other's work.

---

## 1. Branch strategy

`main` is the stable, always-working branch. All work happens on short-lived branches and enters `main` only through a reviewed Pull Request.

```text
main
├── feat/dashboard
├── feat/transaction-import
├── feat/subscription-detection
├── feat/price-detection
├── feat/essential-protection
├── fix/csv-validation
└── docs/project-documentation
```

| Prefix | Use for | Example |
|---|---|---|
| `feat/` | New features or enhancements | `feat/dashboard-renewal-filter` |
| `fix/` | Bug fixes | `fix/csv-validation-bom` |
| `docs/` | Documentation only | `docs/project-documentation` |
| `test/` | Tests only | `test/price-hike-edge-cases` |
| `chore/` | Tooling, CI, dependencies | `chore/bump-vite` |

Personal branches may include a name or topic, e.g. `feat/<your-name>-renewal-filter`.

### Rules

1. `main` is the stable branch.
2. Nobody pushes directly to `main`.
3. Every feature gets its own branch.
4. Every feature enters `main` through a Pull Request.
5. At least one teammate review is required.
6. CI checks must pass before merging.
7. Use **Squash and Merge**.
8. Never use `git push --force` on shared branches.
9. Never rewrite shared Git history (`git rebase` / `git reset --hard` on pushed shared branches).
10. Never use `git add .` blindly. Stage specific files after checking `git status`.

---

## 2. Module ownership

Each module has one owner who reviews changes to it. Ownership is by **role**; assign a teammate to each role in your team tracker (names are intentionally not hard-coded here).

| Module | Responsibility | Owned paths |
|---|---|---|
| Frontend Dashboard | React UI, pages, components, charts | `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/index.css`, `frontend/tailwind.config.js` |
| Frontend Data Layer | API client, formatting, shared state | `frontend/src/services/`, `frontend/src/context/` |
| Transaction Processing | CSV import, validation, cleaning | `backend/services/csv_validation.py`, `backend/engine/normalize.py`, `frontend/src/components/ImportCsvModal.jsx` |
| Subscription Detection | Recurring payment identification | `backend/engine/recurrence.py`, `backend/engine/trial_trap.py` |
| Price Detection | Price increase and suspicious jump analysis | `backend/engine/price_hike.py`, suspicious rules in `backend/engine/pipeline.py` |
| Essential Protection | Trusted merchant classification | `backend/engine/essentials.py`, `essentials` section of `config/settings.yaml` |
| Backend / API | Flask routes, services, DB | `backend/app.py`, `backend/routes/api.py`, `backend/services/storage.py`, `backend/services/analysis.py`, `backend/db.py` |
| Shared Contracts | Cross-module data schemas | `backend/schemas.py` (**Integration Owner**) |
| QA / Testing | Automated tests and evaluation | `tests/`, `scripts/evaluate.py`, `data/sample/`, `data/answer_key/` |
| Documentation | README and technical docs | `README.md`, `docs/` |
| CI / Repo tooling | Workflows, templates, dependencies | `.github/`, `requirements*.txt`, `frontend/package.json` (**Integration Owner**) |

### Integration Owner

Assign **one** Integration Owner. They:

- Own `backend/schemas.py`, `backend/engine/pipeline.py` (rule precedence), `config/settings.yaml`, and `.github/`.
- Review any PR that changes shared contracts, API response shapes, thresholds, or dependencies.
- Decide merge order when PRs conflict.

### Ownership rules

- Two developers must not edit the same core file at the same time. Announce in the team chat or issue before touching a file you don't own.
- The project has no `main.py`. The equivalent shared entry points are `backend/app.py` and `backend/routes/api.py`. Avoid parallel edits there; add logic in `backend/services/` or `backend/engine/` instead.
- Keep Flask routes thin. No SQL, loops, or detection math in route handlers (enforced by `tests/test_api.py`).
- Detection modules in `backend/engine/` must never import Flask or SQLite.
- Integrate through the contracts in `backend/schemas.py`, not by reaching into another module's internals.

---

## 3. Shared schema contracts (`backend/schemas.py`)

All modules exchange data using these contracts. They use standard-library `dataclasses` (Pydantic is not a dependency). Money is never a `float`: amounts are validated with `Decimal` and stored as exact integer paise.

| Contract | Required fields | Optional fields |
|---|---|---|
| `Transaction` | `date` (`YYYY-MM-DD`), `merchant` (str), `amount` (rupee string, e.g. `"149.00"`), `payment_method` (str) | `transaction_id` (str), `category` (str) |
| `Subscription` | `merchant`, `amount`, `billing_frequency` (`weekly`/`monthly`/`yearly`/`variable`/`unknown`), `status` | `subscription_id`, `next_renewal` (`YYYY-MM-DD`) |
| `SuspiciousPayment` | `merchant`, `risk_level` (`low`/`medium`/`high`), `detection_reason`, `status` | `transaction_id` |
| `EssentialPayment` | `merchant` | `category`, `is_essential` (bool, default `True`) |

### Usage

```python
from backend.schemas import Transaction, SchemaValidationError

try:
    tx = Transaction.from_dict({
        "date": "2026-07-05",
        "merchant": "Netflix",
        "amount": "149.00",
        "payment_method": "UPI AutoPay",
    })
    tx.amount_paise   # 14900 (int)
    tx.to_dict()      # JSON-safe dict with the contract fields
except SchemaValidationError as exc:
    exc.errors        # [{"field": "date", "reason": "..."}]
```

- **Return values:** `from_dict()` returns a frozen dataclass; `to_dict()` returns a JSON-serializable dict containing exactly the contract fields.
- **Error handling:** invalid input raises `SchemaValidationError` (a `ValueError`) listing **every** failing field at once.
- **API adapters:** `Transaction.from_api_record()`, `Subscription.from_api_record()`, `SuspiciousPayment.from_alert_record()`, and `EssentialPayment.from_whitelist_record()` convert existing REST API payloads into contracts. `tests/test_schemas.py` verifies they accept the live API output.

### Compatibility note

The existing REST responses (`/transactions`, `/subscriptions`, `/alerts`, `/whitelist`) are **unchanged** and still use their original field names (`txn_date`, `payment_type`, `amount_paise`, `current_amount_paise`, `next_expected_date`, ...). The contracts sit on top of those responses through the adapters. Changing an API response shape requires:

1. A PR that updates `backend/schemas.py`, the adapter, `tests/test_schemas.py`, and `frontend/src/services/`.
2. A description of the change in the PR.
3. Review by the Integration Owner.

---

## 4. Daily Git workflow

### Step 1: Update local main

```bash
git checkout main
git pull origin main
```

### Step 2: Create feature branch

```bash
git checkout -b feat/your-name-feature
```

### Step 3: Activate virtual environment

Windows:

```bash
.venv\Scripts\activate
```

Linux/macOS:

```bash
source .venv/bin/activate
```

First time only, create it with `python -m venv .venv` (Windows) or `python3 -m venv .venv` (Linux/macOS).

### Step 4: Install dependencies

```bash
pip install -r requirements.txt
```

To run the same lint check as CI, also install the dev tools:

```bash
pip install -r requirements-dev.txt
```

If you work on the frontend:

```bash
cd frontend
npm ci --include=dev
```

### Step 5: Test changes

```bash
pytest
```

Before opening a PR, run the full set of CI checks locally:

```bash
python -m pytest -q
python scripts/evaluate.py --strict
ruff check backend/ scripts/ tests/ --select=E9,F63,F7,F82
cd frontend && npm run build
```

### Step 6: Commit specific files

```bash
git status
git add path/to/changed_file.py
git commit -m "feat: describe your change"
```

Commit message prefixes: `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `refactor:`.

### Step 7: Push feature branch

```bash
git push -u origin feat/your-name-feature
```

### Step 8: Create Pull Request

- Explain the changes (the PR template guides you).
- Include testing results.
- Request teammate review (the module owner, plus the Integration Owner for shared files).
- Wait for CI.
- Merge using **Squash and Merge**.

**Never push directly to `main`.**

### Keeping your branch up to date

If `main` moved while you worked, merge it into your branch (do not rebase a branch others are using):

```bash
git checkout main
git pull origin main
git checkout feat/your-name-feature
git merge main
```

Resolve conflicts, re-run tests, then push normally (no `--force`).

---

## 5. Coding standards

- **Python:** follow the existing style (type hints, docstrings, `from __future__ import annotations`). CI blocks syntax errors and undefined names with `ruff`.
- **Money:** integer paise only. Parse rupee strings with `Decimal`. Never use `float` for amounts.
- **SQL:** parameterized queries only, kept inside `backend/services/`.
- **Thresholds:** keep them in `config/settings.yaml`, never hard-coded in `backend/engine/`.
- **Frontend:** reuse components in `frontend/src/components/` and the API client in `frontend/src/services/api.js`; don't call `fetch` directly from pages.
- **Tests:** every bug fix or rule change needs a test in `tests/`. Use synthetic data only.

---

## 6. Dependency management

| File | Purpose |
|---|---|
| `requirements.txt` | Runtime + test dependencies (`Flask`, `PyYAML`, `python-dotenv`, `pytest`) with compatible version ranges |
| `requirements-dev.txt` | Dev/CI-only tools (`ruff`) |
| `frontend/package.json` + `frontend/package-lock.json` | Frontend dependencies (lockfile is committed; use `npm ci`) |

Rules:

- Add a dependency only when it's needed, and explain why in the PR.
- Add it to the right file with a version range (e.g. `name>=X.Y,<X+1`).
- Never generate `requirements.txt` with `pip freeze` from a polluted or global environment.
- Commit `frontend/package-lock.json` whenever `package.json` changes.
- Verify a clean install in a fresh virtual environment before merging dependency changes.

> **Note on `NODE_ENV=production`:** if your machine sets `NODE_ENV=production` globally, `npm install` / `npm ci` silently skips devDependencies (Vite, Tailwind) and the build fails. Always use `npm ci --include=dev`.

---

## 7. Environment configuration

1. Copy the template: `Copy-Item .env.example .env` (Windows) or `cp .env.example .env`.
2. Adjust values locally. `.env` is in `.gitignore` and must never be committed.
3. Validate your settings:

   ```bash
   python -c "from backend.schemas import validate_environment; print(validate_environment())"
   ```

| Variable | Read by | Default | Notes |
|---|---|---|---|
| `FLASK_HOST` | `backend/app.py` | `127.0.0.1` | |
| `FLASK_PORT` | `backend/app.py` | `5000` | Must be 1–65535 |
| `FLASK_DEBUG` | `backend/app.py` | `0` | `0`/`1` |
| `DB_PATH` / `DATABASE_PATH` | `backend/db.py` | `data/subguard.db` | `DB_PATH` takes priority. Point it at a temp file for experiments. |
| `FLASK_ENV` | `validate_environment()` | `development` | `development` / `testing` / `production` |
| `CONFIG_PATH` | `validate_environment()` only | `config/settings.yaml` | Informational: the engine always loads `config/settings.yaml` today |
| `SECRET_KEY` | `validate_environment(require_secret_key=True)` | empty | Not used by the current local app; required only for future hosted deployments |

Never commit API keys, tokens, `.env` files, or `*.db` files.

---

## 8. GitHub branch protection (manual setup required)

Branch protection is a **GitHub repository setting**. No local Git command or file in this repo can turn it on. An admin must configure it:

1. Open **GitHub → repository → Settings → Branches** (or **Rules → Rulesets**).
2. Add a rule for branch name pattern `main`.
3. Enable:
   - **Require a pull request before merging**
     - Required approvals: **1**
     - Dismiss stale approvals when new commits are pushed
   - **Require status checks to pass before merging**
     - Require branches to be up to date before merging
     - Required checks (they appear after CI has run once on a PR): `Backend (Python 3.12)`, `Backend (Python 3.14)`, `Frontend build`
   - **Require conversation resolution before merging**
   - **Do not allow bypassing the above settings**
   - **Block force pushes** and **Restrict deletions**
4. In **Settings → General → Pull Requests**: allow only **Squash merging**, and enable **Automatically delete head branches**.

Optional: create a `.github/CODEOWNERS` file once real GitHub usernames are agreed, so module owners are requested as reviewers automatically.

### Verify protection is active

```bash
gh api repos/<owner>/<repo>/branches/main/protection
```

`HTTP 404 "Branch not protected"` means it is **not** configured yet.
