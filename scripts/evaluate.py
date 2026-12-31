"""Evaluate SubGuard's detection engine against clean and messy sample datasets.

Runs the engine separately on transactions_clean.csv and transactions_messy.csv,
compares each run against data/answer_key/expected_labels.json, and prints
separate Hits, Misses, and False Flags tables plus raw JSON output for each.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.engine import load_settings  # noqa: E402
from backend.services.csv_validation import CSVValidationError, analyze_csv  # noqa: E402

DEFAULT_CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
DEFAULT_MESSY_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"
DEFAULT_ANSWER_KEY = ROOT_DIR / "data" / "answer_key" / "expected_labels.json"
DEFAULT_CONFIG = ROOT_DIR / "config" / "settings.yaml"

FLAG_LABELS = frozenset({"subscription", "price_hike", "trial_trap", "suspicious"})
BENIGN_LABELS = frozenset({"essential", "not_subscription", "not_enough_data"})

TABLE_HEADERS = ("Merchant", "Expected", "Predicted", "Next Expected Date", "Reason")


def load_answer_key(answer_key_path: Path | str) -> dict[str, Any]:
    """Load the expected merchant labels JSON file."""
    path = Path(answer_key_path)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("merchants"), dict):
        raise ValueError(f"Expected 'merchants' mapping in answer key: {path}")
    return data


def _categorize_prediction(expected: str, predicted: str) -> str:
    """Classify a merchant comparison as 'hit', 'false_flag', or 'miss'."""
    if predicted == expected:
        return "hit"
    if predicted in FLAG_LABELS and (expected in BENIGN_LABELS or expected == "<missing>"):
        return "false_flag"
    return "miss"


def evaluate_dataset(
    csv_path: Path | str,
    answer_key: dict[str, Any] | Path | str,
    *,
    dataset_name: str | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the pipeline on one CSV dataset and compare against the answer key."""
    resolved_csv = Path(csv_path)
    name = dataset_name or resolved_csv.name

    loaded_key = (
        load_answer_key(answer_key)
        if isinstance(answer_key, (str, Path))
        else answer_key
    )
    settings = config if config is not None else load_settings()

    raw_output = analyze_csv(resolved_csv, config=settings)
    expected_merchants: dict[str, Any] = loaded_key.get("merchants", {})
    predicted_merchants: dict[str, Any] = raw_output.get("merchants", {})

    all_keys = sorted(set(expected_merchants) | set(predicted_merchants))

    hits: list[dict[str, str]] = []
    misses: list[dict[str, str]] = []
    false_flags: list[dict[str, str]] = []

    for merchant_key in all_keys:
        expected_entry = expected_merchants.get(merchant_key)
        predicted_entry = predicted_merchants.get(merchant_key)

        expected_label = (
            str(expected_entry["expected_label"])
            if expected_entry is not None
            else "<missing>"
        )
        predicted_label = (
            str(predicted_entry["label"])
            if predicted_entry is not None
            else "<missing>"
        )

        merchant_display = (
            (predicted_entry.get("merchant") if predicted_entry else None)
            or (expected_entry.get("clean_name") if expected_entry else None)
            or merchant_key
        )
        next_expected_date = (
            (predicted_entry.get("next_expected_date") if predicted_entry else None)
            or "-"
        )
        reason = (
            (predicted_entry.get("reason") if predicted_entry else None)
            or "Merchant missing from engine output."
        )

        row = {
            "merchant_key": merchant_key,
            "merchant": str(merchant_display),
            "expected": expected_label,
            "predicted": predicted_label,
            "next_expected_date": str(next_expected_date),
            "reason": str(reason),
        }

        bucket = _categorize_prediction(expected_label, predicted_label)
        if bucket == "hit":
            hits.append(row)
        elif bucket == "false_flag":
            false_flags.append(row)
        else:
            misses.append(row)

    total_merchants = len(all_keys)
    accuracy_pct = (
        round((len(hits) / total_merchants) * 100.0, 1)
        if total_merchants > 0
        else 0.0
    )

    return {
        "dataset_name": name,
        "csv_path": str(resolved_csv),
        "total_merchants": total_merchants,
        "hits": hits,
        "misses": misses,
        "false_flags": false_flags,
        "accuracy_pct": accuracy_pct,
        "raw_output": raw_output,
    }


def _format_table(rows: list[dict[str, str]]) -> str:
    """Render Hits, Misses, or False Flags rows as an aligned ASCII table."""
    display_rows: list[tuple[str, str, str, str, str]]
    if rows:
        display_rows = [
            (
                r["merchant"],
                r["expected"],
                r["predicted"],
                r["next_expected_date"],
                r["reason"],
            )
            for r in rows
        ]
    else:
        display_rows = [("(none)", "-", "-", "-", "-")]

    widths = [len(header) for header in TABLE_HEADERS]
    for row in display_rows:
        for idx, value in enumerate(row):
            widths[idx] = max(widths[idx], len(value))

    def _render_row(cells: tuple[str, ...]) -> str:
        return " | ".join(cell.ljust(widths[idx]) for idx, cell in enumerate(cells))

    separator = "-+-".join("-" * width for width in widths)
    lines = [_render_row(TABLE_HEADERS), separator]
    lines.extend(_render_row(row) for row in display_rows)
    return "\n".join(lines)


def format_evaluation_report(evaluation: dict[str, Any]) -> str:
    """Format a complete evaluation report for one dataset."""
    name = evaluation["dataset_name"]
    csv_path = evaluation["csv_path"]
    total = evaluation["total_merchants"]
    hits = evaluation["hits"]
    misses = evaluation["misses"]
    false_flags = evaluation["false_flags"]
    accuracy_pct = evaluation["accuracy_pct"]
    raw_output = evaluation["raw_output"]

    banner = "=" * 80
    lines = [
        banner,
        f"Dataset: {name}",
        f"CSV Path: {csv_path}",
        f"Merchants: {total} | Hits: {len(hits)}/{total} ({accuracy_pct:.1f}%) | "
        f"Misses: {len(misses)} | False Flags: {len(false_flags)}",
        banner,
        "",
        f"Hits ({len(hits)}):",
        _format_table(hits),
        "",
        f"Misses ({len(misses)}):",
        _format_table(misses),
        "",
        f"False Flags ({len(false_flags)}):",
        _format_table(false_flags),
        "",
        f"Raw Output ({name}):",
        json.dumps(raw_output, indent=2),
        "",
    ]
    return "\n".join(lines)


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for scripts/evaluate.py."""
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate SubGuard merchant classification on clean and messy "
            "synthetic transaction CSVs."
        )
    )
    parser.add_argument(
        "--clean-csv",
        type=Path,
        default=DEFAULT_CLEAN_CSV,
        help=f"Path to clean transactions CSV (default: {DEFAULT_CLEAN_CSV})",
    )
    parser.add_argument(
        "--messy-csv",
        type=Path,
        default=DEFAULT_MESSY_CSV,
        help=f"Path to messy transactions CSV (default: {DEFAULT_MESSY_CSV})",
    )
    parser.add_argument(
        "--answer-key",
        type=Path,
        default=DEFAULT_ANSWER_KEY,
        help=f"Path to expected labels JSON (default: {DEFAULT_ANSWER_KEY})",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help=f"Path to settings YAML (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any misses or false flags occur.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run separate evaluations for clean and messy CSVs and print reports."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        settings = load_settings(args.config)
        answer_key = load_answer_key(args.answer_key)

        datasets = [
            ("transactions_clean.csv", args.clean_csv),
            ("transactions_messy.csv", args.messy_csv),
        ]

        evaluations = [
            evaluate_dataset(
                csv_path,
                answer_key,
                dataset_name=dataset_name,
                config=settings,
            )
            for dataset_name, csv_path in datasets
        ]
    except CSVValidationError as exc:
        print(f"CSV validation error: {exc}", file=sys.stderr)
        return 1
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Evaluation error: {exc}", file=sys.stderr)
        return 1

    for evaluation in evaluations:
        print(format_evaluation_report(evaluation))

    if args.strict and any(
        ev["misses"] or ev["false_flags"] for ev in evaluations
    ):
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
