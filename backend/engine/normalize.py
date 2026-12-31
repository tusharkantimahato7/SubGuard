"""Merchant name normalization and transaction grouping.

Must never import Flask or the database.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from typing import Any

from backend.engine import load_settings

_REF_TOKEN_RE = re.compile(r"(?:\s*[*#]\s*[A-Za-z0-9-]+)+\s*$")
_TRAILING_DIGITS_RE = re.compile(r"\s+\d{3,}\s*$")
_MULTI_SPACE_RE = re.compile(r"\s+")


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


def normalize_merchant(raw_name: str, config: dict[str, Any] | None = None) -> str:
    """Clean a raw bank/UPI merchant description into a canonical lowercase key.

    Examples:
        "NETFLIX.COM*8823"         -> "netflix"
        "UPI-NETFLIX.COM*4190"     -> "netflix"
        "BBPS BESCOM ELECTRICITY*401" -> "bescom electricity"
        "NEFT HOUSE RENT 7001"     -> "house rent"
    """
    if not isinstance(raw_name, str):
        raise TypeError(f"Merchant name must be str, got {type(raw_name).__name__}")

    settings = config if config is not None else load_settings()
    norm_cfg = settings.get("normalization", {})
    prefixes = norm_cfg.get("strip_prefixes", [])
    domains = sorted(norm_cfg.get("strip_domains", []), key=len, reverse=True)

    text = _MULTI_SPACE_RE.sub(" ", raw_name.strip())
    if not text:
        return ""

    # Strip known leading payment-rail prefixes (repeatedly, case-insensitively)
    changed = True
    while changed:
        changed = False
        upper = text.upper()
        for prefix in prefixes:
            if upper.startswith(prefix.upper()):
                text = text[len(prefix) :].lstrip()
                changed = True
                break

    # Strip trailing reference tokens like "*8823", "#4412", or trailing 3+ digit IDs
    changed = True
    while changed:
        changed = False
        updated = _REF_TOKEN_RE.sub("", text).strip()
        if updated != text:
            text = updated
            changed = True
        updated = _TRAILING_DIGITS_RE.sub("", text).strip()
        if updated != text:
            text = updated
            changed = True

    text = text.lower()

    # Strip configured domain suffixes (e.g. ".com", ".in", ".co.in")
    for domain in domains:
        dom = domain.lower()
        if text.endswith(dom):
            text = text[: -len(dom)].strip()
            break
        # Also remove domain suffix if followed by whitespace
        text = re.sub(rf"{re.escape(dom)}(?=\s)", "", text)

    # Replace leftover separator punctuation with spaces and collapse whitespace
    text = re.sub(r"[*#/|_]+", " ", text)
    text = text.strip(" .-")
    text = _MULTI_SPACE_RE.sub(" ", text)
    return text


def group_transactions_by_merchant(
    transactions: list[dict[str, Any]],
    config: dict[str, Any] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Normalize merchant names, validate types, group by merchant, and sort by date.

    Each input transaction must contain:
      - 'date': datetime.date or 'YYYY-MM-DD' string
      - 'merchant': raw merchant string
      - 'amount_paise': positive int (paise, never float)
    """
    settings = config if config is not None else load_settings()
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for tx in transactions:
        tx_date = _ensure_date(tx["date"])
        amount_paise = _ensure_paise(tx["amount_paise"])
        raw_merchant = tx["merchant"]
        clean_key = normalize_merchant(raw_merchant, config=settings)
        if not clean_key:
            continue
        item = dict(tx)
        item["date"] = tx_date
        item["amount_paise"] = amount_paise
        item["raw_merchant"] = raw_merchant
        item["merchant_key"] = clean_key
        grouped[clean_key].append(item)

    for key in grouped:
        grouped[key].sort(key=lambda t: (t["date"], t["amount_paise"]))

    return dict(grouped)
