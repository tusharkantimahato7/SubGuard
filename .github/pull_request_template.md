## Description

What does this PR change, and why?

Closes #

## Changes

-

## Module(s) touched

- [ ] Frontend dashboard (`frontend/`)
- [ ] Transaction import / CSV validation (`backend/services/csv_validation.py`)
- [ ] Detection engine (`backend/engine/`)
- [ ] Backend / API (`backend/routes/`, `backend/services/`, `backend/app.py`, `backend/db.py`)
- [ ] Shared schemas (`backend/schemas.py`)
- [ ] Config / thresholds (`config/settings.yaml`)
- [ ] Tests (`tests/`)
- [ ] Documentation (`README.md`, `docs/`)

## Testing

- [ ] Backend tests passed: `python -m pytest -q`
- [ ] Evaluation passed: `python scripts/evaluate.py --strict`
- [ ] Frontend build passed: `npm ci --include=dev && npm run build` (in `frontend/`)
- [ ] Relevant functionality tested manually (describe below)

Test notes / output:

```text

```

## Checklist

- [ ] No unrelated files modified.
- [ ] No secrets committed (`.env`, keys, tokens, database files).
- [ ] Documentation updated if necessary.
- [ ] Shared schemas respected (`backend/schemas.py`); any API response change is described above.
- [ ] Money stays in integer paise (no `float` amounts).
- [ ] New dependencies are added to `requirements.txt` / `requirements-dev.txt` / `frontend/package.json` and explained above.
