"""Tests for backend/engine/essentials.py."""

from __future__ import annotations

import copy
import csv
from pathlib import Path

import pytest

from backend.engine import load_settings
from backend.engine.essentials import evaluate_essential, is_essential_merchant
from backend.engine.normalize import group_transactions_by_merchant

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


@pytest.mark.parametrize(
    "merchant,expected_kw",
    [
        ("House Rent", "rent"),
        ("NEFT HOUSE RENT 7001", "rent"),
        ("BESCOM Electricity", "electricity"),
        ("BBPS BESCOM ELECTRICITY*401", "electricity"),
        ("Airtel Broadband", "broadband"),
        ("UPI-AIRTEL BROADBAND*209", "broadband"),
        ("LIC Term Insurance", "insurance"),
        ("HDFC Home Loan EMI", "emi"),
    ],
)
def test_config_essential_keywords_match(merchant: str, expected_kw: str) -> None:
    res = is_essential_merchant(merchant)
    assert res["is_essential"] is True
    assert res["source"] == "config_keyword"
    assert res["matched_rule"] == expected_kw


@pytest.mark.parametrize(
    "merchant",
    [
        "Netflix",
        "Spotify",
        "Spotify Premium",  # must NOT false-match 'emi' inside 'premium'
        "Torrent Cloud",    # must NOT false-match 'rent' inside 'torrent'
        "ZyloSync App",
        "FocusCraft Pro",
        "Swiggy",
    ],
)
def test_non_essentials_and_word_boundary_protection(merchant: str) -> None:
    res = is_essential_merchant(merchant)
    assert res["is_essential"] is False
    assert res["source"] is None


def test_user_whitelist_matches_custom_merchant_even_with_messy_name() -> None:
    res = is_essential_merchant(
        "UPI-SOCIETY MAINTENANCE*991",
        user_whitelist=["Society Maintenance"],
    )
    assert res["is_essential"] is True
    assert res["source"] == "user_whitelist"
    assert res["matched_rule"] == "society maintenance"


def test_sample_csv_essentials_not_flagged_for_small_variation() -> None:
    for path in (CLEAN_CSV, MESSY_CSV):
        grouped = _load_grouped_csv(path)
        for key in ("house rent", "bescom electricity", "airtel broadband"):
            res = evaluate_essential(key, grouped[key])
            assert res["is_essential"] is True
            assert res["label"] == "essential"
            assert res["flag_large_change"] is False
            assert res["next_expected_date"] is not None


def test_small_amount_increase_on_essential_not_flagged() -> None:
    # +20% seasonal electricity jump is within small_change_tolerance_pct (40%)
    txs = [
        {"date": "2026-07-10", "amount_paise": 150000},
        {"date": "2026-08-10", "amount_paise": 150000},
        {"date": "2026-09-10", "amount_paise": 180000},
    ]
    res = evaluate_essential("BESCOM Electricity", txs)
    assert res["is_essential"] is True
    assert res["label"] == "essential"
    assert res["flag_large_change"] is False
    assert res["change_pct"] == "20.00%"


def test_large_amount_jump_on_essential_keeps_essential_label_with_note() -> None:
    # +120% jump exceeds 40% tolerance: still 'essential' (not a trap), but notes the spike
    txs = [
        {"date": "2026-07-10", "amount_paise": 150000},
        {"date": "2026-08-10", "amount_paise": 150000},
        {"date": "2026-09-10", "amount_paise": 330000},
    ]
    res = evaluate_essential("BESCOM Electricity", txs)
    assert res["is_essential"] is True
    assert res["label"] == "essential"
    assert res["flag_large_change"] is True
    assert res["change_pct"] == "120.00%"
    assert "120.00%" in res["reason"]


def test_non_essential_evaluate_returns_false() -> None:
    txs = [
        {"date": "2026-07-05", "amount_paise": 14900},
        {"date": "2026-08-05", "amount_paise": 14900},
        {"date": "2026-09-05", "amount_paise": 14900},
    ]
    res = evaluate_essential("Netflix", txs)
    assert res["is_essential"] is False
    assert res["label"] is None


def test_reads_keywords_from_config() -> None:
    cfg = copy.deepcopy(load_settings())
    cfg["essentials"]["keywords"] = ["society"]
    assert is_essential_merchant("House Rent", config=cfg)["is_essential"] is False
    assert is_essential_merchant("Greenwood Society", config=cfg)["is_essential"] is True


def test_evaluate_essential_rejects_float_amounts() -> None:
    with pytest.raises(TypeError):
        evaluate_essential(
            "House Rent",
            [{"date": "2026-07-01", "amount_paise": 12000.0}],
        )
