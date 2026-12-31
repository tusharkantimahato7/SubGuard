"""Step 5 QA test suite covering Clean, Messy, and all 10 Edge-Case CSV scenarios."""

from __future__ import annotations

import io
from contextlib import closing
from pathlib import Path

import pytest

from backend.app import create_app
from backend.db import get_db_connection

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_SAMPLE_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
MESSY_SAMPLE_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    return tmp_path / "qa_subguard.db"


@pytest.fixture()
def client(db_file: Path):
    app = create_app(db_path=db_file)
    app.config["TESTING"] = True
    return app.test_client()


def _upload(client, payload: bytes, filename: str = "upload.csv"):
    return client.post(
        "/upload",
        data={"file": (io.BytesIO(payload), filename)},
        content_type="multipart/form-data",
    )


def _seed_baseline_row(client) -> None:
    baseline = (
        "date,merchant,amount,payment_type\n"
        "2026-07-05,Netflix,149.00,UPI AutoPay\n"
    ).encode("utf-8")
    resp = _upload(client, baseline, filename="baseline.csv")
    assert resp.status_code == 201


def _row_count(db_file: Path) -> int:
    with closing(get_db_connection(db_file)) as conn:
        return int(conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"])


# ---------------------------------------------------------------------------
# Category A: Clean CSV
# ---------------------------------------------------------------------------


def test_clean_csv_monthly_annual_essential_and_normal_transactions(client) -> None:
    clean_csv = (
        "date,merchant,amount,payment_type\n"
        # Monthly subscription (Netflix)
        "2026-07-05,Netflix,149.00,UPI AutoPay\n"
        "2026-08-05,Netflix,149.00,UPI AutoPay\n"
        "2026-09-05,Netflix,149.00,UPI AutoPay\n"
        # Annual subscription (Amazon Prime across 3 years)
        "2024-03-01,Amazon Prime,1499.00,Credit Card\n"
        "2025-03-01,Amazon Prime,1499.00,Credit Card\n"
        "2026-03-01,Amazon Prime,1499.00,Credit Card\n"
        # Essential payment (House Rent)
        "2026-07-01,House Rent,12000.00,NEFT\n"
        "2026-08-01,House Rent,12000.00,NEFT\n"
        "2026-09-01,House Rent,12000.00,NEFT\n"
        # Normal irregular transaction (Swiggy)
        "2026-07-03,Swiggy,310.00,UPI\n"
        "2026-07-11,Swiggy,645.00,UPI\n"
        "2026-08-22,Swiggy,215.00,UPI\n"
    ).encode("utf-8")

    up = _upload(client, clean_csv, filename="clean_full.csv")
    assert up.status_code == 201
    assert up.get_json()["rows_inserted"] == 12

    an = client.get("/analyze")
    assert an.status_code == 200
    summary = an.get_json()
    assert summary["transactions_analyzed"] == 12
    assert summary["counts_by_status"]["subscription"] == 2
    assert summary["counts_by_status"]["essential"] == 1
    assert summary["counts_by_status"]["not_subscription"] == 1

    subs = {s["merchant_key"]: s for s in client.get("/subscriptions").get_json()}
    assert subs["netflix"]["status"] == "subscription"
    assert 26 <= subs["netflix"]["frequency_days"] <= 34

    assert subs["amazon prime"]["status"] == "subscription"
    assert 355 <= subs["amazon prime"]["frequency_days"] <= 375
    assert subs["amazon prime"]["next_expected_date"] == "2027-03-01"

    assert subs["house rent"]["status"] == "essential"


def test_clean_built_in_sample_csv_end_to_end(client) -> None:
    up = _upload(client, CLEAN_SAMPLE_CSV.read_bytes(), filename="transactions_clean.csv")
    assert up.status_code == 201
    assert up.get_json()["rows_inserted"] == 106

    an = client.get("/analyze").get_json()
    assert an["transactions_analyzed"] == 106
    assert an["subscriptions_saved"] == 7
    assert an["alerts_active"] == 3


# ---------------------------------------------------------------------------
# Category B: Messy CSV
# ---------------------------------------------------------------------------


def test_messy_csv_extra_spaces_empty_optional_columns_and_inconsistent_case(
    client,
) -> None:
    messy_valid = (
        " transaction_id , date , merchant , amount , payment_type , category \n"
        ", 2026-07-05 ,  NETFLIX  ,  149.00  ,  UPI AutoPay  ,\n"
        "TXN-2, 2026-08-05 ,  netflix  ,  149.00  ,  UPI AutoPay  ,Entertainment\n"
        ", 2026-09-05 ,  Netflix  ,  149.00  ,  UPI AutoPay  ,\n"
    ).encode("utf-8")

    up = _upload(client, messy_valid, filename="messy_valid.csv")
    assert up.status_code == 201
    assert up.get_json()["rows_inserted"] == 3

    an = client.get("/analyze").get_json()
    assert an["merchants_analyzed"] == 1
    assert an["counts_by_status"]["subscription"] == 1

    subs = client.get("/subscriptions").get_json()
    assert len(subs) == 1
    assert subs[0]["merchant_key"] == "netflix"
    assert subs[0]["current_amount_paise"] == 14900


def test_messy_csv_rejects_non_iso_dates_and_currency_symbols_clearly(
    client, db_file: Path
) -> None:
    _seed_baseline_row(client)

    bad_messy = (
        "date,merchant,amount,payment_type\n"
        "05/07/2026,Netflix,149.00,UPI\n"
        "2026-08-05,Netflix,₹149.00,UPI\n"
        "2026-09-05,Spotify,Rs 179,Card\n"
        "2026-10-05,Amazon,1,299.00,Card\n"
    ).encode("utf-8")

    up = _upload(client, bad_messy, filename="messy_invalid.csv")
    assert up.status_code == 400
    body = up.get_json()
    assert body["policy"] == "all_or_nothing"
    fields = {(e["row"], e["field"]) for e in body["errors"]}
    assert (2, "date") in fields
    assert (3, "amount") in fields
    assert (4, "amount") in fields
    # Baseline data remains completely uncorrupted
    assert _row_count(db_file) == 1


def test_messy_built_in_sample_csv_deduplicates_on_reupload(client) -> None:
    first = _upload(client, MESSY_SAMPLE_CSV.read_bytes(), filename="transactions_messy.csv")
    assert first.status_code == 201
    assert first.get_json()["rows_inserted"] == 106

    second = _upload(client, MESSY_SAMPLE_CSV.read_bytes(), filename="transactions_messy.csv")
    assert second.status_code == 200
    body = second.get_json()
    assert body["duplicate_upload"] is True
    assert body["rows_inserted"] == 0
    assert body["rows_skipped"] == 106


# ---------------------------------------------------------------------------
# Category C: 10 Individual Edge-Case CSV Scenarios
# ---------------------------------------------------------------------------


def test_edge_01_empty_csv_file(client, db_file: Path) -> None:
    _seed_baseline_row(client)
    resp = _upload(client, b"", filename="empty.csv")
    assert resp.status_code == 400
    assert "empty" in resp.get_json()["error"].lower()
    assert _row_count(db_file) == 1


def test_edge_02_headers_only_csv(client, db_file: Path) -> None:
    _seed_baseline_row(client)
    resp = _upload(client, b"date,merchant,amount,payment_type\n", filename="headers_only.csv")
    assert resp.status_code == 400
    assert any("no transaction rows" in e["reason"].lower() for e in resp.get_json()["errors"])
    assert _row_count(db_file) == 1


def test_edge_03_missing_required_columns(client, db_file: Path) -> None:
    _seed_baseline_row(client)
    csv_bytes = b"date,merchant,payment_type\n2026-07-05,Netflix,UPI\n"
    resp = _upload(client, csv_bytes, filename="missing_amount.csv")
    assert resp.status_code == 400
    assert any(e["field"] == "amount" for e in resp.get_json()["errors"])
    assert _row_count(db_file) == 1


def test_edge_04_duplicate_transaction_rows(client, db_file: Path) -> None:
    # Same-day duplicate rows within a single upload are preserved via occurrence_index,
    # while re-uploading the identical CSV skips both rows idempotently.
    dup_csv = (
        "date,merchant,amount,payment_type\n"
        "2026-07-05,Coffee Shop,150.00,UPI\n"
        "2026-07-05,Coffee Shop,150.00,UPI\n"
    ).encode("utf-8")

    first = _upload(client, dup_csv, filename="dup.csv")
    assert first.status_code == 201
    assert first.get_json()["rows_inserted"] == 2
    assert _row_count(db_file) == 2

    second = _upload(client, dup_csv, filename="dup.csv")
    assert second.status_code == 200
    assert second.get_json()["rows_inserted"] == 0
    assert second.get_json()["rows_skipped"] == 2
    assert _row_count(db_file) == 2


def test_edge_05_invalid_dates(client, db_file: Path) -> None:
    _seed_baseline_row(client)
    bad_dates = (
        "date,merchant,amount,payment_type\n"
        "2026-02-30,Netflix,149.00,UPI\n"
        "2026-13-01,Spotify,119.00,UPI\n"
        "not-a-date,Uber,200.00,UPI\n"
    ).encode("utf-8")
    resp = _upload(client, bad_dates, filename="bad_dates.csv")
    assert resp.status_code == 400
    errs = resp.get_json()["errors"]
    assert len(errs) == 3
    assert all(e["field"] == "date" for e in errs)
    assert _row_count(db_file) == 1


def test_edge_06_negative_and_zero_amounts(client, db_file: Path) -> None:
    _seed_baseline_row(client)
    bad_amounts = (
        "date,merchant,amount,payment_type\n"
        "2026-07-05,Netflix,-149.00,UPI\n"
        "2026-07-06,Spotify,0,UPI\n"
        "2026-07-07,Uber,-0.01,UPI\n"
    ).encode("utf-8")
    resp = _upload(client, bad_amounts, filename="negative.csv")
    assert resp.status_code == 400
    errs = resp.get_json()["errors"]
    assert len(errs) == 3
    assert all(e["field"] == "amount" for e in errs)
    assert _row_count(db_file) == 1


def test_edge_07_missing_merchant_names(client, db_file: Path) -> None:
    _seed_baseline_row(client)
    missing_merch = (
        "date,merchant,amount,payment_type\n"
        "2026-07-05,,149.00,UPI\n"
        "2026-07-06,   ,199.00,UPI\n"
    ).encode("utf-8")
    resp = _upload(client, missing_merch, filename="missing_merchant.csv")
    assert resp.status_code == 400
    errs = resp.get_json()["errors"]
    assert len(errs) == 2
    assert all(e["field"] == "merchant" for e in errs)
    assert _row_count(db_file) == 1


def test_edge_08_annual_subscription_not_misclassified_as_monthly(client) -> None:
    # Includes leap year 2024 -> gaps are 366 days and 365 days
    annual_csv = (
        "date,merchant,amount,payment_type\n"
        "2023-03-01,Cloud Backup Annual,2999.00,Credit Card\n"
        "2024-03-01,Cloud Backup Annual,2999.00,Credit Card\n"
        "2025-03-01,Cloud Backup Annual,2999.00,Credit Card\n"
    ).encode("utf-8")

    up = _upload(client, annual_csv, filename="annual.csv")
    assert up.status_code == 201

    an = client.get("/analyze").get_json()
    assert an["counts_by_status"]["subscription"] == 1

    subs = client.get("/subscriptions").get_json()
    assert len(subs) == 1
    sub = subs[0]
    assert sub["status"] == "subscription"
    assert sub["frequency_days"] in (365, 366)
    assert sub["frequency_days"] > 350
    assert "yearly" in sub["notes"].lower()
    assert "monthly" not in sub["notes"].lower()


def test_edge_09_extremely_large_transaction_amounts(client, db_file: Path) -> None:
    # 9a: Very large realistic amount (Rs 999,99,99,999.99) imports safely as exact paise
    large_ok = (
        "date,merchant,amount,payment_type\n"
        "2026-07-05,Property Escrow,9999999999.99,RTGS\n"
    ).encode("utf-8")
    ok_resp = _upload(client, large_ok, filename="large_ok.csv")
    assert ok_resp.status_code == 201
    txs = client.get("/transactions").get_json()
    assert txs[0]["amount_paise"] == 999999999999

    # 9b: SQLite 64-bit integer overflow amount MUST return HTTP 400 (not HTTP 500 crash)
    overflow_csv = (
        "date,merchant,amount,payment_type\n"
        "2026-07-06,Overflow Corp,99999999999999999.00,RTGS\n"
        "2026-07-07,SciNotation Corp,1e500,RTGS\n"
    ).encode("utf-8")
    bad_resp = _upload(client, overflow_csv, filename="overflow.csv")
    assert bad_resp.status_code == 400
    errs = bad_resp.get_json()["errors"]
    assert len(errs) == 2
    assert all(e["field"] == "amount" for e in errs)
    # Earlier valid row must remain untouched
    assert _row_count(db_file) == 1


@pytest.mark.parametrize(
    ("filename", "payload"),
    [
        ("image.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\xff\xfe"),
        ("sheet.xlsx", b"PK\x03\x04\x14\x00\x06\x00\xff\xfe"),
        ("payload.json", b'{"date":"2026-07-05","merchant":"Netflix","amount":149}'),
        (
            "nul_byte.csv",
            b"date,merchant,amount,payment_type\n2026-07-05,Bad\x00Merchant,149.00,UPI\n",
        ),
    ],
)
def test_edge_10_incorrect_file_formats_return_400_without_crashing(
    client, db_file: Path, filename: str, payload: bytes
) -> None:
    _seed_baseline_row(client)
    resp = _upload(client, payload, filename=filename)
    assert resp.status_code == 400
    body = resp.get_json()
    assert "error" in body
    assert _row_count(db_file) == 1
