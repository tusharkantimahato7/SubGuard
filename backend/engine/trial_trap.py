"""Free-trial trap detection rule.

Flags a new merchant that starts with a tiny initial charge (e.g. Rs 1-Rs 50)
followed by a much larger charge roughly 7 days later (configurable window).

Must never import Flask or the database.
All thresholds come from config/settings.yaml. All money is integer paise.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from backend.engine import format_paise, load_settings
from backend.engine.normalize import normalize_merchant


def _ensure_date(value: date | str) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value.strip())
    raise TypeError(f"Expected date or YYYY-MM-DD str, got {type(value).__name__}")


def _ensure_paise(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"amount_paise must be an int (never float), got {type(value).__name__}")
    if value <= 0:
        raise ValueError(f"amount_paise must be positive, got {value}")
    return value


def detect_trial_trap(
    transactions: list[dict[str, Any]],
    *,
    merchant: str | None = None,
    existing_merchants: Iterable[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect a free-trial trap pattern for a single merchant's transactions."""
    settings = config if config is not None else load_settings()
    tt_cfg = settings["trial_trap"]
    min_occurrences = int(tt_cfg["min_occurrences"])
    max_new_charges = int(tt_cfg["max_new_merchant_charges"])
    max_initial_paise = int(tt_cfg["max_initial_amount_paise"])
    min_multiplier = int(tt_cfg["min_jump_multiplier"])
    min_converted_paise = int(tt_cfg["min_converted_amount_paise"])
    min_trial_days = int(tt_cfg["min_trial_days"])
    max_trial_days = int(tt_cfg["max_trial_days"])
    assumed_renewal_days = int(tt_cfg["assumed_renewal_days"])

    parsed = [
        (_ensure_date(tx["date"]), _ensure_paise(tx["amount_paise"]))
        for tx in transactions
    ]
    parsed.sort(key=lambda item: (item[0], item[1]))
    count = len(parsed)

    if count < min_occurrences:
        return {
            "is_trial_trap": False,
            "label": "not_enough_data",
            "reason": (
                f"Not enough data: only {count} charge(s) found "
                f"(need at least {min_occurrences} to detect a trial trap)."
            ),
            "initial_amount_paise": parsed[0][1] if parsed else None,
            "converted_amount_paise": None,
            "trial_gap_days": None,
            "next_expected_date": None,
            "charge_count": count,
        }

    # Check "new merchant" condition against optional existing_merchants list
    if merchant is not None and existing_merchants is not None:
        merchant_key = normalize_merchant(merchant, config=settings)
        known_keys = {
            normalize_merchant(m, config=settings)
            for m in existing_merchants
            if isinstance(m, str) and m.strip()
        }
        if merchant_key in known_keys:
            return {
                "is_trial_trap": False,
                "label": None,
                "reason": "Merchant already exists in prior history — not a new trial-trap merchant.",
                "initial_amount_paise": parsed[0][1],
                "converted_amount_paise": parsed[1][1],
                "trial_gap_days": (parsed[1][0] - parsed[0][0]).days,
                "next_expected_date": None,
                "charge_count": count,
            }

    if count > max_new_charges:
        return {
            "is_trial_trap": False,
            "label": None,
            "reason": (
                f"Merchant has {count} charges (more than new-merchant limit {max_new_charges}) "
                f"— not treated as a new trial trap."
            ),
            "initial_amount_paise": parsed[0][1],
            "converted_amount_paise": parsed[1][1],
            "trial_gap_days": (parsed[1][0] - parsed[0][0]).days,
            "next_expected_date": None,
            "charge_count": count,
        }

    first_date, first_paise = parsed[0]
    second_date, second_paise = parsed[1]
    gap_days = (second_date - first_date).days

    tiny_first = first_paise <= max_initial_paise
    in_trial_window = min_trial_days <= gap_days <= max_trial_days
    big_jump = (
        second_paise >= min_converted_paise
        and second_paise >= first_paise * min_multiplier
    )

    if tiny_first and in_trial_window and big_jump:
        last_date = parsed[-1][0]
        next_date = (last_date + timedelta(days=assumed_renewal_days)).isoformat()
        return {
            "is_trial_trap": True,
            "label": "trial_trap",
            "reason": (
                f"Possible free-trial trap: new merchant charged a tiny "
                f"Rs {format_paise(first_paise)} on {first_date.isoformat()}, followed "
                f"{gap_days} days later by Rs {format_paise(second_paise)} on "
                f"{second_date.isoformat()}."
            ),
            "initial_amount_paise": first_paise,
            "converted_amount_paise": second_paise,
            "trial_gap_days": gap_days,
            "next_expected_date": next_date,
            "charge_count": count,
        }

    reasons: list[str] = []
    if not tiny_first:
        reasons.append(
            f"first charge Rs {format_paise(first_paise)} exceeds tiny-trial cap "
            f"Rs {format_paise(max_initial_paise)}"
        )
    if not in_trial_window:
        reasons.append(
            f"{gap_days}-day gap is outside trial window ({min_trial_days}-{max_trial_days} days)"
        )
    if not big_jump:
        reasons.append(
            f"second charge Rs {format_paise(second_paise)} does not meet jump criteria "
            f"(>={min_multiplier}x initial and >=Rs {format_paise(min_converted_paise)})"
        )

    return {
        "is_trial_trap": False,
        "label": None,
        "reason": "Not a trial trap: " + "; ".join(reasons) + ".",
        "initial_amount_paise": first_paise,
        "converted_amount_paise": second_paise,
        "trial_gap_days": gap_days,
        "next_expected_date": None,
        "charge_count": count,
    }
