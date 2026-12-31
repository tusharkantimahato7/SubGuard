"""Tests for backend/engine/trial_trap.py."""

from __future__ import annotations

import copy
import csv
from pathlib import Path

import pytest

from backend.engine import load_settings
from backend.engine.normalize import group_transactions_by_merchant
from backend.engine.trial_trap import detect_trial_trap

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


def test_focuscraft_trial_trap_flagged_in_clean_and_messy_csv() -> None:
    for path in (CLEAN_CSV, MESSY_CSV):
        grouped = _load_grouped_csv(path)
        res = detect_trial_trap(grouped["focuscraft pro"], merchant="focuscraft pro")
        assert res["is_trial_trap"] is True
        assert res["label"] == "trial_trap"
        assert res["initial_amount_paise"] == 200
        assert res["converted_amount_paise"] == 49900
        assert res["trial_gap_days"] == 7
        assert res["next_expected_date"] == "2027-01-10"
        assert "2.00" in res["reason"]
        assert "499.00" in res["reason"]
        assert "7 days" in res["reason"]


def test_trial_trap_with_one_post_trial_renewal_still_flagged() -> None:
    txs = [
        {"date": "2026-11-04", "amount_paise": 200},
        {"date": "2026-11-11", "amount_paise": 49900},
        {"date": "2026-12-11", "amount_paise": 49900},
    ]
    res = detect_trial_trap(txs, merchant="NewYogaApp")
    assert res["is_trial_trap"] is True
    assert res["label"] == "trial_trap"
    assert res["next_expected_date"] == "2027-01-10"


@pytest.mark.parametrize(
    "gap_days,expected",
    [
        (0, False),
        (2, False),
        (3, True),
        (7, True),
        (14, True),
        (15, False),
        (30, False),
    ],
)
def test_trial_window_boundaries(gap_days: int, expected: bool) -> None:
    txs = [
        {"date": "2026-12-01", "amount_paise": 200},
        {"date": f"2026-12-{1 + gap_days:02d}", "amount_paise": 49900},
    ]
    res = detect_trial_trap(txs, merchant="TrialApp")
    assert res["is_trial_trap"] is expected


def test_large_first_charge_not_flagged() -> None:
    # First charge Rs 100 exceeds max_initial_amount_paise (Rs 50)
    txs = [
        {"date": "2026-12-01", "amount_paise": 10000},
        {"date": "2026-12-08", "amount_paise": 60000},
    ]
    res = detect_trial_trap(txs, merchant="RegularShop")
    assert res["is_trial_trap"] is False


def test_small_second_charge_not_flagged() -> None:
    # Second charge Rs 60 is below both 5x multiplier and Rs 100 converted floor
    txs = [
        {"date": "2026-12-01", "amount_paise": 2000},
        {"date": "2026-12-08", "amount_paise": 6000},
    ]
    res = detect_trial_trap(txs, merchant="TinyCafe")
    assert res["is_trial_trap"] is False


def test_reversed_amounts_not_flagged() -> None:
    txs = [
        {"date": "2026-12-01", "amount_paise": 49900},
        {"date": "2026-12-08", "amount_paise": 200},
    ]
    res = detect_trial_trap(txs, merchant="ReverseApp")
    assert res["is_trial_trap"] is False


def test_existing_merchant_not_flagged_as_new_trial_trap() -> None:
    txs = [
        {"date": "2026-12-04", "amount_paise": 200},
        {"date": "2026-12-11", "amount_paise": 49900},
    ]
    res = detect_trial_trap(
        txs,
        merchant="UPI/FOCUSCRAFT PRO*8874",
        existing_merchants={"FocusCraft Pro"},
    )
    assert res["is_trial_trap"] is False


def test_long_history_merchant_not_flagged_as_new_trial_trap() -> None:
    # 5 charges > max_new_merchant_charges (3)
    txs = [
        {"date": "2026-08-01", "amount_paise": 200},
        {"date": "2026-08-08", "amount_paise": 49900},
        {"date": "2026-09-08", "amount_paise": 49900},
        {"date": "2026-10-08", "amount_paise": 49900},
        {"date": "2026-11-08", "amount_paise": 49900},
    ]
    res = detect_trial_trap(txs, merchant="OldApp")
    assert res["is_trial_trap"] is False


def test_single_charge_returns_not_enough_data() -> None:
    txs = [{"date": "2026-12-04", "amount_paise": 200}]
    res = detect_trial_trap(txs, merchant="OnlyOnceApp")
    assert res["is_trial_trap"] is False
    assert res["label"] == "not_enough_data"
    assert "not enough data" in res["reason"].lower()


def test_reads_cap_from_config() -> None:
    cfg = copy.deepcopy(load_settings())
    cfg["trial_trap"]["max_initial_amount_paise"] = 100  # Rs 1 cap
    txs = [
        {"date": "2026-12-04", "amount_paise": 200},  # Rs 2 now exceeds cap
        {"date": "2026-12-11", "amount_paise": 49900},
    ]
    res = detect_trial_trap(txs, merchant="FocusCraft Pro", config=cfg)
    assert res["is_trial_trap"] is False


def test_trial_trap_rejects_float_amounts() -> None:
    with pytest.raises(TypeError):
        detect_trial_trap(
            [
                {"date": "2026-12-04", "amount_paise": 2.0},
                {"date": "2026-12-11", "amount_paise": 499.0},
            ]
        )
