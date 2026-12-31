"""Detection integration service bridging SQLite storage and backend/engine/.

Keeps backend/engine/ strictly free of database and Flask imports while exposing
run_detection(conn) as the single entry point for reading transactions and
essential_whitelist, invoking the pure detection pipeline, and upserting
subscriptions and alerts.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.engine import load_settings
from backend.engine.normalize import group_transactions_by_merchant
from backend.engine.pipeline import run_pipeline
from backend.engine.price_hike import detect_price_hike
from backend.engine.recurrence import check_gap_regularity

PERSISTED_SUBSCRIPTION_STATUSES: frozenset[str] = frozenset(
    {"essential", "subscription", "price_hike", "trial_trap", "suspicious"}
)
ALERT_STATUSES: frozenset[str] = frozenset(
    {"price_hike", "trial_trap", "suspicious"}
)


def _extract_persistence_metadata(
    label: str,
    merchant_txs: list[dict[str, Any]],
    settings: dict[str, Any],
) -> tuple[int | None, int | None]:
    """Derive (previous_amount_paise, frequency_days) using engine helpers."""
    dates = [tx["date"] for tx in merchant_txs]
    amounts = [int(tx["amount_paise"]) for tx in merchant_txs]

    frequency_days: int | None = None
    if len(dates) >= 2:
        gap_info = check_gap_regularity(dates, config=settings)
        if gap_info["has_regular_gaps"] and gap_info["median_gap_days"] is not None:
            frequency_days = int(gap_info["median_gap_days"])

    previous_amount_paise: int | None = None
    if label in ("price_hike", "suspicious"):
        ph_info = detect_price_hike(merchant_txs, config=settings)
        if ph_info["earlier_median_paise"] is not None:
            previous_amount_paise = int(ph_info["earlier_median_paise"])
    elif label == "trial_trap" and len(amounts) >= 2:
        previous_amount_paise = amounts[0]
    elif len(amounts) >= 2:
        previous_amount_paise = amounts[-2]

    return previous_amount_paise, frequency_days


def run_detection(
    conn: sqlite3.Connection,
    *,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Analyze stored transactions against essential_whitelist and persist results.

    Reads from `transactions` and `essential_whitelist`, delegates all rule
    evaluation to `backend.engine.pipeline.run_pipeline`, upserts detected
    records into `subscriptions` and `alerts`, cleans up stale records no longer
    matching current data/whitelist state, and returns an analysis summary.
    """
    settings = config if config is not None else load_settings()

    tx_rows = conn.execute(
        """
        SELECT id, txn_date, merchant, amount_paise, payment_type
        FROM transactions
        ORDER BY txn_date ASC, id ASC
        """
    ).fetchall()

    whitelist_rows = conn.execute(
        """
        SELECT merchant, merchant_key, category
        FROM essential_whitelist
        ORDER BY id ASC
        """
    ).fetchall()

    transactions = [
        {
            "date": str(row["txn_date"]),
            "merchant": str(row["merchant"]),
            "amount_paise": int(row["amount_paise"]),
            "payment_type": str(row["payment_type"]),
        }
        for row in tx_rows
    ]
    user_whitelist = [str(row["merchant"]) for row in whitelist_rows]

    pipeline_output = run_pipeline(
        transactions,
        user_whitelist=user_whitelist,
        config=settings,
    )
    grouped = group_transactions_by_merchant(transactions, config=settings)

    existing_alert_rows = conn.execute(
        "SELECT merchant_key, alert_type, message FROM alerts"
    ).fetchall()
    existing_alerts: dict[tuple[str, str], str] = {
        (str(row["merchant_key"]), str(row["alert_type"])): str(row["message"])
        for row in existing_alert_rows
    }

    persisted_sub_keys: list[str] = []
    active_alert_pairs: set[tuple[str, str]] = set()
    alerts_created = 0

    with conn:
        for res in pipeline_output["results"]:
            label = str(res["label"])
            merchant_key = str(res["merchant_key"])
            merchant_name = str(res["merchant"])
            reason = str(res["reason"])

            if label not in PERSISTED_SUBSCRIPTION_STATUSES:
                continue

            merchant_txs = grouped.get(merchant_key, [])
            previous_amount_paise, frequency_days = _extract_persistence_metadata(
                label, merchant_txs, settings
            )

            persisted_sub_keys.append(merchant_key)
            conn.execute(
                """
                INSERT INTO subscriptions (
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
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(merchant_key) DO UPDATE SET
                    merchant = excluded.merchant,
                    previous_amount_paise = excluded.previous_amount_paise,
                    current_amount_paise = excluded.current_amount_paise,
                    frequency_days = excluded.frequency_days,
                    last_paid_date = excluded.last_paid_date,
                    next_expected_date = excluded.next_expected_date,
                    status = excluded.status,
                    notes = excluded.notes,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    merchant_key,
                    merchant_name,
                    previous_amount_paise,
                    int(res["latest_amount_paise"]),
                    frequency_days,
                    str(res["last_charge_date"]),
                    res["next_expected_date"],
                    label,
                    reason,
                ),
            )

            if label in ALERT_STATUSES:
                pair = (merchant_key, label)
                active_alert_pairs.add(pair)
                if pair not in existing_alerts:
                    alerts_created += 1

                conn.execute(
                    """
                    INSERT INTO alerts (merchant_key, merchant, alert_type, message, is_read)
                    VALUES (?, ?, ?, ?, 0)
                    ON CONFLICT(merchant_key, alert_type) DO UPDATE SET
                        merchant = excluded.merchant,
                        message = excluded.message,
                        is_read = CASE
                            WHEN alerts.message != excluded.message THEN 0
                            ELSE alerts.is_read
                        END
                    """,
                    (merchant_key, merchant_name, label, reason),
                )

        # Clean up stale subscriptions that are no longer tracked
        if persisted_sub_keys:
            placeholders = ", ".join("?" for _ in persisted_sub_keys)
            conn.execute(
                f"DELETE FROM subscriptions WHERE merchant_key NOT IN ({placeholders})",
                persisted_sub_keys,
            )
        else:
            conn.execute("DELETE FROM subscriptions")

        # Clean up stale alerts (e.g. merchant whitelisted or no longer flagged)
        stale_alert_pairs = set(existing_alerts.keys()) - active_alert_pairs
        for stale_key, stale_type in stale_alert_pairs:
            conn.execute(
                "DELETE FROM alerts WHERE merchant_key = ? AND alert_type = ?",
                (stale_key, stale_type),
            )

    summary = pipeline_output["summary"]
    return {
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "transactions_analyzed": int(summary["transaction_count"]),
        "merchants_analyzed": int(summary["merchant_count"]),
        "subscriptions_saved": len(persisted_sub_keys),
        "counts_by_status": dict(summary["label_counts"]),
        "alerts_created": alerts_created,
        "alerts_active": len(active_alert_pairs),
    }
