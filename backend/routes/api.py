"""Thin Flask REST API routes for SubGuard.

Architectural rule: zero detection, frequency calculation, price-hike math, or
whitelisting classification logic lives here. All CSV validation, SQL queries,
and detection analysis are delegated to backend/services/ and backend/engine/.
"""

from __future__ import annotations

from contextlib import closing
from typing import Any

from flask import Blueprint, current_app, jsonify, request

from backend.db import get_db_connection
from backend.services.analysis import run_detection
from backend.services.csv_validation import CSVValidationError, validate_upload_csv_text
from backend.services.storage import (
    delete_whitelist_merchant,
    insert_transactions,
    list_alerts,
    list_subscriptions,
    list_transactions,
    list_whitelist,
    read_sample_csv_text,
    update_alert_read_status,
    upsert_whitelist_merchant,
)

api_bp = Blueprint("api", __name__)


def _parse_bool_query(raw: str | None) -> bool | None:
    """Parse optional boolean query param; return None if omitted."""
    if raw is None or not raw.strip():
        return None
    lowered = raw.strip().lower()
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    raise ValueError(f"Invalid boolean value '{raw}'; expected 'true' or 'false'.")


@api_bp.post("/upload")
def upload_transactions() -> tuple[Any, int]:
    """Validate and atomically import a CSV upload into SQLite.

    Policy (explicit & deterministic): all-or-nothing. If any header or row
    fails validation, zero rows are inserted and HTTP 400 is returned with
    per-row structured error details (`errors: [{"row", "field", "reason"}]`).
    """
    if "file" not in request.files:
        return (
            jsonify(
                {
                    "error": "Missing file upload under form field 'file'.",
                    "policy": "all_or_nothing",
                    "errors": [
                        {
                            "row": 1,
                            "field": "file",
                            "reason": "Multipart form field 'file' is required.",
                        }
                    ],
                }
            ),
            400,
        )

    uploaded = request.files["file"]
    if not uploaded or not (uploaded.filename or "").strip():
        return (
            jsonify(
                {
                    "error": "Uploaded file is missing a filename.",
                    "policy": "all_or_nothing",
                    "errors": [
                        {
                            "row": 1,
                            "field": "file",
                            "reason": "No file selected for upload.",
                        }
                    ],
                }
            ),
            400,
        )

    raw_bytes = uploaded.read()
    if not raw_bytes:
        return (
            jsonify(
                {
                    "error": "Uploaded CSV file is empty.",
                    "policy": "all_or_nothing",
                    "errors": [
                        {
                            "row": 1,
                            "field": "file",
                            "reason": "Uploaded CSV file is empty.",
                        }
                    ],
                }
            ),
            400,
        )

    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return (
            jsonify(
                {
                    "error": "Uploaded file must be UTF-8 encoded CSV.",
                    "policy": "all_or_nothing",
                    "errors": [
                        {
                            "row": 1,
                            "field": "file",
                            "reason": f"Unable to decode file as UTF-8: {exc}",
                        }
                    ],
                }
            ),
            400,
        )

    try:
        rows, date_col = validate_upload_csv_text(csv_text)
    except CSVValidationError as exc:
        return (
            jsonify(
                {
                    "error": "CSV validation failed; no rows were imported.",
                    "policy": "all_or_nothing",
                    "errors": exc.details,
                }
            ),
            400,
        )

    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        result = insert_transactions(conn, rows)

    inserted = result["rows_inserted"]
    skipped = result["rows_skipped"]
    duplicate_upload = inserted == 0 and skipped > 0
    status_code = 200 if duplicate_upload else 201
    message = (
        f"No new transactions imported; skipped {skipped} duplicate row(s)."
        if duplicate_upload
        else f"Uploaded {inserted} transactions."
        if skipped == 0
        else f"Uploaded {inserted} transactions ({skipped} duplicate row(s) skipped)."
    )

    return (
        jsonify(
            {
                "message": message,
                "rows_inserted": inserted,
                "rows_skipped": skipped,
                "duplicate_upload": duplicate_upload,
                "date_column": date_col,
                "policy": "all_or_nothing",
            }
        ),
        status_code,
    )


@api_bp.get("/analyze")
def analyze_transactions() -> tuple[Any, int]:
    """Delegate detection to backend/services/analysis.run_detection and return summary."""
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        summary = run_detection(conn)
    return jsonify(summary), 200


@api_bp.get("/subscriptions")
def get_subscriptions() -> tuple[Any, int]:
    """Return persisted subscriptions as a JSON list (optional ?status= filter).

    Deterministic behavior: unknown/unmatched status values return HTTP 200 with [].
    """
    status = request.args.get("status", type=str)
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        items = list_subscriptions(conn, status=status)
    return jsonify(items), 200


@api_bp.get("/alerts")
def get_alerts() -> tuple[Any, int]:
    """Return persisted alerts as a JSON list (optional ?unread_only=true filter)."""
    try:
        unread_param = _parse_bool_query(request.args.get("unread_only"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    unread_only = bool(unread_param)
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        items = list_alerts(conn, unread_only=unread_only)
    return jsonify(items), 200


@api_bp.post("/whitelist")
def add_whitelist_merchant() -> tuple[Any, int]:
    """Validate JSON payload and upsert a merchant into essential_whitelist."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    merchant = payload.get("merchant")
    if not isinstance(merchant, str) or not merchant.strip():
        return (
            jsonify({"error": "Field 'merchant' must be a non-empty string."}),
            400,
        )

    category = payload.get("category")
    if category is not None and not isinstance(category, str):
        return (
            jsonify({"error": "Field 'category' must be a string when provided."}),
            400,
        )

    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        record = upsert_whitelist_merchant(
            conn,
            merchant=merchant,
            category=category,
        )
    return jsonify(record), 201


@api_bp.get("/whitelist")
def get_whitelist() -> tuple[Any, int]:
    """Return all user-whitelisted essential merchants as a JSON list."""
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        items = list_whitelist(conn)
    return jsonify(items), 200


@api_bp.delete("/whitelist/<int:whitelist_id>")
def remove_whitelist_merchant(whitelist_id: int) -> tuple[Any, int]:
    """Remove a whitelisted merchant by ID."""
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        deleted = delete_whitelist_merchant(conn, whitelist_id)
    if deleted is None:
        return jsonify({"error": "Whitelist entry not found."}), 404
    return jsonify({"deleted": deleted}), 200


@api_bp.patch("/alerts/<int:alert_id>")
def patch_alert(alert_id: int) -> tuple[Any, int]:
    """Mark an alert as read/reviewed or unread."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("is_read"), bool):
        return (
            jsonify({"error": "Request body must include boolean field 'is_read'."}),
            400,
        )
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        updated = update_alert_read_status(
            conn,
            alert_id,
            is_read=payload["is_read"],
        )
    if updated is None:
        return jsonify({"error": "Alert not found."}), 404
    return jsonify(updated), 200


@api_bp.get("/transactions")
def get_transactions() -> tuple[Any, int]:
    """Return stored transactions with persisted classification metadata."""
    merchant_key = request.args.get("merchant_key", type=str)
    status = request.args.get("status", type=str)
    search = request.args.get("search", type=str)
    with closing(get_db_connection(current_app.config["DB_PATH"])) as conn:
        items = list_transactions(
            conn,
            merchant_key=merchant_key,
            status=status,
            search=search,
        )
    return jsonify(items), 200


@api_bp.get("/sample-csv")
def get_sample_csv() -> tuple[Any, int]:
    """Return built-in synthetic sample CSV text for one-click demo import."""
    dataset = request.args.get("dataset", default="clean", type=str)
    try:
        filename, csv_text = read_sample_csv_text(dataset)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"filename": filename, "dataset": dataset.strip().lower(), "csv_text": csv_text}), 200
