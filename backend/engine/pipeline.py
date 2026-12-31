"""Detection pipeline orchestrator for SubGuard.

Combines normalization, essentials filtering, trial-trap detection, suspicious
spike detection, price-hike detection, and recurrence analysis using rules and
simple statistics configured in config/settings.yaml.

Must never import Flask, databases, CSV/I/O, or pathlib.
All monetary values are positive integer paise (never float).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from typing import Any

from backend.engine import format_paise, load_settings
from backend.engine.essentials import evaluate_essential
from backend.engine.normalize import group_transactions_by_merchant, normalize_merchant
from backend.engine.price_hike import compute_exact_pct, detect_price_hike
from backend.engine.recurrence import check_gap_regularity, detect_recurrence
from backend.engine.trial_trap import detect_trial_trap

CANONICAL_LABELS: tuple[str, ...] = (
    "essential",
    "trial_trap",
    "suspicious",
    "price_hike",
    "subscription",
    "not_enough_data",
    "not_subscription",
)

_STRICT_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _ensure_date(value: Any) -> date:
    if isinstance(value, datetime):
        raise TypeError("Expected date or YYYY-MM-DD str, got datetime")
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if not _STRICT_ISO_DATE_RE.match(cleaned):
            raise ValueError(
                f"Invalid date '{value}': expected strict YYYY-MM-DD format."
            )
        try:
            return date.fromisoformat(cleaned)
        except ValueError as exc:
            raise ValueError(f"Invalid calendar date '{value}': {exc}") from exc
    raise TypeError(f"Expected date or YYYY-MM-DD str, got {type(value).__name__}")


def _ensure_paise(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"amount_paise must be an int (never float), got {type(value).__name__}"
        )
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


def detect_suspicious(
    merchant: str,
    transactions: list[dict[str, Any]],
    *,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect a sharp unexplained charge jump from an unknown merchant."""
    settings = config if config is not None else load_settings()
    susp_cfg = settings["suspicious"]
    min_occurrences = int(susp_cfg["min_occurrences"])
    min_increase_pct = int(susp_cfg["min_increase_pct"])
    min_increase_paise = int(susp_cfg["min_increase_paise"])
    known_keys = {
        normalize_merchant(m, config=settings)
        for m in susp_cfg.get("known_merchants", [])
        if isinstance(m, str) and m.strip()
    }
    require_regular_gaps = bool(
        susp_cfg.get(
            "require_regular_gaps",
            settings.get("price_hike", {}).get("require_regular_gaps", True),
        )
    )

    parsed = [
        (_ensure_date(tx["date"]), _ensure_paise(tx["amount_paise"]))
        for tx in transactions
    ]
    parsed.sort(key=lambda item: (item[0], item[1]))
    count = len(parsed)

    if count < min_occurrences:
        return {
            "is_suspicious": False,
            "label": "not_enough_data",
            "reason": (
                f"Not enough data: only {count} charge(s) found "
                f"(need at least {min_occurrences} to check for suspicious jumps)."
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

    merchant_key = normalize_merchant(merchant, config=settings)
    dates = [d for d, _ in parsed]
    amounts = [a for _, a in parsed]
    latest_paise = amounts[-1]
    earlier_median_paise = _int_median(amounts[:-1])
    diff_paise = latest_paise - earlier_median_paise
    pct_str, pct_bps = compute_exact_pct(diff_paise, earlier_median_paise)

    if merchant_key in known_keys:
        return {
            "is_suspicious": False,
            "label": None,
            "reason": (
                f"Known merchant '{merchant_key}' is evaluated under price-hike rules "
                f"rather than unknown-merchant suspicious jump rules."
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

    gap_info = check_gap_regularity(dates, config=settings)
    has_regular_gaps = gap_info["has_regular_gaps"]
    cadence = gap_info["cadence"]
    median_gap = gap_info["median_gap_days"]

    if require_regular_gaps and not has_regular_gaps:
        return {
            "is_suspicious": False,
            "label": "not_subscription",
            "reason": (
                f"Irregular date gaps across {count} charges — "
                f"amount variation ({pct_str}) is not treated as a recurring charge jump."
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

    next_date = (
        (dates[-1] + timedelta(days=median_gap)).isoformat()
        if has_regular_gaps and median_gap is not None
        else None
    )

    above_pct = (
        diff_paise > 0 and (diff_paise * 100 > earlier_median_paise * min_increase_pct)
    )
    above_paise = diff_paise >= min_increase_paise

    if above_pct and above_paise:
        return {
            "is_suspicious": True,
            "label": "suspicious",
            "reason": (
                f"Suspicious sharp unexplained jump from unknown merchant: latest charge "
                f"Rs {format_paise(latest_paise)} is {pct_str} "
                f"(+Rs {format_paise(diff_paise)}) above the earlier median of "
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

    return {
        "is_suspicious": False,
        "label": None,
        "reason": (
            f"Charge change ({pct_str}) from unknown merchant does not exceed "
            f"suspicious thresholds (>{min_increase_pct}% and "
            f">=Rs {format_paise(min_increase_paise)})."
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


def _build_merchant_result(
    *,
    merchant_key: str,
    display_merchant: str,
    label: str,
    reason: str,
    next_expected_date: str | None,
    cadence: str | None,
    charge_count: int,
    latest_amount_paise: int | None,
    median_amount_paise: int | None,
    total_amount_paise: int,
    first_charge_date: str | None,
    last_charge_date: str | None,
    payment_types: list[str],
    raw_merchants: list[str],
) -> dict[str, Any]:
    return {
        "merchant_key": merchant_key,
        "merchant": display_merchant,
        "label": label,
        "reason": reason,
        "next_expected_date": next_expected_date,
        "cadence": cadence,
        "charge_count": charge_count,
        "latest_amount_paise": latest_amount_paise,
        "median_amount_paise": median_amount_paise,
        "total_amount_paise": total_amount_paise,
        "first_charge_date": first_charge_date,
        "last_charge_date": last_charge_date,
        "payment_types": payment_types,
        "raw_merchants": raw_merchants,
    }


def classify_merchant(
    merchant: str,
    transactions: list[dict[str, Any]],
    *,
    user_whitelist: Iterable[str] | None = None,
    existing_merchants: Iterable[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a single merchant's transactions using strict rule precedence."""
    settings = config if config is not None else load_settings()

    parsed: list[tuple[date, int]] = []
    observed_raw: list[str] = []
    payment_type_set: set[str] = set()

    for tx in transactions:
        tx_date = _ensure_date(tx["date"])
        amount_paise = _ensure_paise(tx["amount_paise"])
        parsed.append((tx_date, amount_paise))

        raw_val = tx.get("raw_merchant")
        if not isinstance(raw_val, str) or not raw_val.strip():
            raw_val = tx.get("merchant")
        if isinstance(raw_val, str) and raw_val.strip():
            observed_raw.append(raw_val.strip())

        pt_val = tx.get("payment_type")
        if isinstance(pt_val, str) and pt_val.strip():
            payment_type_set.add(pt_val.strip())

    parsed.sort(key=lambda item: (item[0], item[1]))
    count = len(parsed)
    dates = [d for d, _ in parsed]
    amounts = [a for _, a in parsed]

    merchant_key = normalize_merchant(merchant, config=settings)
    if observed_raw:
        raw_counts = Counter(observed_raw)
        display_merchant = min(
            raw_counts.items(), key=lambda item: (-item[1], item[0])
        )[0]
        raw_merchants = sorted(set(observed_raw))
    else:
        fallback = merchant.strip() or merchant_key
        display_merchant = fallback
        raw_merchants = [fallback] if fallback else []

    payment_types = sorted(payment_type_set)
    latest_amount_paise = amounts[-1] if amounts else None
    median_amount_paise = _int_median(amounts) if amounts else None
    total_amount_paise = sum(amounts)
    first_charge_date = dates[0].isoformat() if dates else None
    last_charge_date = dates[-1].isoformat() if dates else None

    if merchant_key == "":
        return _build_merchant_result(
            merchant_key="",
            display_merchant=merchant.strip(),
            label="not_enough_data",
            reason="Not enough data: empty merchant name after normalization.",
            next_expected_date=None,
            cadence=None,
            charge_count=count,
            latest_amount_paise=latest_amount_paise,
            median_amount_paise=median_amount_paise,
            total_amount_paise=total_amount_paise,
            first_charge_date=first_charge_date,
            last_charge_date=last_charge_date,
            payment_types=payment_types,
            raw_merchants=raw_merchants,
        )

    if count == 0:
        min_occ = int(settings["recurrence"]["min_occurrences"])
        return _build_merchant_result(
            merchant_key=merchant_key,
            display_merchant=display_merchant,
            label="not_enough_data",
            reason=f"Not enough data: 0 charges found (need at least {min_occ}).",
            next_expected_date=None,
            cadence=None,
            charge_count=0,
            latest_amount_paise=None,
            median_amount_paise=None,
            total_amount_paise=0,
            first_charge_date=None,
            last_charge_date=None,
            payment_types=[],
            raw_merchants=raw_merchants,
        )

    # Priority 1: Essential / user whitelist protection
    ess = evaluate_essential(
        merchant_key,
        transactions,
        user_whitelist=user_whitelist,
        config=settings,
    )
    if ess["is_essential"]:
        ess_cadence = (
            check_gap_regularity(dates, config=settings)["cadence"]
            if count >= 2
            else None
        )
        return _build_merchant_result(
            merchant_key=merchant_key,
            display_merchant=display_merchant,
            label="essential",
            reason=ess["reason"],
            next_expected_date=ess["next_expected_date"],
            cadence=ess_cadence,
            charge_count=count,
            latest_amount_paise=latest_amount_paise,
            median_amount_paise=median_amount_paise,
            total_amount_paise=total_amount_paise,
            first_charge_date=first_charge_date,
            last_charge_date=last_charge_date,
            payment_types=payment_types,
            raw_merchants=raw_merchants,
        )

    # Priority 2: Free-trial trap
    tt = detect_trial_trap(
        transactions,
        merchant=merchant_key,
        existing_merchants=existing_merchants,
        config=settings,
    )
    if tt["is_trial_trap"]:
        return _build_merchant_result(
            merchant_key=merchant_key,
            display_merchant=display_merchant,
            label="trial_trap",
            reason=tt["reason"],
            next_expected_date=tt["next_expected_date"],
            cadence=None,
            charge_count=count,
            latest_amount_paise=latest_amount_paise,
            median_amount_paise=median_amount_paise,
            total_amount_paise=total_amount_paise,
            first_charge_date=first_charge_date,
            last_charge_date=last_charge_date,
            payment_types=payment_types,
            raw_merchants=raw_merchants,
        )

    # Priority 3: Suspicious unexplained jump from unknown merchant
    susp = detect_suspicious(merchant_key, transactions, config=settings)
    if susp["is_suspicious"]:
        return _build_merchant_result(
            merchant_key=merchant_key,
            display_merchant=display_merchant,
            label="suspicious",
            reason=susp["reason"],
            next_expected_date=susp["next_expected_date"],
            cadence=susp["cadence"],
            charge_count=count,
            latest_amount_paise=latest_amount_paise,
            median_amount_paise=median_amount_paise,
            total_amount_paise=total_amount_paise,
            first_charge_date=first_charge_date,
            last_charge_date=last_charge_date,
            payment_types=payment_types,
            raw_merchants=raw_merchants,
        )

    # Priority 4: Price hike on recurring merchant
    ph = detect_price_hike(transactions, config=settings)
    if ph["is_price_hike"]:
        return _build_merchant_result(
            merchant_key=merchant_key,
            display_merchant=display_merchant,
            label="price_hike",
            reason=ph["reason"],
            next_expected_date=ph["next_expected_date"],
            cadence=ph["cadence"],
            charge_count=count,
            latest_amount_paise=latest_amount_paise,
            median_amount_paise=median_amount_paise,
            total_amount_paise=total_amount_paise,
            first_charge_date=first_charge_date,
            last_charge_date=last_charge_date,
            payment_types=payment_types,
            raw_merchants=raw_merchants,
        )

    # Priority 5: Recurrence (subscription / not_enough_data / not_subscription)
    rec = detect_recurrence(transactions, config=settings)
    return _build_merchant_result(
        merchant_key=merchant_key,
        display_merchant=display_merchant,
        label=rec["label"],
        reason=rec["reason"],
        next_expected_date=rec["next_expected_date"],
        cadence=rec["cadence"],
        charge_count=count,
        latest_amount_paise=latest_amount_paise,
        median_amount_paise=median_amount_paise,
        total_amount_paise=total_amount_paise,
        first_charge_date=first_charge_date,
        last_charge_date=last_charge_date,
        payment_types=payment_types,
        raw_merchants=raw_merchants,
    )


def run_pipeline(
    transactions: list[dict[str, Any]],
    *,
    user_whitelist: Iterable[str] | None = None,
    existing_merchants: Iterable[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Group transactions by normalized merchant and classify each merchant."""
    settings = config if config is not None else load_settings()

    for tx in transactions:
        _ensure_date(tx["date"])
        _ensure_paise(tx["amount_paise"])

    grouped = group_transactions_by_merchant(transactions, config=settings)

    results: list[dict[str, Any]] = []
    for merchant_key in sorted(grouped.keys()):
        tx_list = grouped[merchant_key]
        res = classify_merchant(
            merchant_key,
            tx_list,
            user_whitelist=user_whitelist,
            existing_merchants=existing_merchants,
            config=settings,
        )
        results.append(res)

    merchants = {res["merchant_key"]: res for res in results}
    label_counts = {label: 0 for label in CANONICAL_LABELS}
    for res in results:
        label_counts[res["label"]] += 1

    return {
        "merchants": merchants,
        "results": results,
        "summary": {
            "transaction_count": sum(res["charge_count"] for res in results),
            "merchant_count": len(results),
            "label_counts": label_counts,
        },
    }
