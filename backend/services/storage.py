"""Parameterized SQLite storage helpers for SubGuard API services.

All SQL queries use bound parameters (never string interpolation of user input).
All monetary amounts remain integer paise with exact rupee string formatting.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import sqlite3
from typing import Any

from backend.engine import format_paise
from backend.engine.normalize import normalize_merchant

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
SAMPLE_CSVS: dict[str, Path] = {
    "clean": ROOT_DIR / "data" / "sample" / "transactions_clean.csv",
    "messy": ROOT_DIR / "data" / "sample" / "transactions_messy.csv",
}


def insert_transactions(
    conn: sqlite3.Connection,
    rows: list[dict[str, Any]],
) -> dict[str, int]:
    """Insert validated transaction rows idempotently using parameterized SQL.

    Deduplication policy:
      Each row is keyed by (txn_date, normalized merchant_key, amount_paise,
      payment_type, occurrence_index), where occurrence_index is the 1-based
      occurrence count within the uploaded batch. Re-uploading the same CSV
      (or overlapping rows already stored) cleanly skips duplicates via
      INSERT OR IGNORE without creating spurious same-day duplicate charges,
      while preserving genuinely repeated same-day charges within one upload.
    """
    if not rows:
        return {"rows_inserted": 0, "rows_skipped": 0}

    seen_in_batch: Counter[tuple[str, str, int, str]] = Counter()
    params: list[tuple[str, str, str, int, str, int]] = []
    for row in rows:
        txn_date = str(row["txn_date"])
        merchant = str(row["merchant"])
        merchant_key = normalize_merchant(merchant) or merchant.strip().lower()
        amount_paise = int(row["amount_paise"])
        payment_type = str(row["payment_type"])

        dedup_key = (txn_date, merchant_key, amount_paise, payment_type)
        seen_in_batch[dedup_key] += 1
        occ_idx = seen_in_batch[dedup_key]

        params.append(
            (txn_date, merchant, merchant_key, amount_paise, payment_type, occ_idx)
        )

    before_changes = conn.total_changes
    with conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO transactions (
                txn_date,
                merchant,
                merchant_key,
                amount_paise,
                payment_type,
                occurrence_index
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            params,
        )
    inserted = conn.total_changes - before_changes
    skipped = len(params) - inserted
    return {"rows_inserted": inserted, "rows_skipped": skipped}


def _serialize_subscription(row: sqlite3.Row) -> dict[str, Any]:
    prev_paise = row["previous_amount_paise"]
    curr_paise = int(row["current_amount_paise"])
    return {
        "id": int(row["id"]),
        "merchant_key": row["merchant_key"],
        "merchant": row["merchant"],
        "previous_amount_paise": int(prev_paise) if prev_paise is not None else None,
        "current_amount_paise": curr_paise,
        "previous_amount_rupees": (
            format_paise(int(prev_paise)) if prev_paise is not None else None
        ),
        "current_amount_rupees": format_paise(curr_paise),
        "frequency_days": (
            int(row["frequency_days"]) if row["frequency_days"] is not None else None
        ),
        "last_paid_date": row["last_paid_date"],
        "next_expected_date": row["next_expected_date"],
        "status": row["status"],
        "notes": row["notes"],
        "updated_at": row["updated_at"],
    }


def list_subscriptions(
    conn: sqlite3.Connection,
    *,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Query persisted subscriptions with optional exact status filter.

    Unknown/unmatched status values deterministically return an empty list.
    """
    if status is not None and status.strip():
        cursor = conn.execute(
            """
            SELECT
                id,
                merchant_key,
                merchant,
                previous_amount_paise,
                current_amount_paise,
                frequency_days,
                last_paid_date,
                next_expected_date,
                status,
                notes,
                updated_at
            FROM subscriptions
            WHERE status = ?
            ORDER BY merchant ASC, id ASC
            """,
            (status.strip(),),
        )
    else:
        cursor = conn.execute(
            """
            SELECT
                id,
                merchant_key,
                merchant,
                previous_amount_paise,
                current_amount_paise,
                frequency_days,
                last_paid_date,
                next_expected_date,
                status,
                notes,
                updated_at
            FROM subscriptions
            ORDER BY merchant ASC, id ASC
            """
        )
    return [_serialize_subscription(row) for row in cursor.fetchall()]


def _serialize_alert(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "merchant_key": row["merchant_key"],
        "merchant": row["merchant"],
        "alert_type": row["alert_type"],
        "message": row["message"],
        "is_read": bool(row["is_read"]),
        "created_at": row["created_at"],
    }


def list_alerts(
    conn: sqlite3.Connection,
    *,
    unread_only: bool = False,
) -> list[dict[str, Any]]:
    """Query persisted alerts with optional unread_only filter."""
    if unread_only:
        cursor = conn.execute(
            """
            SELECT id, merchant_key, merchant, alert_type, message, is_read, created_at
            FROM alerts
            WHERE is_read = ?
            ORDER BY created_at DESC, id DESC
            """,
            (0,),
        )
    else:
        cursor = conn.execute(
            """
            SELECT id, merchant_key, merchant, alert_type, message, is_read, created_at
            FROM alerts
            ORDER BY created_at DESC, id DESC
            """
        )
    return [_serialize_alert(row) for row in cursor.fetchall()]


def upsert_whitelist_merchant(
    conn: sqlite3.Connection,
    *,
    merchant: str,
    category: str | None = None,
) -> dict[str, Any]:
    """Upsert a merchant into essential_whitelist using its normalized key."""
    cleaned_merchant = merchant.strip()
    if not cleaned_merchant:
        raise ValueError("Field 'merchant' must be a non-empty string.")

    cleaned_category: str | None = None
    if category is not None:
        stripped_cat = category.strip()
        cleaned_category = stripped_cat if stripped_cat else None

    merchant_key = normalize_merchant(cleaned_merchant) or cleaned_merchant.lower()

    with conn:
        conn.execute(
            """
            INSERT INTO essential_whitelist (merchant_key, merchant, category)
            VALUES (?, ?, ?)
            ON CONFLICT(merchant_key) DO UPDATE SET
                merchant = excluded.merchant,
                category = excluded.category,
                added_at = CURRENT_TIMESTAMP
            """,
            (merchant_key, cleaned_merchant, cleaned_category),
        )

    row = conn.execute(
        """
        SELECT id, merchant_key, merchant, category, added_at
        FROM essential_whitelist
        WHERE merchant_key = ?
        """,
        (merchant_key,),
    ).fetchone()
    assert row is not None
    return {
        "id": int(row["id"]),
        "merchant_key": row["merchant_key"],
        "merchant": row["merchant"],
        "category": row["category"],
        "added_at": row["added_at"],
    }


def list_whitelist(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return all user-whitelisted essential merchants ordered by name."""
    cursor = conn.execute(
        """
        SELECT id, merchant_key, merchant, category, added_at
        FROM essential_whitelist
        ORDER BY merchant ASC, id ASC
        """
    )
    return [
        {
            "id": int(row["id"]),
            "merchant_key": row["merchant_key"],
            "merchant": row["merchant"],
            "category": row["category"],
            "added_at": row["added_at"],
        }
        for row in cursor.fetchall()
    ]


def delete_whitelist_merchant(
    conn: sqlite3.Connection,
    whitelist_id: int,
) -> dict[str, Any] | None:
    """Delete a whitelisted merchant by ID and return the deleted record or None."""
    row = conn.execute(
        """
        SELECT id, merchant_key, merchant, category, added_at
        FROM essential_whitelist
        WHERE id = ?
        """,
        (whitelist_id,),
    ).fetchone()
    if row is None:
        return None

    with conn:
        conn.execute(
            "DELETE FROM essential_whitelist WHERE id = ?",
            (whitelist_id,),
        )
    return {
        "id": int(row["id"]),
        "merchant_key": row["merchant_key"],
        "merchant": row["merchant"],
        "category": row["category"],
        "added_at": row["added_at"],
    }


def update_alert_read_status(
    conn: sqlite3.Connection,
    alert_id: int,
    *,
    is_read: bool,
) -> dict[str, Any] | None:
    """Update an alert's is_read flag and return the updated record or None."""
    row = conn.execute(
        "SELECT id FROM alerts WHERE id = ?",
        (alert_id,),
    ).fetchone()
    if row is None:
        return None

    with conn:
        conn.execute(
            "UPDATE alerts SET is_read = ? WHERE id = ?",
            (1 if is_read else 0, alert_id),
        )

    updated = conn.execute(
        """
        SELECT id, merchant_key, merchant, alert_type, message, is_read, created_at
        FROM alerts
        WHERE id = ?
        """,
        (alert_id,),
    ).fetchone()
    assert updated is not None
    return _serialize_alert(updated)


def list_transactions(
    conn: sqlite3.Connection,
    *,
    merchant_key: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """Query stored transactions with persisted classification metadata."""
    clauses: list[str] = []
    params: list[Any] = []

    if merchant_key is not None and merchant_key.strip():
        clauses.append("t.merchant_key = ?")
        params.append(merchant_key.strip().lower())

    if status is not None and status.strip():
        cleaned_status = status.strip()
        if cleaned_status == "regular":
            clauses.append("(s.status IS NULL OR s.status NOT IN ('essential', 'subscription', 'price_hike', 'trial_trap', 'suspicious'))")
        else:
            clauses.append("s.status = ?")
            params.append(cleaned_status)

    if search is not None and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append("(t.merchant LIKE ? OR t.payment_type LIKE ? OR t.txn_date LIKE ?)")
        params.extend([pattern, pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    cursor = conn.execute(
        f"""
        SELECT
            t.id,
            t.txn_date,
            t.merchant,
            t.merchant_key,
            t.amount_paise,
            t.payment_type,
            COALESCE(s.status, 'regular') AS classification,
            t.created_at
        FROM transactions AS t
        LEFT JOIN subscriptions AS s
            ON t.merchant_key = s.merchant_key
        {where_sql}
        ORDER BY t.txn_date DESC, t.id DESC
        """,
        params,
    )

    items: list[dict[str, Any]] = []
    for row in cursor.fetchall():
        paise = int(row["amount_paise"])
        items.append(
            {
                "id": int(row["id"]),
                "txn_date": row["txn_date"],
                "merchant": row["merchant"],
                "merchant_key": row["merchant_key"],
                "amount_paise": paise,
                "amount_rupees": format_paise(paise),
                "payment_type": row["payment_type"],
                "classification": row["classification"],
                "created_at": row["created_at"],
            }
        )
    return items


def read_sample_csv_text(dataset: str = "clean") -> tuple[str, str]:
    """Read one of the built-in synthetic sample CSV datasets safely."""
    key = dataset.strip().lower() if isinstance(dataset, str) else "clean"
    if key not in SAMPLE_CSVS:
        raise ValueError("Invalid dataset; expected 'clean' or 'messy'.")
    path = SAMPLE_CSVS[key]
    return path.name, path.read_text(encoding="utf-8")
