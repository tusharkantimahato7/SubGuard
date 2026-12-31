"""Recurring charge detection rule (consistent gaps AND similar amounts).

Must never import Flask or the database.
All thresholds come from config/settings.yaml. All money is integer paise.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from backend.engine import format_paise, load_settings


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


def _int_median(values: list[int]) -> int:
    """Return integer median (rounded half-up for even counts) without floats."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid] + 1) // 2


def check_gap_regularity(
    dates: list[date],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether sorted transaction dates match a configured recurring cycle."""
    settings = config if config is not None else load_settings()
    rec_cfg = settings["recurrence"]
    cycles = rec_cfg["cycles"]
    min_matching_gap_pct = int(rec_cfg["min_matching_gap_pct"])

    ordered = sorted(dates)
    gaps = [(ordered[i] - ordered[i - 1]).days for i in range(1, len(ordered))]
    if not gaps:
        return {
            "has_regular_gaps": False,
            "cadence": None,
            "gaps": [],
            "matching_gaps": [],
            "median_gap_days": None,
        }

    best: tuple[int, int, str, list[int]] | None = None
    for cycle_name, spec in cycles.items():
        target = int(spec["target_days"])
        tolerance = int(spec["tolerance_days"])
        lo = target - tolerance
        hi = target + tolerance
        matching = [g for g in gaps if lo <= g <= hi]

        # Integer percentage check: matching/total >= min_matching_gap_pct/100
        if len(matching) * 100 >= len(gaps) * min_matching_gap_pct:
            total_distance = sum(abs(g - target) for g in matching)
            candidate = (len(matching), -total_distance, cycle_name, matching)
            if best is None or candidate[:2] > best[:2]:
                best = candidate

    if best is None:
        return {
            "has_regular_gaps": False,
            "cadence": None,
            "gaps": gaps,
            "matching_gaps": [],
            "median_gap_days": _int_median(gaps),
        }

    _, _, cycle_name, matching = best
    return {
        "has_regular_gaps": True,
        "cadence": cycle_name,
        "gaps": gaps,
        "matching_gaps": matching,
        "median_gap_days": _int_median(matching),
    }


def check_amount_consistency(
    amounts_paise: list[int],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether all amounts stay within amount_tolerance_pct of the median."""
    settings = config if config is not None else load_settings()
    tolerance_pct = int(settings["recurrence"]["amount_tolerance_pct"])

    median_paise = _int_median(amounts_paise)
    # Pure integer cross-multiplication: |a - median| / median <= tolerance_pct / 100
    consistent = all(
        abs(amt - median_paise) * 100 <= median_paise * tolerance_pct
        for amt in amounts_paise
    )
    return {
        "amounts_consistent": consistent,
        "median_amount_paise": median_paise,
        "min_amount_paise": min(amounts_paise),
        "max_amount_paise": max(amounts_paise),
        "tolerance_pct": tolerance_pct,
    }


def detect_recurrence(
    transactions: list[dict[str, Any]],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Determine if a single merchant's transactions form a steady recurring subscription.

    Requires BOTH:
      - At least recurrence.min_occurrences charges
      - Consistent date gaps matching a configured cycle (weekly/monthly/yearly)
      - Similar amounts within recurrence.amount_tolerance_pct of median amount
    """
    settings = config if config is not None else load_settings()
    min_occurrences = int(settings["recurrence"]["min_occurrences"])

    parsed = [
        (_ensure_date(tx["date"]), _ensure_paise(tx["amount_paise"]))
        for tx in transactions
    ]
    parsed.sort(key=lambda item: (item[0], item[1]))
    count = len(parsed)

    if count == 0:
        return {
            "is_recurring": False,
            "label": "not_enough_data",
            "cadence": None,
            "has_regular_gaps": False,
            "amounts_consistent": False,
            "reason": f"Not enough data: 0 charges found (need at least {min_occurrences}).",
            "next_expected_date": None,
            "charge_count": 0,
            "median_amount_paise": None,
            "median_gap_days": None,
        }

    dates = [d for d, _ in parsed]
    amounts = [a for _, a in parsed]
    median_paise = _int_median(amounts)

    if count < min_occurrences:
        return {
            "is_recurring": False,
            "label": "not_enough_data",
            "cadence": None,
            "has_regular_gaps": False,
            "amounts_consistent": False,
            "reason": (
                f"Not enough data: only {count} charge(s) found "
                f"(need at least {min_occurrences} to confirm recurrence)."
            ),
            "next_expected_date": None,
            "charge_count": count,
            "median_amount_paise": median_paise,
            "median_gap_days": None,
        }

    gap_info = check_gap_regularity(dates, config=settings)
    amt_info = check_amount_consistency(amounts, config=settings)

    has_regular_gaps = gap_info["has_regular_gaps"]
    amounts_consistent = amt_info["amounts_consistent"]
    cadence = gap_info["cadence"]
    median_gap = gap_info["median_gap_days"]
    tol_pct = amt_info["tolerance_pct"]

    if has_regular_gaps and amounts_consistent:
        next_date = (dates[-1] + timedelta(days=median_gap)).isoformat()
        return {
            "is_recurring": True,
            "label": "subscription",
            "cadence": cadence,
            "has_regular_gaps": True,
            "amounts_consistent": True,
            "reason": (
                f"{count} {cadence} charges about every {median_gap} days "
                f"for ~Rs {format_paise(median_paise)}."
            ),
            "next_expected_date": next_date,
            "charge_count": count,
            "median_amount_paise": median_paise,
            "median_gap_days": median_gap,
        }

    if has_regular_gaps and not amounts_consistent:
        reason = (
            f"Regular {cadence} gaps (~{median_gap} days) across {count} charges, "
            f"but amounts vary from Rs {format_paise(amt_info['min_amount_paise'])} "
            f"to Rs {format_paise(amt_info['max_amount_paise'])} "
            f"(outside {tol_pct}% tolerance)."
        )
    elif not has_regular_gaps and amounts_consistent:
        reason = (
            f"Similar amounts (~Rs {format_paise(median_paise)}) across {count} charges, "
            f"but date gaps are irregular — not a steady subscription."
        )
    else:
        reason = (
            f"Irregular date gaps and varying amounts "
            f"(Rs {format_paise(amt_info['min_amount_paise'])}-"
            f"{format_paise(amt_info['max_amount_paise'])}) across {count} charges "
            f"— not a subscription."
        )

    return {
        "is_recurring": False,
        "label": "not_subscription",
        "cadence": cadence,
        "has_regular_gaps": has_regular_gaps,
        "amounts_consistent": amounts_consistent,
        "reason": reason,
        "next_expected_date": None,
        "charge_count": count,
        "median_amount_paise": median_paise,
        "median_gap_days": median_gap,
    }
