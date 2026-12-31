"""Price hike detection rule.

Compares the latest charge against the median of earlier charges for the same
merchant. Flags when the increase is strictly above the configured percentage
and paise thresholds (and, when enabled, on a regular billing cadence).

Must never import Flask or the database.
All thresholds come from config/settings.yaml. All money is integer paise.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from backend.engine import format_paise, load_settings
from backend.engine.recurrence import check_gap_regularity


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


def compute_exact_pct(diff_paise: int, baseline_paise: int) -> tuple[str, int]:
    """Compute exact percentage change using Decimal (no float rounding drift).

    Returns:
        (formatted_str, basis_points) e.g. ("50.42%", 5042)
    """
    pct_dec = (
        Decimal(diff_paise) * Decimal(100) / Decimal(baseline_paise)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    bps = int((pct_dec * Decimal(100)).to_integral_value(rounding=ROUND_HALF_UP))
    return f"{pct_dec}%", bps


def detect_price_hike(
    transactions: list[dict[str, Any]],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect whether a merchant's latest charge is a price hike over earlier charges."""
    settings = config if config is not None else load_settings()
    hike_cfg = settings["price_hike"]
    min_occurrences = int(hike_cfg["min_occurrences"])
    min_increase_pct = int(hike_cfg["min_increase_pct"])
    min_increase_paise = int(hike_cfg["min_increase_paise"])
    require_regular_gaps = bool(hike_cfg.get("require_regular_gaps", True))

    parsed = [
        (_ensure_date(tx["date"]), _ensure_paise(tx["amount_paise"]))
        for tx in transactions
    ]
    parsed.sort(key=lambda item: (item[0], item[1]))
    count = len(parsed)

    if count < min_occurrences:
        return {
            "is_price_hike": False,
            "label": "not_enough_data",
            "reason": (
                f"Not enough data: only {count} charge(s) found "
                f"(need at least {min_occurrences} to check for a price hike)."
            ),
            "latest_amount_paise": parsed[-1][1] if parsed else None,
            "earlier_median_paise": None,
            "increase_paise": 0,
            "increase_pct": "0.00%",
            "increase_pct_bps": 0,
            "next_expected_date": None,
            "cadence": None,
            "charge_count": count,
        }

    dates = [d for d, _ in parsed]
    amounts = [a for _, a in parsed]
    latest_paise = amounts[-1]
    earlier_median_paise = _int_median(amounts[:-1])
    diff_paise = latest_paise - earlier_median_paise
    pct_str, pct_bps = compute_exact_pct(diff_paise, earlier_median_paise)

    gap_info = check_gap_regularity(dates, config=settings)
    has_regular_gaps = gap_info["has_regular_gaps"]
    cadence = gap_info["cadence"]
    median_gap = gap_info["median_gap_days"]

    if require_regular_gaps and not has_regular_gaps:
        return {
            "is_price_hike": False,
            "label": "not_subscription",
            "reason": (
                f"Irregular date gaps across {count} charges — "
                f"amount change ({pct_str}) is not treated as a recurring price hike."
            ),
            "latest_amount_paise": latest_paise,
            "earlier_median_paise": earlier_median_paise,
            "increase_paise": diff_paise,
            "increase_pct": pct_str,
            "increase_pct_bps": pct_bps,
            "next_expected_date": None,
            "cadence": None,
            "charge_count": count,
        }

    # Strictly above percentage threshold (pure integer cross-multiplication)
    # and at least min_increase_paise
    above_pct = diff_paise > 0 and (diff_paise * 100 > earlier_median_paise * min_increase_pct)
    above_paise = diff_paise >= min_increase_paise

    next_date = (
        (dates[-1] + timedelta(days=median_gap)).isoformat()
        if has_regular_gaps and median_gap is not None
        else None
    )

    if above_pct and above_paise:
        return {
            "is_price_hike": True,
            "label": "price_hike",
            "reason": (
                f"Price hike detected: latest charge Rs {format_paise(latest_paise)} is "
                f"{pct_str} (+Rs {format_paise(diff_paise)}) above the earlier median of "
                f"Rs {format_paise(earlier_median_paise)}."
            ),
            "latest_amount_paise": latest_paise,
            "earlier_median_paise": earlier_median_paise,
            "increase_paise": diff_paise,
            "increase_pct": pct_str,
            "increase_pct_bps": pct_bps,
            "next_expected_date": next_date,
            "cadence": cadence,
            "charge_count": count,
        }

    if diff_paise <= 0:
        reason = (
            f"No price hike: latest charge Rs {format_paise(latest_paise)} is not above "
            f"the earlier median of Rs {format_paise(earlier_median_paise)} ({pct_str})."
        )
    else:
        reason = (
            f"No price hike flagged: latest charge Rs {format_paise(latest_paise)} is "
            f"{pct_str} (+Rs {format_paise(diff_paise)}) over earlier median "
            f"Rs {format_paise(earlier_median_paise)}, within thresholds "
            f"(>{min_increase_pct}% and >=Rs {format_paise(min_increase_paise)})."
        )

    return {
        "is_price_hike": False,
        "label": None,
        "reason": reason,
        "latest_amount_paise": latest_paise,
        "earlier_median_paise": earlier_median_paise,
        "increase_paise": diff_paise,
        "increase_pct": pct_str,
        "increase_pct_bps": pct_bps,
        "next_expected_date": next_date,
        "cadence": cadence,
        "charge_count": count,
    }
