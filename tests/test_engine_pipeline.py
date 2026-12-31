"""Black-box acceptance and unit tests for backend/engine/pipeline.py."""

from __future__ import annotations

import ast
import copy
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from backend.engine import load_settings
from backend.engine.pipeline import (
    CANONICAL_LABELS,
    classify_merchant,
    detect_suspicious,
    run_pipeline,
)
from backend.services.csv_validation import (
    REQUIRED_CSV_COLUMNS,
    CSVValidationError,
    analyze_csv,
    load_transactions_csv,
    parse_rupees_to_paise,
    parse_strict_iso_date,
    validate_and_load_csv_text,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
MESSY_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"
ANSWER_KEY = ROOT_DIR / "data" / "answer_key" / "expected_labels.json"

REQUIRED_MERCHANT_KEYS = {
    "merchant_key",
    "merchant",
    "label",
    "reason",
    "next_expected_date",
    "cadence",
    "charge_count",
    "latest_amount_paise",
    "median_amount_paise",
    "total_amount_paise",
    "first_charge_date",
    "last_charge_date",
    "payment_types",
    "raw_merchants",
}

FORBIDDEN_REASON_TERMS_RE = re.compile(
    r"\b(?:fraud|fraudulent|machine learning|ml|classifier|training|model)\b",
    re.IGNORECASE,
)


def _assert_int_not_bool(value: Any, field_name: str) -> None:
    assert isinstance(value, int) and not isinstance(value, bool), (
        f"{field_name} must be int (never float/bool), got {type(value).__name__}"
    )


# ---------------------------------------------------------------------------
# Sample dataset & answer-key parity
# ---------------------------------------------------------------------------


def test_canonical_constants_match_spec() -> None:
    assert set(CANONICAL_LABELS) == {
        "essential",
        "trial_trap",
        "suspicious",
        "price_hike",
        "subscription",
        "not_enough_data",
        "not_subscription",
    }
    assert REQUIRED_CSV_COLUMNS == ("date", "merchant", "amount", "payment_type")


def test_analyze_clean_and_messy_csv_match_all_expected_labels() -> None:
    answer_key = json.loads(ANSWER_KEY.read_text(encoding="utf-8"))
    expected_merchants = answer_key["merchants"]

    clean_out = analyze_csv(CLEAN_CSV)
    messy_out = analyze_csv(MESSY_CSV)

    for label_run_name, output in (("clean", clean_out), ("messy", messy_out)):
        assert output["summary"]["transaction_count"] == 106, label_run_name
        assert output["summary"]["merchant_count"] == 16, label_run_name
        assert sum(output["summary"]["label_counts"].values()) == 16, label_run_name
        assert set(output["merchants"].keys()) == set(expected_merchants.keys())
        assert [r["merchant_key"] for r in output["results"]] == sorted(
            expected_merchants.keys()
        )

        for key, spec in expected_merchants.items():
            entry = output["merchants"][key]
            assert entry["label"] == spec["expected_label"], (
                f"{label_run_name} {key}: expected {spec['expected_label']}, got {entry['label']}"
            )
            assert REQUIRED_MERCHANT_KEYS.issubset(entry.keys())
            assert isinstance(entry["reason"], str) and entry["reason"].strip()
            assert not FORBIDDEN_REASON_TERMS_RE.search(entry["reason"]), (
                f"Forbidden wording in reason for {key}: {entry['reason']}"
            )
            _assert_int_not_bool(entry["charge_count"], "charge_count")
            _assert_int_not_bool(entry["latest_amount_paise"], "latest_amount_paise")
            _assert_int_not_bool(entry["median_amount_paise"], "median_amount_paise")
            _assert_int_not_bool(entry["total_amount_paise"], "total_amount_paise")

    # Clean and messy runs must agree on all classification & aggregate money/date fields
    for key in expected_merchants:
        c = clean_out["merchants"][key]
        m = messy_out["merchants"][key]
        for field in (
            "label",
            "next_expected_date",
            "cadence",
            "charge_count",
            "latest_amount_paise",
            "median_amount_paise",
            "total_amount_paise",
            "first_charge_date",
            "last_charge_date",
        ):
            assert c[field] == m[field], f"{key}.{field}: clean={c[field]} vs messy={m[field]}"


# ---------------------------------------------------------------------------
# All 7 canonical labels & classification precedence
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "merchant,txs,expected_label,expect_next_date",
    [
        (
            "House Rent",
            [
                {"date": "2026-07-01", "amount_paise": 1200000},
                {"date": "2026-08-01", "amount_paise": 1200000},
                {"date": "2026-09-01", "amount_paise": 1200000},
            ],
            "essential",
            True,
        ),
        (
            "FocusCraft Pro",
            [
                {"date": "2026-12-04", "amount_paise": 200},
                {"date": "2026-12-11", "amount_paise": 49900},
            ],
            "trial_trap",
            True,
        ),
        (
            "ZyloSync App",
            [
                {"date": "2026-07-10", "amount_paise": 9900},
                {"date": "2026-08-10", "amount_paise": 9900},
                {"date": "2026-09-10", "amount_paise": 29900},
            ],
            "suspicious",
            True,
        ),
        (
            "Spotify",
            [
                {"date": "2026-07-12", "amount_paise": 11900},
                {"date": "2026-08-12", "amount_paise": 11900},
                {"date": "2026-09-12", "amount_paise": 17900},
            ],
            "price_hike",
            True,
        ),
        (
            "Netflix",
            [
                {"date": "2026-07-05", "amount_paise": 14900},
                {"date": "2026-08-05", "amount_paise": 14900},
                {"date": "2026-09-05", "amount_paise": 14900},
            ],
            "subscription",
            True,
        ),
        (
            "Decathlon",
            [
                {"date": "2026-07-18", "amount_paise": 249900},
            ],
            "not_enough_data",
            False,
        ),
        (
            "Swiggy",
            [
                {"date": "2026-07-02", "amount_paise": 31000},
                {"date": "2026-07-04", "amount_paise": 64000},
                {"date": "2026-07-19", "amount_paise": 22500},
                {"date": "2026-08-14", "amount_paise": 78000},
            ],
            "not_subscription",
            False,
        ),
    ],
)
def test_all_seven_canonical_labels(
    merchant: str,
    txs: list[dict[str, Any]],
    expected_label: str,
    expect_next_date: bool,
) -> None:
    res = classify_merchant(merchant, txs)
    assert res["label"] == expected_label
    assert res["label"] in CANONICAL_LABELS
    assert not FORBIDDEN_REASON_TERMS_RE.search(res["reason"])
    if expect_next_date:
        assert res["next_expected_date"] is not None
    else:
        assert res["next_expected_date"] is None


def test_essential_with_large_jump_stays_essential_not_price_hike_or_suspicious() -> None:
    # +200% jump on an essential merchant must remain 'essential'
    txs = [
        {"date": "2026-07-10", "amount_paise": 100000},
        {"date": "2026-08-10", "amount_paise": 100000},
        {"date": "2026-09-10", "amount_paise": 300000},
    ]
    res = classify_merchant("BESCOM Electricity", txs)
    assert res["label"] == "essential"


@pytest.mark.parametrize("count", [1, 2])
def test_essential_with_few_charges_stays_essential(count: int) -> None:
    txs = [
        {"date": f"2026-0{i + 7}-01", "amount_paise": 1200000}
        for i in range(count)
    ]
    res = classify_merchant("House Rent", txs)
    assert res["label"] == "essential"


def test_essential_with_trial_like_jump_stays_essential() -> None:
    txs = [
        {"date": "2026-12-01", "amount_paise": 200},
        {"date": "2026-12-08", "amount_paise": 49900},
    ]
    res = classify_merchant("HDFC Insurance", txs)
    assert res["label"] == "essential"


def test_unknown_merchant_sharp_jump_on_irregular_dates_is_not_subscription() -> None:
    txs = [
        {"date": "2026-07-02", "amount_paise": 10000},
        {"date": "2026-07-05", "amount_paise": 10000},
        {"date": "2026-07-29", "amount_paise": 45000},
    ]
    res = classify_merchant("RandomUnknownStore", txs)
    assert res["label"] == "not_subscription"
    assert res["next_expected_date"] is None


def test_unknown_merchant_sharp_jump_on_regular_dates_is_suspicious_without_fraud_wording() -> None:
    txs = [
        {"date": "2026-07-10", "amount_paise": 9900},
        {"date": "2026-08-10", "amount_paise": 9900},
        {"date": "2026-09-10", "amount_paise": 29900},
    ]
    susp = detect_suspicious("MysteryCloud", txs)
    assert susp["is_suspicious"] is True
    assert susp["label"] == "suspicious"
    assert "fraud" not in susp["reason"].lower()

    res = classify_merchant("MysteryCloud", txs)
    assert res["label"] == "suspicious"
    assert res["next_expected_date"] == "2026-10-11"
    assert "fraud" not in res["reason"].lower()


def test_known_merchant_sharp_jump_is_price_hike_not_suspicious() -> None:
    # Even a >150% jump on a known merchant (Spotify) is 'price_hike', not 'suspicious'
    txs = [
        {"date": "2026-07-12", "amount_paise": 11900},
        {"date": "2026-08-12", "amount_paise": 11900},
        {"date": "2026-09-12", "amount_paise": 35900},
    ]
    susp = detect_suspicious("Spotify", txs)
    assert susp["is_suspicious"] is False

    res = classify_merchant("Spotify", txs)
    assert res["label"] == "price_hike"


def test_unknown_merchant_at_exact_suspicious_pct_or_below_paise_floor_falls_back_to_price_hike() -> None:
    # Exact +150.00% (100.00 -> 250.00) is NOT strictly > 150%, so falls back to price_hike
    exact_pct_txs = [
        {"date": "2026-07-10", "amount_paise": 10000},
        {"date": "2026-08-10", "amount_paise": 10000},
        {"date": "2026-09-10", "amount_paise": 25000},
    ]
    assert classify_merchant("UnknownExactPct", exact_pct_txs)["label"] == "price_hike"

    # +200% jump (Rs 10 -> Rs 30, diff Rs 20 = 2000 paise < 10000 suspicious floor) -> price_hike
    below_floor_txs = [
        {"date": "2026-07-10", "amount_paise": 1000},
        {"date": "2026-08-10", "amount_paise": 1000},
        {"date": "2026-09-10", "amount_paise": 3000},
    ]
    assert classify_merchant("UnknownSmallBase", below_floor_txs)["label"] == "price_hike"


def test_two_charge_non_trial_non_essential_is_not_enough_data() -> None:
    txs = [
        {"date": "2026-07-05", "amount_paise": 14900},
        {"date": "2026-08-05", "amount_paise": 14900},
    ]
    res = classify_merchant("StreamBox", txs)
    assert res["label"] == "not_enough_data"
    assert "not enough data" in res["reason"].lower()
    assert res["next_expected_date"] is None


def test_user_whitelist_and_existing_merchants_forwarding() -> None:
    # Whitelisted custom merchant with 1 charge and a big jump stays 'essential'
    wl_txs = [
        {"date": "2026-07-01", "merchant": "UPI-SOCIETY MAINTENANCE*111", "amount_paise": 250000},
        {"date": "2026-08-01", "merchant": "UPI-SOCIETY MAINTENANCE*222", "amount_paise": 800000},
        {"date": "2026-09-01", "merchant": "UPI-SOCIETY MAINTENANCE*333", "amount_paise": 800000},
    ]
    # Existing merchant with trial-like pattern is NOT flagged as trial_trap
    existing_txs = [
        {"date": "2026-12-04", "merchant": "UPI/FOCUSCRAFT PRO*8874", "amount_paise": 200},
        {"date": "2026-12-11", "merchant": "UPI/FOCUSCRAFT PRO*9910", "amount_paise": 49900},
    ]

    out = run_pipeline(
        wl_txs + existing_txs,
        user_whitelist=["Society Maintenance"],
        existing_merchants=["FocusCraft Pro"],
    )
    assert out["merchants"]["society maintenance"]["label"] == "essential"
    assert out["merchants"]["focuscraft pro"]["label"] == "not_enough_data"


def test_empty_transactions_handling() -> None:
    pipeline_out = run_pipeline([])
    assert pipeline_out["merchants"] == {}
    assert pipeline_out["results"] == []
    assert pipeline_out["summary"] == {
        "transaction_count": 0,
        "merchant_count": 0,
        "label_counts": {label: 0 for label in CANONICAL_LABELS},
    }

    merchant_out = classify_merchant("Netflix", [])
    assert merchant_out["label"] == "not_enough_data"
    assert merchant_out["charge_count"] == 0
    assert merchant_out["total_amount_paise"] == 0
    assert merchant_out["next_expected_date"] is None
    assert "not enough data" in merchant_out["reason"].lower()


def test_config_overrides_respected_for_suspicious_and_recurrence() -> None:
    # 1) Adding an unknown merchant to known_merchants turns 'suspicious' into 'price_hike'
    cfg_known = copy.deepcopy(load_settings())
    cfg_known["suspicious"]["known_merchants"].append("ZyloSync App")
    susp_txs = [
        {"date": "2026-07-10", "merchant": "ZyloSync App", "amount_paise": 9900},
        {"date": "2026-08-10", "merchant": "ZyloSync App", "amount_paise": 9900},
        {"date": "2026-09-10", "merchant": "ZyloSync App", "amount_paise": 29900},
    ]
    out_known = run_pipeline(susp_txs, config=cfg_known)
    assert out_known["merchants"]["zylosync app"]["label"] == "price_hike"

    # 2) Raising recurrence.min_occurrences to 4 turns 3-charge Netflix into 'not_enough_data'
    cfg_rec = copy.deepcopy(load_settings())
    cfg_rec["recurrence"]["min_occurrences"] = 4
    rec_txs = [
        {"date": "2026-07-05", "merchant": "Netflix", "amount_paise": 14900},
        {"date": "2026-08-05", "merchant": "Netflix", "amount_paise": 14900},
        {"date": "2026-09-05", "merchant": "Netflix", "amount_paise": 14900},
    ]
    out_rec = run_pipeline(rec_txs, config=cfg_rec)
    assert out_rec["merchants"]["netflix"]["label"] == "not_enough_data"


# ---------------------------------------------------------------------------
# CSV validation & parsing
# ---------------------------------------------------------------------------


def test_load_transactions_csv_clean_and_messy_row_schema() -> None:
    for path in (CLEAN_CSV, MESSY_CSV):
        rows = load_transactions_csv(path)
        assert len(rows) == 106
        for row in rows:
            assert set(row.keys()) == {"date", "merchant", "amount_paise", "payment_type"}
            assert isinstance(row["date"], date) and not isinstance(row["date"], datetime)
            assert isinstance(row["merchant"], str) and row["merchant"]
            _assert_int_not_bool(row["amount_paise"], "amount_paise")
            assert row["amount_paise"] > 0
            assert isinstance(row["payment_type"], str)


def test_validate_and_load_csv_text_allows_extra_columns_and_header_only() -> None:
    header_only = "date,merchant,amount,payment_type\n"
    assert validate_and_load_csv_text(header_only) == []

    with_extra = (
        " date , merchant , amount , payment_type , notes \n"
        " 2026-07-05 , Netflix , 149.50 , UPI , monthly \n"
    )
    rows = validate_and_load_csv_text(with_extra)
    assert rows == [
        {
            "date": date(2026, 7, 5),
            "merchant": "Netflix",
            "amount_paise": 14950,
            "payment_type": "UPI",
        }
    ]


@pytest.mark.parametrize(
    "csv_text,expected_fragment",
    [
        ("", "empty"),
        ("   \n  \n", "empty"),
        ("merchant,amount,payment_type\nNetflix,149.00,UPI\n", "date"),
        ("date,amount,payment_type\n2026-07-05,149.00,UPI\n", "merchant"),
        ("date,merchant,payment_type\n2026-07-05,Netflix,UPI\n", "amount"),
        ("date,merchant,amount\n2026-07-05,Netflix,149.00\n", "payment_type"),
        ("date,merchant,,payment_type\n2026-07-05,Netflix,149.00,UPI\n", "empty"),
        ("date,merchant,amount,payment_type,date\n2026-07-05,Netflix,149.00,UPI,x\n", "duplicate"),
        ("date,merchant,amount,payment_type\n2026-07-05,Netflix,149.00\n", "row 2"),
        ("date,merchant,amount,payment_type\n2026-07-05,Netflix,149.00,UPI,extra\n", "row 2"),
    ],
)
def test_csv_header_and_row_structure_errors(csv_text: str, expected_fragment: str) -> None:
    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_csv_text(csv_text)
    msg = str(exc_info.value).lower()
    assert expected_fragment in msg
    assert exc_info.value.errors


@pytest.mark.parametrize(
    "bad_date",
    ["2026/07/01", "01-07-2026", "20260701", "2026-02-30", "2026-7-1", ""],
)
def test_csv_rejects_invalid_dates(bad_date: str) -> None:
    csv_text = f"date,merchant,amount,payment_type\n{bad_date},Netflix,149.00,UPI\n"
    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_csv_text(csv_text)
    assert "row 2" in str(exc_info.value).lower()


@pytest.mark.parametrize(
    "bad_amount",
    ["0", "0.00", "-50.00", "abc", "12.345", "NaN", "Infinity", ""],
)
def test_csv_rejects_invalid_amounts(bad_amount: str) -> None:
    csv_text = f"date,merchant,amount,payment_type\n2026-07-05,Netflix,{bad_amount},UPI\n"
    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_csv_text(csv_text)
    assert "row 2" in str(exc_info.value).lower()


def test_csv_rejects_empty_merchant() -> None:
    csv_text = "date,merchant,amount,payment_type\n2026-07-05,   ,149.00,UPI\n"
    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_csv_text(csv_text)
    assert "merchant" in str(exc_info.value).lower()


def test_load_transactions_csv_handles_bom_and_rejects_non_utf8_and_missing(tmp_path: Path) -> None:
    bom_file = tmp_path / "bom.csv"
    bom_file.write_bytes(
        b"\xef\xbb\xbfdate,merchant,amount,payment_type\n2026-07-05,Netflix,149.00,UPI\n"
    )
    rows = load_transactions_csv(bom_file)
    assert len(rows) == 1
    assert rows[0]["amount_paise"] == 14900

    bad_utf8 = tmp_path / "bad_utf8.csv"
    bad_utf8.write_bytes(b"date,merchant,amount,payment_type\n2026-07-05,\xff\xfe,149.00,UPI\n")
    with pytest.raises(CSVValidationError) as exc_info:
        load_transactions_csv(bad_utf8)
    assert "utf-8" in str(exc_info.value).lower()

    with pytest.raises(FileNotFoundError):
        load_transactions_csv(tmp_path / "does_not_exist.csv")


@pytest.mark.parametrize("bad_input", [149.0, 149, True, None])
def test_parse_rupees_to_paise_rejects_non_str(bad_input: Any) -> None:
    with pytest.raises(TypeError):
        parse_rupees_to_paise(bad_input)


@pytest.mark.parametrize("bad_input", [date(2026, 7, 5), datetime(2026, 7, 5, 12, 0), None, 20260705])
def test_parse_strict_iso_date_rejects_non_str(bad_input: Any) -> None:
    with pytest.raises(TypeError):
        parse_strict_iso_date(bad_input)


# ---------------------------------------------------------------------------
# Adversarial inputs & hard rules
# ---------------------------------------------------------------------------


def test_adversarial_datetime_and_compact_date_rejected_by_pipeline_and_classify() -> None:
    dt_txs = [{"date": datetime(2026, 7, 5, 9, 30), "merchant": "Netflix", "amount_paise": 14900}]
    with pytest.raises(TypeError):
        run_pipeline(dt_txs)
    with pytest.raises(TypeError):
        classify_merchant("Netflix", dt_txs)

    compact_txs = [{"date": "20260701", "merchant": "Netflix", "amount_paise": 14900}]
    with pytest.raises(ValueError):
        run_pipeline(compact_txs)
    with pytest.raises(ValueError):
        classify_merchant("Netflix", compact_txs)


@pytest.mark.parametrize("bad_amount", [149.0, True])
def test_adversarial_non_int_amounts_rejected(bad_amount: Any) -> None:
    txs = [{"date": "2026-07-05", "merchant": "Netflix", "amount_paise": bad_amount}]
    with pytest.raises(TypeError):
        run_pipeline(txs)
    with pytest.raises(TypeError):
        classify_merchant("Netflix", txs)


def test_merchant_normalizing_to_empty_skipped_cleanly_in_run_pipeline() -> None:
    txs = [
        {"date": "2026-07-05", "merchant": "Netflix", "amount_paise": 14900},
        {"date": "2026-08-05", "merchant": "Netflix", "amount_paise": 14900},
        {"date": "2026-09-05", "merchant": "Netflix", "amount_paise": 14900},
        {"date": "2026-09-06", "merchant": "*1234", "amount_paise": 5000},
        {"date": "2026-09-07", "merchant": "UPI-***", "amount_paise": 5000},
    ]
    out = run_pipeline(txs)
    assert list(out["merchants"].keys()) == ["netflix"]
    assert out["summary"]["merchant_count"] == 1
    assert out["summary"]["transaction_count"] == 3

    # Direct classify_merchant on empty-after-normalization returns not_enough_data
    empty_res = classify_merchant("*1234", [{"date": "2026-09-06", "amount_paise": 5000}])
    assert empty_res["merchant_key"] == ""
    assert empty_res["label"] == "not_enough_data"
    assert empty_res["next_expected_date"] is None


def test_classify_merchant_accepts_tx_dicts_omitting_merchant_key() -> None:
    txs = [
        {"date": "2026-07-05", "amount_paise": 14900},
        {"date": "2026-08-05", "amount_paise": 14900},
        {"date": "2026-09-05", "amount_paise": 14900},
    ]
    res = classify_merchant("Netflix", txs)
    assert res["merchant_key"] == "netflix"
    assert res["merchant"] == "Netflix"
    assert res["label"] == "subscription"
    assert res["raw_merchants"] == ["Netflix"]


def test_deterministic_display_name_tie_breaking() -> None:
    txs = [
        {"date": "2026-07-05", "merchant": "NETFLIX*2222", "amount_paise": 14900},
        {"date": "2026-08-05", "merchant": "NETFLIX*1111", "amount_paise": 14900},
        {"date": "2026-09-05", "merchant": "NETFLIX*3333", "amount_paise": 14900},
    ]
    out = run_pipeline(txs)
    # All three have frequency 1; lexicographically smallest wins
    assert out["merchants"]["netflix"]["merchant"] == "NETFLIX*1111"


def test_pipeline_module_has_no_flask_or_db_imports() -> None:
    pipeline_path = ROOT_DIR / "backend" / "engine" / "pipeline.py"
    tree = ast.parse(pipeline_path.read_text(encoding="utf-8"), filename=str(pipeline_path))
    forbidden_roots = {
        "csv",
        "io",
        "pathlib",
        "flask",
        "sqlite3",
        "sqlalchemy",
        "db",
    }
    forbidden_prefixes = ("backend.db", "backend.services")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                assert name.split(".")[0] not in forbidden_roots
                assert not any(
                    name == prefix or name.startswith(f"{prefix}.")
                    for prefix in forbidden_prefixes
                )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert mod.split(".")[0] not in forbidden_roots
            assert not any(
                mod == prefix or mod.startswith(f"{prefix}.")
                for prefix in forbidden_prefixes
            )
            for alias in node.names:
                assert not (mod == "backend" and alias.name in {"db", "services"})
                assert alias.name != "Path"


# ---------------------------------------------------------------------------
# Gate 2 regression tests for CSV validation & Decimal edge cases
# ---------------------------------------------------------------------------


def test_parse_rupees_and_csv_reject_extreme_exponent_with_value_or_csv_error() -> None:
    with pytest.raises(ValueError):
        parse_rupees_to_paise("1e1000000000")

    csv_text = "date,merchant,amount,payment_type\n2026-07-05,Netflix,1e1000000000,UPI\n"
    with pytest.raises(CSVValidationError) as exc_info:
        validate_and_load_csv_text(csv_text)
    assert "row 2" in str(exc_info.value).lower()


def test_parse_rupees_to_paise_preserves_exact_precision_beyond_28_digits() -> None:
    assert (
        parse_rupees_to_paise("100000000000000000000000000.01")
        == 10000000000000000000000000001
    )
    with pytest.raises(ValueError):
        parse_rupees_to_paise("100000000000000000000000000.005")


def test_validate_and_load_csv_text_handles_leading_utf8_bom() -> None:
    bom_csv = "\ufeffdate,merchant,amount,payment_type\n2026-07-05,Netflix,149.00,UPI\n"
    rows = validate_and_load_csv_text(bom_csv)
    assert rows == [
        {
            "date": date(2026, 7, 5),
            "merchant": "Netflix",
            "amount_paise": 14900,
            "payment_type": "UPI",
        }
    ]

