"""Essentials / whitelist filtering rule.

Matches merchants against essential keywords from config/settings.yaml plus an
optional user whitelist. Essentials (rent, electricity, broadband, insurance,
EMI, etc.) are never flagged as subscription traps, and normal/small amount
changes on essentials are ignored.

Must never import Flask or the database.
All keywords and tolerances come from config/settings.yaml. All money is integer paise.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from backend.engine import format_paise, load_settings
from backend.engine.normalize import normalize_merchant
from backend.engine.price_hike import compute_exact_pct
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
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid] + 1) // 2


def _word_boundary_match(keyword: str, text: str) -> bool:
    """Match a keyword on whole-word boundaries (so 'emi' won't match 'premium')."""
    if not keyword or not text:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])"
    return re.search(pattern, text) is not None


def is_essential_merchant(
    merchant: str,
    *,
    user_whitelist: Iterable[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether a merchant matches the user whitelist or config essential keywords."""
    settings = config if config is not None else load_settings()
    merchant_key = normalize_merchant(merchant, config=settings)
    if not merchant_key:
        return {
            "is_essential": False,
            "source": None,
            "matched_rule": None,
            "reason": "Empty merchant name.",
        }

    # 1. Check user whitelist first (exact normalized match or word-boundary match)
    if user_whitelist is not None:
        for entry in user_whitelist:
            if not isinstance(entry, str) or not entry.strip():
                continue
            wl_key = normalize_merchant(entry, config=settings)
            if not wl_key:
                continue
            if merchant_key == wl_key or _word_boundary_match(wl_key, merchant_key):
                return {
                    "is_essential": True,
                    "source": "user_whitelist",
                    "matched_rule": wl_key,
                    "reason": (
                        f"Whitelisted by user ('{wl_key}') — not flagged as a subscription trap."
                    ),
                }

    # 2. Check configured essential keywords on word boundaries
    keywords = settings.get("essentials", {}).get("keywords", [])
    for raw_kw in keywords:
        kw = str(raw_kw).strip().lower()
        if _word_boundary_match(kw, merchant_key):
            return {
                "is_essential": True,
                "source": "config_keyword",
                "matched_rule": kw,
                "reason": (
                    f"Essential bill (matched keyword '{kw}') — "
                    f"not flagged as a subscription trap."
                ),
            }

    return {
        "is_essential": False,
        "source": None,
        "matched_rule": None,
        "reason": "Merchant is not in essentials or user whitelist.",
    }


def evaluate_essential(
    merchant: str,
    transactions: list[dict[str, Any]],
    *,
    user_whitelist: Iterable[str] | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a merchant against essentials/whitelist and ignore small bill changes."""
    settings = config if config is not None else load_settings()
    match = is_essential_merchant(
        merchant,
        user_whitelist=user_whitelist,
        config=settings,
    )

    parsed = [
        (_ensure_date(tx["date"]), _ensure_paise(tx["amount_paise"]))
        for tx in transactions
    ]
    parsed.sort(key=lambda item: (item[0], item[1]))
    count = len(parsed)

    if not match["is_essential"]:
        return {
            "is_essential": False,
            "label": None,
            "source": None,
            "matched_rule": None,
            "flag_large_change": False,
            "change_pct": None,
            "reason": match["reason"],
            "next_expected_date": None,
            "charge_count": count,
        }

    small_tol_pct = int(settings["essentials"]["small_change_tolerance_pct"])

    dates = [d for d, _ in parsed]
    amounts = [a for _, a in parsed]

    next_date: str | None = None
    if count >= 2:
        gap_info = check_gap_regularity(dates, config=settings)
        if gap_info["has_regular_gaps"] and gap_info["median_gap_days"] is not None:
            next_date = (dates[-1] + timedelta(days=gap_info["median_gap_days"])).isoformat()

    flag_large_change = False
    change_pct_str: str | None = None
    reason = match["reason"]

    if count >= 2:
        latest_paise = amounts[-1]
        earlier_median_paise = _int_median(amounts[:-1])
        diff_paise = latest_paise - earlier_median_paise
        change_pct_str, _ = compute_exact_pct(diff_paise, earlier_median_paise)

        # Do NOT flag small amount changes on essentials (<= small_change_tolerance_pct)
        if diff_paise > 0 and (diff_paise * 100 > earlier_median_paise * small_tol_pct):
            flag_large_change = True
            reason = (
                f"{match['reason']} Note: latest bill Rs {format_paise(latest_paise)} is "
                f"{change_pct_str} above earlier median Rs {format_paise(earlier_median_paise)}."
            )
        elif diff_paise != 0:
            reason = (
                f"{match['reason']} Normal amount variation ({change_pct_str}) "
                f"is within the {small_tol_pct}% essentials tolerance and not flagged."
            )

    return {
        "is_essential": True,
        "label": "essential",
        "source": match["source"],
        "matched_rule": match["matched_rule"],
        "flag_large_change": flag_large_change,
        "change_pct": change_pct_str,
        "reason": reason,
        "next_expected_date": next_date,
        "charge_count": count,
    }
