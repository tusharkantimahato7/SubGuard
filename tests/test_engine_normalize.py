"""Tests for backend/engine/normalize.py and engine boundary rules."""

from __future__ import annotations

import ast
import csv
import json
from pathlib import Path

import pytest

from backend.engine.normalize import group_transactions_by_merchant, normalize_merchant

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
MESSY_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"
ANSWER_KEY = ROOT_DIR / "data" / "answer_key" / "expected_labels.json"


def _rupee_str_to_paise(value: str) -> int:
    rupees, paise = value.split(".")
    return int(rupees) * 100 + int(paise)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Netflix", "netflix"),
        ("Spotify", "spotify"),
        ("House Rent", "house rent"),
        ("BESCOM Electricity", "bescom electricity"),
        ("  Airtel   Broadband  ", "airtel broadband"),
        ("ZyloSync App", "zylosync app"),
    ],
)
def test_normalize_clean_names(raw: str, expected: str) -> None:
    assert normalize_merchant(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("NETFLIX.COM*8823", "netflix"),
        ("UPI-NETFLIX.COM*4190", "netflix"),
        ("AUTOPAY NETFLIX*7712", "netflix"),
        ("POS NETFLIX*5120", "netflix"),
        ("UPI/AUTOPAY NETFLIX.COM*9999", "netflix"),
        ("SPOTIFY #4412", "spotify"),
        ("UPI/SPOTIFY*8841", "spotify"),
        ("ZYLOSYNC APP.COM*4490", "zylosync app"),
        ("AUTOPAY ZYLOSYNC APP 1182", "zylosync app"),
        ("UPI/FOCUSCRAFT PRO*8874", "focuscraft pro"),
        ("BBPS BESCOM ELECTRICITY*401", "bescom electricity"),
        ("UPI-BESCOM ELECTRICITY 992", "bescom electricity"),
        ("NEFT HOUSE RENT 7001", "house rent"),
        ("BBPS AIRTEL BROADBAND 441", "airtel broadband"),
        ("UPI/UBER.COM*4644", "uber"),
        ("POS AMAZON.COM #4502", "amazon"),
        ("BOOKMYSHOW.COM*19204", "bookmyshow"),
        ("UPI-APOLLO PHARMACY*3301", "apollo pharmacy"),
    ],
)
def test_normalize_messy_names(raw: str, expected: str) -> None:
    assert normalize_merchant(raw) == expected


def test_messy_sample_csv_matches_clean_and_answer_key() -> None:
    with CLEAN_CSV.open("r", encoding="utf-8") as fh:
        clean_keys = {normalize_merchant(row["merchant"]) for row in csv.DictReader(fh)}
    with MESSY_CSV.open("r", encoding="utf-8") as fh:
        messy_keys = {normalize_merchant(row["merchant"]) for row in csv.DictReader(fh)}
    with ANSWER_KEY.open("r", encoding="utf-8") as fh:
        answer_keys = set(json.load(fh)["merchants"].keys())

    assert messy_keys == clean_keys
    assert messy_keys == answer_keys


def test_group_transactions_sorts_and_merges_messy_variants() -> None:
    txs = [
        {"date": "2026-09-04", "merchant": "AUTOPAY NETFLIX*7712", "amount_paise": 14900},
        {"date": "2026-07-05", "merchant": "NETFLIX.COM*8823", "amount_paise": 14900},
        {"date": "2026-08-05", "merchant": "UPI-NETFLIX.COM*4190", "amount_paise": 14900},
    ]
    grouped = group_transactions_by_merchant(txs)
    assert list(grouped.keys()) == ["netflix"]
    assert [t["date"].isoformat() for t in grouped["netflix"]] == [
        "2026-07-05",
        "2026-08-05",
        "2026-09-04",
    ]


def test_group_transactions_rejects_float_amounts() -> None:
    with pytest.raises(TypeError):
        group_transactions_by_merchant(
            [{"date": "2026-07-05", "merchant": "Netflix", "amount_paise": 149.0}]
        )


def test_engine_never_imports_flask_or_database() -> None:
    forbidden_roots = {"csv", "io", "flask", "sqlite3", "sqlalchemy", "db"}
    forbidden_prefixes = ("backend.db", "backend.services")
    no_pathlib_files = {
        "pipeline.py",
        "normalize.py",
        "recurrence.py",
        "price_hike.py",
        "trial_trap.py",
        "essentials.py",
    }
    engine_dir = ROOT_DIR / "backend" / "engine"
    for py_file in engine_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    name = alias.name
                    top = name.split(".")[0]
                    assert top not in forbidden_roots, f"{py_file.name} imports forbidden {name}"
                    assert not any(
                        name == prefix or name.startswith(f"{prefix}.")
                        for prefix in forbidden_prefixes
                    ), f"{py_file.name} imports forbidden {name}"
                    if py_file.name in no_pathlib_files:
                        assert top != "pathlib", f"{py_file.name} imports forbidden {name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                top = mod.split(".")[0]
                assert top not in forbidden_roots, f"{py_file.name} imports from forbidden {mod}"
                assert not any(
                    mod == prefix or mod.startswith(f"{prefix}.")
                    for prefix in forbidden_prefixes
                ), f"{py_file.name} imports from forbidden {mod}"
                if py_file.name in no_pathlib_files:
                    assert top != "pathlib", f"{py_file.name} imports from forbidden {mod}"
                for alias in node.names:
                    assert not (mod == "backend" and alias.name in {"db", "services"}), (
                        f"{py_file.name} imports forbidden {mod}.{alias.name}"
                    )
                    if py_file.name in no_pathlib_files:
                        assert alias.name != "Path", f"{py_file.name} imports forbidden Path"
