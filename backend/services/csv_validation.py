"""Strict CSV validation and transaction loading service for SubGuard.

Validates CSV schema, strict YYYY-MM-DD dates, non-empty merchants, and
positive rupee amounts converted via Decimal into exact integer paise.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable
from datetime import date
from decimal import Decimal, DecimalException, localcontext
from pathlib import Path
from typing import Any

from backend.engine.pipeline import run_pipeline

REQUIRED_CSV_COLUMNS: tuple[str, ...] = (
    "date",
    "merchant",
    "amount",
    "payment_type",
)

UPLOAD_DATE_COLUMNS: tuple[str, ...] = ("date", "txn_date")
UPLOAD_NON_DATE_COLUMNS: tuple[str, ...] = ("merchant", "amount", "payment_type")

# Safe ceiling for both SQLite 64-bit signed INTEGER and JS Number.MAX_SAFE_INTEGER
# (Rs 90,071,992,547,409.91).
MAX_AMOUNT_PAISE: int = 9_007_199_254_740_991

_STRICT_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class CSVValidationError(ValueError):
    """Raised when CSV input fails schema, date, merchant, or amount validation."""

    def __init__(
        self,
        errors: list[str] | str,
        *,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        if isinstance(errors, str):
            error_list = [errors]
        else:
            error_list = [str(err) for err in errors if str(err)]
        if not error_list:
            error_list = ["Invalid CSV input."]
        self.errors: list[str] = error_list
        self.details: list[dict[str, Any]] = list(details) if details is not None else []
        super().__init__("; ".join(error_list))


def parse_strict_iso_date(raw_date: str) -> date:
    """Parse a strict YYYY-MM-DD date string into a datetime.date."""
    if not isinstance(raw_date, str):
        raise TypeError(f"Expected YYYY-MM-DD str, got {type(raw_date).__name__}")
    cleaned = raw_date.strip()
    if not _STRICT_ISO_DATE_RE.match(cleaned):
        raise ValueError(
            f"Invalid date '{raw_date}': expected strict YYYY-MM-DD format."
        )
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{raw_date}': {exc}") from exc


def parse_rupees_to_paise(
    raw_amount: str,
    *,
    max_paise: int | None = None,
) -> int:
    """Parse a positive rupee amount string into exact integer paise via Decimal."""
    if not isinstance(raw_amount, str):
        raise TypeError(f"Amount must be a str, got {type(raw_amount).__name__}")
    cleaned = raw_amount.strip()
    if not cleaned:
        raise ValueError("Amount must not be empty.")
    if "_" in cleaned:
        raise ValueError(f"Invalid amount '{raw_amount}': underscores are not allowed.")

    try:
        dec = Decimal(cleaned)
    except DecimalException as exc:
        raise ValueError(f"Invalid amount '{raw_amount}': not a valid decimal number.") from exc

    if not dec.is_finite():
        raise ValueError(f"Invalid amount '{raw_amount}': must be a finite number.")
    if dec <= 0:
        raise ValueError(f"Invalid amount '{raw_amount}': amount must be positive.")
    if max_paise is not None and dec.adjusted() > len(str(max_paise)):
        raise ValueError(
            f"Invalid amount '{raw_amount}': exceeds maximum supported transaction amount."
        )

    digits_len = len(dec.as_tuple().digits)
    try:
        with localcontext() as ctx:
            ctx.prec = max(28, digits_len + 8)
            scaled = dec.scaleb(2)
            if not scaled.is_finite() or scaled <= 0:
                raise ValueError(
                    f"Invalid amount '{raw_amount}': amount must be positive and finite."
                )
            if scaled != scaled.to_integral_value():
                raise ValueError(
                    f"Invalid amount '{raw_amount}': at most 2 decimal places are allowed."
                )
            paise = int(scaled)
    except DecimalException as exc:
        raise ValueError(
            f"Invalid amount '{raw_amount}': out of supported decimal range."
        ) from exc

    if paise <= 0:
        raise ValueError(f"Invalid amount '{raw_amount}': amount must be positive.")
    if max_paise is not None and paise > max_paise:
        raise ValueError(
            f"Invalid amount '{raw_amount}': exceeds maximum supported transaction amount."
        )
    return paise


def validate_and_load_csv_text(csv_text: str) -> list[dict[str, Any]]:
    """Validate CSV text and return normalized transaction dicts with integer paise."""
    if not isinstance(csv_text, str):
        raise CSVValidationError(["CSV input is empty."])
    if "\x00" in csv_text:
        raise CSVValidationError(
            ["CSV input contains binary NUL bytes and is not a valid text CSV file."]
        )
    if csv_text.startswith("\ufeff"):
        csv_text = csv_text[1:]
    if not csv_text.strip():
        raise CSVValidationError(["CSV input is empty."])

    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""))
        fieldnames = reader.fieldnames
    except csv.Error as exc:
        raise CSVValidationError([f"Malformed CSV format: {exc}"]) from exc
    if not fieldnames:
        raise CSVValidationError(["CSV is missing a header row."])

    stripped_fields = [
        col.strip() if col is not None else "" for col in reader.fieldnames
    ]
    if "" in stripped_fields:
        raise CSVValidationError(["CSV header contains an empty column name."])

    seen_cols: set[str] = set()
    duplicates: list[str] = []
    for col in stripped_fields:
        if col in seen_cols and col not in duplicates:
            duplicates.append(col)
        seen_cols.add(col)
    if duplicates:
        raise CSVValidationError(
            [f"Duplicate CSV column(s): {', '.join(duplicates)}."]
        )

    missing_cols = [col for col in REQUIRED_CSV_COLUMNS if col not in seen_cols]
    if missing_cols:
        raise CSVValidationError(
            [f"Missing required column(s): {', '.join(missing_cols)}."]
        )

    reader.fieldnames = stripped_fields

    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    for row_num, row in enumerate(reader, start=2):
        if None in row or any(row.get(col) is None for col in REQUIRED_CSV_COLUMNS):
            errors.append(f"Row {row_num}: malformed row column count.")
            continue

        row_errors: list[str] = []

        tx_date: date | None = None
        try:
            tx_date = parse_strict_iso_date(row["date"])
        except (TypeError, ValueError) as exc:
            row_errors.append(f"Row {row_num}: {exc}")

        raw_merchant = row["merchant"].strip()
        if not raw_merchant:
            row_errors.append(f"Row {row_num}: merchant must not be empty.")

        amount_paise: int | None = None
        try:
            amount_paise = parse_rupees_to_paise(
                row["amount"],
                max_paise=MAX_AMOUNT_PAISE,
            )
        except (TypeError, ValueError) as exc:
            row_errors.append(f"Row {row_num}: {exc}")

        payment_type = str(row["payment_type"]).strip()

        if row_errors:
            errors.extend(row_errors)
            continue

        rows.append(
            {
                "date": tx_date,
                "merchant": raw_merchant,
                "amount_paise": amount_paise,
                "payment_type": payment_type,
            }
        )

    if errors:
        raise CSVValidationError(errors)

    return rows


def validate_upload_csv_text(csv_text: str) -> tuple[list[dict[str, Any]], str]:
    """Validate uploaded CSV text for the REST API with structured row errors.

    Upload policy (explicit & deterministic):
      - All-or-nothing: any header or row validation error aborts the entire
        upload so zero partial rows are persisted.
      - Date header: accepts either 'date' (matching sample CSVs) or
        'txn_date', rejecting files that contain neither or both.
      - Row numbers: 1-based CSV file line numbers (header = row 1, first
        transaction row = row 2).
      - Money: exact positive integer paise parsed via Decimal (never float).

    Returns:
        (validated_rows, date_column_name) where each row dict contains:
        'txn_date' (ISO str), 'merchant' (str), 'amount_paise' (int),
        'payment_type' (str).
    """
    if not isinstance(csv_text, str):
        detail = {"row": 1, "field": "file", "reason": "CSV input is empty."}
        raise CSVValidationError(["Row 1 (file): CSV input is empty."], details=[detail])

    if "\x00" in csv_text:
        detail = {
            "row": 1,
            "field": "file",
            "reason": "File contains binary NUL bytes and is not a valid text CSV.",
        }
        raise CSVValidationError(
            ["Row 1 (file): File contains binary NUL bytes and is not a valid text CSV."],
            details=[detail],
        )

    if csv_text.startswith("\ufeff"):
        csv_text = csv_text[1:]
    if not csv_text.strip():
        detail = {"row": 1, "field": "file", "reason": "CSV input is empty."}
        raise CSVValidationError(["Row 1 (file): CSV input is empty."], details=[detail])

    try:
        reader = csv.DictReader(io.StringIO(csv_text, newline=""))
        fieldnames = reader.fieldnames
    except csv.Error as exc:
        detail = {"row": 1, "field": "file", "reason": f"Malformed CSV format: {exc}"}
        raise CSVValidationError([f"Row 1 (file): Malformed CSV format: {exc}"], details=[detail]) from exc
    if not fieldnames:
        detail = {"row": 1, "field": "header", "reason": "CSV is missing a header row."}
        raise CSVValidationError(
            ["Row 1 (header): CSV is missing a header row."],
            details=[detail],
        )

    stripped_fields = [
        col.strip() if col is not None else "" for col in reader.fieldnames
    ]

    header_details: list[dict[str, Any]] = []
    if "" in stripped_fields:
        header_details.append(
            {
                "row": 1,
                "field": "header",
                "reason": "CSV header contains an empty column name.",
            }
        )

    seen_cols: set[str] = set()
    duplicates: list[str] = []
    for col in stripped_fields:
        if not col:
            continue
        if col in seen_cols and col not in duplicates:
            duplicates.append(col)
        seen_cols.add(col)
    for dup in duplicates:
        header_details.append(
            {
                "row": 1,
                "field": dup,
                "reason": f"Duplicate CSV column '{dup}'.",
            }
        )

    present_date_cols = [col for col in UPLOAD_DATE_COLUMNS if col in seen_cols]
    date_col: str | None = None
    if len(present_date_cols) == 0:
        header_details.append(
            {
                "row": 1,
                "field": "date",
                "reason": "Missing required date column: expected 'date' or 'txn_date'.",
            }
        )
    elif len(present_date_cols) > 1:
        header_details.append(
            {
                "row": 1,
                "field": "date",
                "reason": "Conflicting date columns: provide either 'date' or 'txn_date', not both.",
            }
        )
    else:
        date_col = present_date_cols[0]

    for col in UPLOAD_NON_DATE_COLUMNS:
        if col not in seen_cols:
            header_details.append(
                {
                    "row": 1,
                    "field": col,
                    "reason": f"Missing required column '{col}'.",
                }
            )

    if header_details:
        formatted = [
            f"Row {d['row']} ({d['field']}): {d['reason']}" for d in header_details
        ]
        raise CSVValidationError(formatted, details=header_details)

    assert date_col is not None
    required_for_upload = (date_col, *UPLOAD_NON_DATE_COLUMNS)
    reader.fieldnames = stripped_fields

    rows: list[dict[str, Any]] = []
    error_details: list[dict[str, Any]] = []

    while True:
        try:
            row = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            detail = {
                "row": reader.line_num or 1,
                "field": "file",
                "reason": f"Malformed CSV format: {exc}",
            }
            raise CSVValidationError(
                [f"Row {detail['row']} (file): Malformed CSV format: {exc}"],
                details=[detail],
            ) from exc
        row_num = reader.line_num
        if None in row or any(val is None for val in row.values()):
            error_details.append(
                {
                    "row": row_num,
                    "field": "row",
                    "reason": "Malformed row column count.",
                }
            )
            continue

        row_has_error = False

        tx_date: date | None = None
        try:
            tx_date = parse_strict_iso_date(row[date_col])
        except (TypeError, ValueError) as exc:
            error_details.append(
                {"row": row_num, "field": date_col, "reason": str(exc)}
            )
            row_has_error = True

        raw_merchant = row["merchant"].strip()
        if not raw_merchant:
            error_details.append(
                {
                    "row": row_num,
                    "field": "merchant",
                    "reason": "Merchant must not be empty.",
                }
            )
            row_has_error = True

        amount_paise: int | None = None
        try:
            amount_paise = parse_rupees_to_paise(
                row["amount"],
                max_paise=MAX_AMOUNT_PAISE,
            )
        except (TypeError, ValueError) as exc:
            error_details.append(
                {"row": row_num, "field": "amount", "reason": str(exc)}
            )
            row_has_error = True

        payment_type = row["payment_type"].strip()
        if not payment_type:
            error_details.append(
                {
                    "row": row_num,
                    "field": "payment_type",
                    "reason": "Payment type must not be empty.",
                }
            )
            row_has_error = True

        if row_has_error:
            continue

        assert tx_date is not None and amount_paise is not None
        rows.append(
            {
                "txn_date": tx_date.isoformat(),
                "merchant": raw_merchant,
                "amount_paise": amount_paise,
                "payment_type": payment_type,
            }
        )

    if error_details:
        formatted = [
            f"Row {d['row']} ({d['field']}): {d['reason']}" for d in error_details
        ]
        raise CSVValidationError(formatted, details=error_details)

    if not rows:
        detail = {
            "row": 2,
            "field": "file",
            "reason": "CSV file contains no transaction rows.",
        }
        raise CSVValidationError(
            ["Row 2 (file): CSV file contains no transaction rows."],
            details=[detail],
        )

    return rows, date_col


def load_transactions_csv(csv_path: Path | str) -> list[dict[str, Any]]:
    """Load and strictly validate a UTF-8 CSV file of transactions."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")
    try:
        csv_text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CSVValidationError(
            [f"Unable to decode CSV file as UTF-8: {exc}"]
        ) from exc
    return validate_and_load_csv_text(csv_text)


def analyze_csv(
    csv_path: Path | str,
    *,
    user_whitelist: Iterable[str] | None = None,
    existing_merchants: Iterable[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load and validate a CSV file, then run the full rule-based detection pipeline."""
    transactions = load_transactions_csv(csv_path)
    return run_pipeline(
        transactions,
        user_whitelist=user_whitelist,
        existing_merchants=existing_merchants,
        config=config,
    )
