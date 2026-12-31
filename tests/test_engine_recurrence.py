"""Tests for backend/engine/recurrence.py."""

from __future__ import annotations

import copy
import csv
from pathlib import Path

import pytest

from backend.engine import load_settings
from backend.engine.normalize import group_transactions_by_merchant
from backend.engine.recurrence import detect_recurrence

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
MESSY_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"


def _load_grouped_csv(path: Path) -> dict[str, list[dict]]:
    txs = []
    with path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rupees, paise = row["amount"].split(".")
            txs.append(
                {
                    "date": row["date"],
                    "merchant": row["merchant"],
                    "amount_paise": int(rupees) * 100 + int(paise),
                    "payment_type": row["payment_type"],
                }
            )
    return group_transactions_by_merchant(txs)


def test_monthly_regular_subscription_flagged() -> None:
    txs = [
        {"date": "2026-07-05", "amount_paise": 14900},
        {"date": "2026-08-05", "amount_paise": 14900},
        {"date": "2026-09-04", "amount_paise": 14900},
        {"date": "2026-10-05", "amount_paise": 14900},
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is True
    assert result["label"] == "subscription"
    assert result["cadence"] == "monthly"
    assert result["next_expected_date"] == "2026-11-05"
    assert "149.00" in result["reason"]


def test_weekly_regular_subscription_flagged() -> None:
    txs = [
        {"date": "2026-10-01", "amount_paise": 9900},
        {"date": "2026-10-08", "amount_paise": 9900},
        {"date": "2026-10-16", "amount_paise": 9900},  # 8 days (within 7 +/- 2)
        {"date": "2026-10-22", "amount_paise": 9900},  # 6 days (within 7 +/- 2)
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is True
    assert result["label"] == "subscription"
    assert result["cadence"] == "weekly"
    assert result["next_expected_date"] == "2026-10-29"


def test_yearly_regular_subscription_flagged() -> None:
    txs = [
        {"date": "2024-05-10", "amount_paise": 149900},
        {"date": "2025-05-10", "amount_paise": 149900},
        {"date": "2026-05-11", "amount_paise": 149900},
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is True
    assert result["label"] == "subscription"
    assert result["cadence"] == "yearly"
    assert result["next_expected_date"] == "2027-05-12"


def test_small_amount_drift_within_tolerance_still_flagged() -> None:
    txs = [
        {"date": "2026-07-10", "amount_paise": 19900},
        {"date": "2026-08-10", "amount_paise": 20000},
        {"date": "2026-09-10", "amount_paise": 20500},  # +2.5% from median 20000
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is True
    assert result["label"] == "subscription"


def test_swiggy_style_frequent_irregular_merchant_not_flagged() -> None:
    txs = [
        {"date": "2026-07-02", "amount_paise": 31000},
        {"date": "2026-07-04", "amount_paise": 64000},
        {"date": "2026-07-18", "amount_paise": 22500},
        {"date": "2026-07-19", "amount_paise": 49000},
        {"date": "2026-08-05", "amount_paise": 78000},
        {"date": "2026-08-09", "amount_paise": 19500},
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is False
    assert result["label"] == "not_subscription"
    assert result["next_expected_date"] is None


def test_same_amount_with_irregular_gaps_not_flagged() -> None:
    # Frequency + identical amount alone is NOT a subscription without regular gaps
    txs = [
        {"date": "2026-07-01", "amount_paise": 25000},
        {"date": "2026-07-02", "amount_paise": 25000},
        {"date": "2026-07-19", "amount_paise": 25000},
        {"date": "2026-07-22", "amount_paise": 25000},
        {"date": "2026-08-14", "amount_paise": 25000},
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is False
    assert result["has_regular_gaps"] is False
    assert result["amounts_consistent"] is True
    assert result["label"] == "not_subscription"


def test_regular_gaps_with_wildly_varying_amounts_not_flagged_as_steady_recurrence() -> None:
    txs = [
        {"date": "2026-07-10", "amount_paise": 142000},
        {"date": "2026-08-11", "amount_paise": 168500},
        {"date": "2026-09-10", "amount_paise": 194000},
        {"date": "2026-10-10", "amount_paise": 131000},
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is False
    assert result["has_regular_gaps"] is True
    assert result["amounts_consistent"] is False
    assert result["label"] == "not_subscription"


@pytest.mark.parametrize("count", [0, 1, 2])
def test_too_little_history_returns_not_enough_data(count: int) -> None:
    txs = [
        {"date": f"2026-0{i + 7}-05", "amount_paise": 14900}
        for i in range(count)
    ]
    result = detect_recurrence(txs)
    assert result["is_recurring"] is False
    assert result["label"] == "not_enough_data"
    assert "not enough data" in result["reason"].lower()
    assert result["next_expected_date"] is None


def test_reads_min_occurrences_from_config() -> None:
    cfg = copy.deepcopy(load_settings())
    cfg["recurrence"]["min_occurrences"] = 4
    txs = [
        {"date": "2026-07-05", "amount_paise": 14900},
        {"date": "2026-08-05", "amount_paise": 14900},
        {"date": "2026-09-05", "amount_paise": 14900},
    ]
    result = detect_recurrence(txs, config=cfg)
    assert result["is_recurring"] is False
    assert result["label"] == "not_enough_data"


def test_sample_csv_netflix_flagged_and_irregular_noise_not_flagged() -> None:
    for path in (CLEAN_CSV, MESSY_CSV):
        grouped = _load_grouped_csv(path)

        netflix = detect_recurrence(grouped["netflix"])
        assert netflix["is_recurring"] is True
        assert netflix["cadence"] == "monthly"
        assert netflix["next_expected_date"] == "2027-01-05"

        for noise_merchant in ("swiggy", "zomato", "amazon", "blinkit", "uber"):
            res = detect_recurrence(grouped[noise_merchant])
            assert res["is_recurring"] is False, f"{noise_merchant} should NOT be flagged"
            assert res["label"] == "not_subscription"


def test_detect_recurrence_rejects_float_amounts() -> None:
    with pytest.raises(TypeError):
        detect_recurrence(
            [
                {"date": "2026-07-05", "amount_paise": 149.0},
                {"date": "2026-08-05", "amount_paise": 149.0},
                {"date": "2026-09-05", "amount_paise": 149.0},
            ]
        )
