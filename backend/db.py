"""SQLite connection and schema management for SubGuard.

All monetary columns store exact positive integer paise (never floating-point
rupees), matching backend/engine/ rules.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT_DIR / "data" / "subguard.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    txn_date DATE NOT NULL,
    merchant TEXT NOT NULL,
    merchant_key TEXT NOT NULL DEFAULT '',
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    payment_type TEXT NOT NULL,
    occurrence_index INTEGER NOT NULL DEFAULT 1 CHECK (occurrence_index >= 1),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (txn_date, merchant_key, amount_paise, payment_type, occurrence_index)
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_key TEXT UNIQUE NOT NULL,
    merchant TEXT UNIQUE NOT NULL,
    previous_amount_paise INTEGER CHECK (previous_amount_paise IS NULL OR previous_amount_paise > 0),
    current_amount_paise INTEGER NOT NULL CHECK (current_amount_paise > 0),
    frequency_days INTEGER,
    last_paid_date DATE NOT NULL,
    next_expected_date DATE,
    status TEXT NOT NULL,
    notes TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS essential_whitelist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_key TEXT UNIQUE,
    merchant TEXT UNIQUE NOT NULL,
    category TEXT,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_key TEXT NOT NULL,
    merchant TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (merchant_key, alert_type)
);

CREATE INDEX IF NOT EXISTS idx_transactions_txn_date
    ON transactions (txn_date);
CREATE INDEX IF NOT EXISTS idx_subscriptions_status
    ON subscriptions (status);
CREATE INDEX IF NOT EXISTS idx_alerts_is_read
    ON alerts (is_read);
"""


def resolve_db_path(db_path: Path | str | None = None) -> str:
    """Resolve the SQLite database path from argument, env vars, or default.

    Priority:
      1. Explicit db_path argument
      2. DB_PATH environment variable
      3. DATABASE_PATH environment variable
      4. <repo_root>/data/subguard.db
    """
    raw: Path | str | None = db_path
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        env_path = os.getenv("DB_PATH") or os.getenv("DATABASE_PATH")
        raw = env_path.strip() if env_path and env_path.strip() else DEFAULT_DB_PATH

    if isinstance(raw, str) and raw.strip() == ":memory:":
        return ":memory:"

    path = Path(raw)
    if not path.is_absolute():
        path = (ROOT_DIR / path).resolve()
    return str(path)


def get_db_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a configured SQLite connection with sqlite3.Row and foreign keys."""
    resolved = resolve_db_path(db_path)
    if resolved != ":memory:":
        Path(resolved).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(resolved)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | str | None = None) -> str:
    """Create all SubGuard SQLite tables if they do not exist."""
    resolved = resolve_db_path(db_path)
    conn = get_db_connection(resolved)
    try:
        with conn:
            conn.executescript(SCHEMA_SQL)
    finally:
        conn.close()
    return resolved
