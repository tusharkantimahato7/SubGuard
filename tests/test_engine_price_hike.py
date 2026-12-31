"""Tests for backend/engine/price_hike.py."""

from __future__ import annotations

import copy
import csv
from pathlib import Path

import pytest

from backend.engine import load_settings
from backend.engine.normalize import group_transactions_by_merchant
from backend.engine.price_hike import detect_price_hike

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


def test_spotify_price_hike_flagged_with_exact_pct() -> None:
    for path in (CLEAN_CSV, MESSY_CSV):
        grouped = _load_grouped_csv(path)
        res = detect_price_hike(grouped["spotify"])
        assert res["is_price_hike"] is True
        assert res["label"] == "price_hike"
        assert res["earlier_median_paise"] == 11900
        assert res["latest_amount_paise"] == 17900
        assert res["increase_paise"] == 6000
        assert res["increase_pct"] == "50.42%"
        assert "50.42%" in res["reason"]
        assert "179.00" in res["reason"]
        assert "119.00" in res["reason"]
        assert res["next_expected_date"] == "2027-01-12"


def test_unknown_app_sharp_jump_flagged_with_exact_pct() -> None:
    grouped = _load_grouped_csv(CLEAN_CSV)
    res = detect_price_hike(grouped["zylosync app"])
    assert res["is_price_hike"] is True
    assert res["increase_pct"] == "202.02%"
    assert "202.02%" in res["reason"]


def test_minimum_three_charges_price_hike() -> None:
    txs = [
        {"date": "2026-09-01", "amount_paise": 10000},
        {"date": "2026-10-01", "amount_paise": 10000},
        {"date": "2026-11-01", "amount_paise": 12500},
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is True
    assert res["increase_pct"] == "25.00%"
    assert "25.00%" in res["reason"]


def test_exactly_at_threshold_is_not_flagged() -> None:
    # Default min_increase_pct is 15; strictly above threshold is required
    txs = [
        {"date": "2026-09-01", "amount_paise": 10000},
        {"date": "2026-10-01", "amount_paise": 10000},
        {"date": "2026-11-01", "amount_paise": 11500},  # exact +15.00%
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is False
    assert res["increase_pct"] == "15.00%"


def test_just_above_threshold_is_flagged() -> None:
    txs = [
        {"date": "2026-09-01", "amount_paise": 10000},
        {"date": "2026-10-01", "amount_paise": 10000},
        {"date": "2026-11-01", "amount_paise": 11600},  # +16.00% and +Rs 16 >= Rs 10
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is True
    assert res["increase_pct"] == "16.00%"


def test_small_absolute_rupee_increase_below_paise_floor_not_flagged() -> None:
    # +25% on Rs 20 is only +Rs 5 (500 paise < min_increase_paise 1000)
    txs = [
        {"date": "2026-09-01", "amount_paise": 2000},
        {"date": "2026-10-01", "amount_paise": 2000},
        {"date": "2026-11-01", "amount_paise": 2500},
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is False
    assert res["increase_pct"] == "25.00%"


def test_steady_subscription_not_flagged() -> None:
    grouped = _load_grouped_csv(CLEAN_CSV)
    res = detect_price_hike(grouped["netflix"])
    assert res["is_price_hike"] is False
    assert res["increase_pct"] == "0.00%"


def test_price_drop_not_flagged() -> None:
    txs = [
        {"date": "2026-09-01", "amount_paise": 29900},
        {"date": "2026-10-01", "amount_paise": 29900},
        {"date": "2026-11-01", "amount_paise": 19900},
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is False
    assert res["increase_paise"] == -10000


def test_irregular_merchant_jump_not_flagged_as_price_hike() -> None:
    txs = [
        {"date": "2026-07-02", "amount_paise": 20000},
        {"date": "2026-07-04", "amount_paise": 22000},
        {"date": "2026-07-19", "amount_paise": 21000},
        {"date": "2026-07-23", "amount_paise": 95000},
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is False
    assert res["label"] == "not_subscription"


@pytest.mark.parametrize("count", [0, 1, 2])
def test_too_little_history_returns_not_enough_data(count: int) -> None:
    txs = [
        {"date": f"2026-0{i + 7}-10", "amount_paise": 11900 + i * 6000}
        for i in range(count)
    ]
    res = detect_price_hike(txs)
    assert res["is_price_hike"] is False
    assert res["label"] == "not_enough_data"
    assert "not enough data" in res["reason"].lower()


def test_reads_threshold_from_config() -> None:
    cfg = copy.deepcopy(load_settings())
    cfg["price_hike"]["min_increase_pct"] = 60
    grouped = _load_grouped_csv(CLEAN_CSV)
    # Spotify is +50.42%, so raising threshold to 60% suppresses it
    res = detect_price_hike(grouped["spotify"], config=cfg)
    assert res["is_price_hike"] is False


def test_price_hike_rejects_float_amounts() -> None:
    with pytest.raises(TypeError):
        detect_price_hike(
            [
                {"date": "2026-07-10", "amount_paise": 119.0},
                {"date": "2026-08-10", "amount_paise": 119.0},
                {"date": "2026-09-10", "amount_paise": 179.0},
            ]
        )
