"""Integration and contract tests for SubGuard SQLite DB and Flask REST API."""

from __future__ import annotations

import ast
import io
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from backend.app import create_app
from backend.db import get_db_connection, init_db, resolve_db_path

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
MESSY_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    return tmp_path / "test_subguard.db"


@pytest.fixture()
def app(db_file: Path):
    application = create_app(db_path=db_file)
    application.config["TESTING"] = True
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def _upload_csv(client, csv_bytes: bytes, filename: str = "txns.csv"):
    return client.post(
        "/upload",
        data={"file": (io.BytesIO(csv_bytes), filename)},
        content_type="multipart/form-data",
    )


# ---------------------------------------------------------------------------
# Health & database setup
# ---------------------------------------------------------------------------


def test_health_endpoint_returns_ok(client) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "service": "subguard"}


def test_init_db_creates_schema_enforces_paise_and_supports_env_var(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_db = tmp_path / "from_env.db"
    monkeypatch.setenv("DB_PATH", str(env_db))
    assert resolve_db_path() == str(env_db.resolve())

    init_db()
    assert env_db.exists()

    with closing(get_db_connection()) as conn:
        fk_state = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_state == 1

        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"transactions", "subscriptions", "essential_whitelist", "alerts"}.issubset(
            tables
        )

        # CHECK constraint enforces positive integer paise
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO transactions (txn_date, merchant, amount_paise, payment_type)
                VALUES (?, ?, ?, ?)
                """,
                ("2026-07-05", "Netflix", 0, "UPI"),
            )


# ---------------------------------------------------------------------------
# POST /upload
# ---------------------------------------------------------------------------


def test_upload_valid_csv_with_txn_date_header_stores_integer_paise(
    client, db_file: Path
) -> None:
    csv_text = (
        "txn_date,merchant,amount,payment_type\n"
        "2026-07-05,Netflix,149.00,UPI AutoPay\n"
        "2026-08-05,Netflix,149.50,UPI AutoPay\n"
        "2026-09-05,Netflix,149.00,UPI AutoPay\n"
    )
    resp = _upload_csv(client, csv_text.encode("utf-8"))
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["rows_inserted"] == 3
    assert body["date_column"] == "txn_date"
    assert body["policy"] == "all_or_nothing"

    with closing(get_db_connection(db_file)) as conn:
        rows = conn.execute(
            "SELECT txn_date, merchant, amount_paise, payment_type FROM transactions ORDER BY id ASC"
        ).fetchall()
        assert len(rows) == 3
        assert [r["amount_paise"] for r in rows] == [14900, 14950, 14900]
        assert all(isinstance(r["amount_paise"], int) for r in rows)


def test_upload_valid_sample_csv_with_date_header(client, db_file: Path) -> None:
    resp = _upload_csv(client, CLEAN_CSV.read_bytes(), filename="transactions_clean.csv")
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["rows_inserted"] == 106
    assert body["date_column"] == "date"

    with closing(get_db_connection(db_file)) as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        assert count == 106


def test_upload_missing_empty_and_non_utf8_files_return_400(client) -> None:
    # Missing file part
    resp_missing = client.post("/upload", data={}, content_type="multipart/form-data")
    assert resp_missing.status_code == 400
    assert "file" in resp_missing.get_json()["error"].lower()

    # Empty filename
    resp_no_name = _upload_csv(client, b"txn_date,merchant,amount,payment_type\n", filename="")
    assert resp_no_name.status_code == 400

    # Empty byte stream
    resp_empty = _upload_csv(client, b"")
    assert resp_empty.status_code == 400
    assert "empty" in resp_empty.get_json()["error"].lower()

    # Header-only CSV (0 transaction rows)
    resp_header_only = _upload_csv(client, b"txn_date,merchant,amount,payment_type\n")
    assert resp_header_only.status_code == 400
    assert resp_header_only.get_json()["errors"][0]["row"] == 2

    # Invalid UTF-8 bytes
    resp_bad_utf8 = _upload_csv(
        client,
        b"txn_date,merchant,amount,payment_type\n2026-07-05,\xff\xfe,149.00,UPI\n",
    )
    assert resp_bad_utf8.status_code == 400
    assert "utf-8" in resp_bad_utf8.get_json()["error"].lower()


def test_upload_rejects_missing_or_conflicting_date_columns(client) -> None:
    # Neither date nor txn_date
    missing_date = b"merchant,amount,payment_type\nNetflix,149.00,UPI\n"
    r1 = _upload_csv(client, missing_date)
    assert r1.status_code == 400
    e1 = r1.get_json()["errors"]
    assert any(err["row"] == 1 and err["field"] == "date" for err in e1)

    # Both date and txn_date
    both_dates = b"date,txn_date,merchant,amount,payment_type\n2026-07-05,2026-07-05,Netflix,149.00,UPI\n"
    r2 = _upload_csv(client, both_dates)
    assert r2.status_code == 400
    e2 = r2.get_json()["errors"]
    assert any(
        err["row"] == 1 and err["field"] == "date" and "not both" in err["reason"].lower()
        for err in e2
    )


def test_upload_rejects_bad_rows_atomically_with_per_row_errors(
    client, db_file: Path
) -> None:
    bad_csv = (
        "txn_date,merchant,amount,payment_type\n"
        "2026-07-05,Netflix,149.00,UPI\n"
        "2026/08/05,Netflix,149.00,UPI\n"
        "2026-09-05,,149.00,UPI\n"
        "2026-10-05,Netflix,-25.00,UPI\n"
        "2026-11-05,Netflix,0,UPI\n"
        "2026-12-05,Netflix,NaN,UPI\n"
        "2026-12-10,Netflix,149.00,\n"
        "2026-12-15,Netflix,149.00\n"
    )
    resp = _upload_csv(client, bad_csv.encode("utf-8"))
    assert resp.status_code == 400
    body = resp.get_json()
    assert body["policy"] == "all_or_nothing"

    errors = body["errors"]
    assert isinstance(errors, list) and len(errors) == 7
    by_row = {(err["row"], err["field"]): err["reason"] for err in errors}

    assert (3, "txn_date") in by_row
    assert (4, "merchant") in by_row
    assert (5, "amount") in by_row
    assert (6, "amount") in by_row
    assert (7, "amount") in by_row
    assert (8, "payment_type") in by_row
    assert (9, "row") in by_row

    # Atomic all-or-nothing: row 2 (valid) must NOT be inserted
    with closing(get_db_connection(db_file)) as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        assert count == 0


def test_duplicate_csv_upload_is_idempotent_and_preserves_analysis(
    client, db_file: Path
) -> None:
    # First upload inserts all 106 rows (201 Created)
    first = _upload_csv(client, CLEAN_CSV.read_bytes(), filename="transactions_clean.csv")
    assert first.status_code == 201
    first_body = first.get_json()
    assert first_body["rows_inserted"] == 106
    assert first_body["rows_skipped"] == 0
    assert first_body["duplicate_upload"] is False

    # Re-uploading the exact same CSV deduplicates cleanly (200 OK, 0 new rows)
    second = _upload_csv(client, CLEAN_CSV.read_bytes(), filename="transactions_clean.csv")
    assert second.status_code == 200
    second_body = second.get_json()
    assert second_body["rows_inserted"] == 0
    assert second_body["rows_skipped"] == 106
    assert second_body["duplicate_upload"] is True

    with closing(get_db_connection(db_file)) as conn:
        total_rows = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        assert total_rows == 106

    # Analysis remains intact after duplicate re-upload (no spurious 0-day gaps)
    analysis = client.get("/analyze")
    assert analysis.status_code == 200
    summary = analysis.get_json()
    assert summary["transactions_analyzed"] == 106
    assert summary["subscriptions_saved"] == 7
    assert summary["alerts_created"] == 3
    assert summary["counts_by_status"]["subscription"] == 1
    assert summary["counts_by_status"]["price_hike"] == 1
    assert summary["counts_by_status"]["trial_trap"] == 1
    assert summary["counts_by_status"]["suspicious"] == 1

    # Partial overlap upload inserts only the genuinely new row
    overlap_csv = (
        "txn_date,merchant,amount,payment_type\n"
        "2026-07-05,Netflix,149.00,UPI AutoPay\n"
        "2026-08-05,Netflix,149.00,UPI AutoPay\n"
        "2027-01-05,Netflix,149.00,UPI AutoPay\n"
    )
    third = _upload_csv(client, overlap_csv.encode("utf-8"), filename="overlap.csv")
    assert third.status_code == 201
    third_body = third.get_json()
    assert third_body["rows_inserted"] == 1
    assert third_body["rows_skipped"] == 2
    assert third_body["duplicate_upload"] is False

    with closing(get_db_connection(db_file)) as conn:
        total_after_overlap = conn.execute(
            "SELECT COUNT(*) AS c FROM transactions"
        ).fetchone()["c"]
        assert total_after_overlap == 107


# ---------------------------------------------------------------------------
# GET /analyze
# ---------------------------------------------------------------------------


def test_analyze_delegates_to_engine_and_persists_subscriptions_and_alerts(
    client, db_file: Path
) -> None:
    upload_resp = _upload_csv(client, CLEAN_CSV.read_bytes(), filename="transactions_clean.csv")
    assert upload_resp.status_code == 201

    resp = client.get("/analyze")
    assert resp.status_code == 200
    body = resp.get_json()

    assert body["transactions_analyzed"] == 106
    assert body["merchants_analyzed"] == 16
    assert body["subscriptions_saved"] == 7
    assert body["alerts_created"] == 3
    assert body["alerts_active"] == 3
    assert isinstance(body["analyzed_at"], str) and body["analyzed_at"]
    assert body["counts_by_status"] == {
        "essential": 3,
        "trial_trap": 1,
        "suspicious": 1,
        "price_hike": 1,
        "subscription": 1,
        "not_enough_data": 4,
        "not_subscription": 5,
    }

    with closing(get_db_connection(db_file)) as conn:
        subs = {
            r["merchant_key"]: dict(r)
            for r in conn.execute("SELECT * FROM subscriptions").fetchall()
        }
        assert set(subs.keys()) == {
            "airtel broadband",
            "bescom electricity",
            "focuscraft pro",
            "house rent",
            "netflix",
            "spotify",
            "zylosync app",
        }
        assert subs["spotify"]["status"] == "price_hike"
        assert subs["spotify"]["previous_amount_paise"] == 11900
        assert subs["spotify"]["current_amount_paise"] == 17900
        assert subs["spotify"]["frequency_days"] == 31

        assert subs["focuscraft pro"]["status"] == "trial_trap"
        assert subs["focuscraft pro"]["previous_amount_paise"] == 200
        assert subs["focuscraft pro"]["current_amount_paise"] == 49900

        alerts = conn.execute("SELECT * FROM alerts ORDER BY alert_type ASC").fetchall()
        assert len(alerts) == 3
        assert {a["alert_type"] for a in alerts} == {
            "price_hike",
            "suspicious",
            "trial_trap",
        }

    # Re-running /analyze is idempotent and does not duplicate alerts
    resp_again = client.get("/analyze")
    assert resp_again.status_code == 200
    body_again = resp_again.get_json()
    assert body_again["alerts_created"] == 0
    assert body_again["alerts_active"] == 3


def test_analyze_messy_sample_csv_matches_clean_counts(client) -> None:
    upload_resp = _upload_csv(client, MESSY_CSV.read_bytes(), filename="transactions_messy.csv")
    assert upload_resp.status_code == 201

    resp = client.get("/analyze")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["transactions_analyzed"] == 106
    assert body["merchants_analyzed"] == 16
    assert body["subscriptions_saved"] == 7
    assert body["alerts_created"] == 3
    assert body["counts_by_status"]["price_hike"] == 1
    assert body["counts_by_status"]["trial_trap"] == 1
    assert body["counts_by_status"]["suspicious"] == 1


def test_analyze_respects_whitelist_and_clears_stale_alert(client) -> None:
    assert _upload_csv(client, CLEAN_CSV.read_bytes()).status_code == 201
    first = client.get("/analyze").get_json()
    assert first["alerts_active"] == 3

    wl_resp = client.post("/whitelist", json={"merchant": "Spotify", "category": "music"})
    assert wl_resp.status_code == 201

    second = client.get("/analyze").get_json()
    assert second["counts_by_status"]["essential"] == 4
    assert second["counts_by_status"]["price_hike"] == 0
    assert second["alerts_active"] == 2

    alerts = client.get("/alerts").get_json()
    assert all(a["merchant_key"] != "spotify" for a in alerts)


def test_e2e_upload_whitelist_analyze_persists_subscriptions_and_alerts_without_mocks(
    client, db_file: Path
) -> None:
    """Full end-to-end test with zero monkeypatching: upload -> whitelist -> analyze -> DB assert."""
    upload_resp = _upload_csv(
        client, CLEAN_CSV.read_bytes(), filename="transactions_clean.csv"
    )
    assert upload_resp.status_code == 201
    assert upload_resp.get_json()["rows_inserted"] == 106

    wl_resp = client.post(
        "/whitelist", json={"merchant": "Spotify", "category": "music"}
    )
    assert wl_resp.status_code == 201

    analyze_resp = client.get("/analyze")
    assert analyze_resp.status_code == 200
    summary = analyze_resp.get_json()
    assert summary["transactions_analyzed"] == 106
    assert summary["merchants_analyzed"] == 16
    assert summary["subscriptions_saved"] == 7
    assert summary["alerts_created"] == 2
    assert summary["alerts_active"] == 2
    assert summary["counts_by_status"] == {
        "essential": 4,
        "trial_trap": 1,
        "suspicious": 1,
        "price_hike": 0,
        "subscription": 1,
        "not_enough_data": 4,
        "not_subscription": 5,
    }

    with closing(get_db_connection(db_file)) as conn:
        wl_rows = conn.execute("SELECT merchant_key, merchant, category FROM essential_whitelist").fetchall()
        assert len(wl_rows) == 1
        assert wl_rows[0]["merchant_key"] == "spotify"

        subs = {
            r["merchant_key"]: dict(r)
            for r in conn.execute("SELECT * FROM subscriptions").fetchall()
        }
        assert len(subs) == 7
        assert subs["spotify"]["status"] == "essential"
        assert subs["spotify"]["current_amount_paise"] == 17900
        assert subs["netflix"]["status"] == "subscription"
        assert subs["netflix"]["current_amount_paise"] == 14900
        assert subs["netflix"]["frequency_days"] == 31
        assert subs["focuscraft pro"]["status"] == "trial_trap"
        assert subs["focuscraft pro"]["previous_amount_paise"] == 200
        assert subs["focuscraft pro"]["current_amount_paise"] == 49900
        assert subs["zylosync app"]["status"] == "suspicious"
        assert subs["zylosync app"]["previous_amount_paise"] == 9900
        assert subs["zylosync app"]["current_amount_paise"] == 29900

        alerts = {
            (r["merchant_key"], r["alert_type"]): dict(r)
            for r in conn.execute("SELECT * FROM alerts").fetchall()
        }
        assert set(alerts.keys()) == {
            ("focuscraft pro", "trial_trap"),
            ("zylosync app", "suspicious"),
        }
        assert all(a["is_read"] == 0 for a in alerts.values())


def test_analyze_empty_db_returns_200_with_zero_counts_and_no_crash(client) -> None:
    resp = client.get("/analyze")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["transactions_analyzed"] == 0
    assert body["merchants_analyzed"] == 0
    assert body["subscriptions_saved"] == 0
    assert body["alerts_created"] == 0
    assert body["alerts_active"] == 0
    assert isinstance(body["analyzed_at"], str) and body["analyzed_at"]
    assert all(count == 0 for count in body["counts_by_status"].values())
    assert client.get("/subscriptions").get_json() == []
    assert client.get("/alerts").get_json() == []


def test_normalization_consistency_between_upload_and_whitelist(
    client, db_file: Path
) -> None:
    csv_text = (
        "txn_date,merchant,amount,payment_type\n"
        "2026-07-05,Netflix ,149.00,UPI AutoPay\n"
        "2026-08-05,netflix,149.00,UPI AutoPay\n"
        "2026-09-05,  NETFLIX  ,149.00,UPI AutoPay\n"
    )
    up = _upload_csv(client, csv_text.encode("utf-8"))
    assert up.status_code == 201
    assert up.get_json()["rows_inserted"] == 3

    # First analyze merges all casing/whitespace variants into 1 subscription
    a1 = client.get("/analyze")
    assert a1.status_code == 200
    assert a1.get_json()["merchants_analyzed"] == 1
    assert a1.get_json()["subscriptions_saved"] == 1
    subs1 = client.get("/subscriptions").get_json()
    assert len(subs1) == 1
    assert subs1[0]["merchant_key"] == "netflix"
    assert subs1[0]["status"] == "subscription"

    # Whitelisting "Netflix " then "netflix" upserts a single logical row
    w1 = client.post("/whitelist", json={"merchant": "Netflix ", "category": "media"})
    w2 = client.post("/whitelist", json={"merchant": "netflix", "category": "streaming"})
    assert w1.status_code == 201 and w2.status_code == 201
    assert w1.get_json()["id"] == w2.get_json()["id"]
    assert w2.get_json()["merchant_key"] == "netflix"

    with closing(get_db_connection(db_file)) as conn:
        wl_count = conn.execute("SELECT COUNT(*) AS c FROM essential_whitelist").fetchone()["c"]
        assert wl_count == 1

    # Re-analyze matches the whitelisted merchant despite trailing space/case differences
    a2 = client.get("/analyze")
    assert a2.status_code == 200
    assert a2.get_json()["counts_by_status"]["essential"] == 1
    assert a2.get_json()["counts_by_status"]["subscription"] == 0
    subs2 = client.get("/subscriptions").get_json()
    assert len(subs2) == 1
    assert subs2[0]["merchant_key"] == "netflix"
    assert subs2[0]["status"] == "essential"


def test_analyze_route_delegates_to_run_detection(
    client, monkeypatch: pytest.MonkeyPatch
) -> None:
    import backend.routes.api as api_mod

    called: dict[str, Any] = {}

    def fake_run_detection(conn: sqlite3.Connection) -> dict[str, Any]:
        called["is_sqlite_conn"] = isinstance(conn, sqlite3.Connection)
        return {
            "analyzed_at": "2026-12-31T00:00:00+00:00",
            "transactions_analyzed": 0,
            "merchants_analyzed": 0,
            "subscriptions_saved": 0,
            "counts_by_status": {},
            "alerts_created": 0,
            "alerts_active": 0,
        }

    monkeypatch.setattr(api_mod, "run_detection", fake_run_detection)
    resp = client.get("/analyze")
    assert resp.status_code == 200
    assert called["is_sqlite_conn"] is True
    assert resp.get_json()["analyzed_at"] == "2026-12-31T00:00:00+00:00"


# ---------------------------------------------------------------------------
# GET /subscriptions
# ---------------------------------------------------------------------------


def test_get_subscriptions_list_and_status_filtering(client) -> None:
    assert _upload_csv(client, CLEAN_CSV.read_bytes()).status_code == 201
    assert client.get("/analyze").status_code == 200

    all_resp = client.get("/subscriptions")
    assert all_resp.status_code == 200
    all_items = all_resp.get_json()
    assert isinstance(all_items, list)
    assert len(all_items) == 7

    hike_resp = client.get("/subscriptions?status=price_hike")
    assert hike_resp.status_code == 200
    hike_items = hike_resp.get_json()
    assert len(hike_items) == 1
    assert hike_items[0]["merchant"] == "Spotify"
    assert hike_items[0]["previous_amount_paise"] == 11900
    assert hike_items[0]["current_amount_paise"] == 17900
    assert hike_items[0]["previous_amount_rupees"] == "119.00"
    assert hike_items[0]["current_amount_rupees"] == "179.00"

    ess_resp = client.get("/subscriptions?status=essential")
    assert ess_resp.status_code == 200
    assert len(ess_resp.get_json()) == 3

    # Deterministic behavior for invalid/unknown status filter: HTTP 200 with []
    invalid_resp = client.get("/subscriptions?status=invalid_status")
    assert invalid_resp.status_code == 200
    assert invalid_resp.get_json() == []

    # Parameterized SQL safely handles SQL-injection input
    sqli_resp = client.get("/subscriptions?status=' OR '1'='1")
    assert sqli_resp.status_code == 200
    assert sqli_resp.get_json() == []


# ---------------------------------------------------------------------------
# GET /alerts
# ---------------------------------------------------------------------------


def test_get_alerts_list_and_unread_only_filtering(client, db_file: Path) -> None:
    assert _upload_csv(client, CLEAN_CSV.read_bytes()).status_code == 201
    assert client.get("/analyze").status_code == 200

    all_alerts = client.get("/alerts").get_json()
    assert len(all_alerts) == 3
    assert all(a["is_read"] is False for a in all_alerts)

    # Mark one alert read in SQLite
    read_id = all_alerts[0]["id"]
    with closing(get_db_connection(db_file)) as conn:
        with conn:
            conn.execute("UPDATE alerts SET is_read = 1 WHERE id = ?", (read_id,))

    unread_resp = client.get("/alerts?unread_only=true")
    assert unread_resp.status_code == 200
    unread_alerts = unread_resp.get_json()
    assert len(unread_alerts) == 2
    assert all(a["is_read"] is False for a in unread_alerts)
    assert all(a["id"] != read_id for a in unread_alerts)

    all_again_resp = client.get("/alerts?unread_only=false")
    assert all_again_resp.status_code == 200
    assert len(all_again_resp.get_json()) == 3

    bad_param_resp = client.get("/alerts?unread_only=maybe")
    assert bad_param_resp.status_code == 400
    assert "error" in bad_param_resp.get_json()


# ---------------------------------------------------------------------------
# POST /whitelist
# ---------------------------------------------------------------------------


def test_whitelist_create_and_upsert(client, db_file: Path) -> None:
    r1 = client.post(
        "/whitelist",
        json={"merchant": "Society Maintenance", "category": "housing"},
    )
    assert r1.status_code == 201
    rec1 = r1.get_json()
    assert rec1["merchant"] == "Society Maintenance"
    assert rec1["merchant_key"] == "society maintenance"
    assert rec1["category"] == "housing"
    assert isinstance(rec1["id"], int)
    assert rec1["added_at"]

    # Upsert with case/spacing variation updates the existing row in place
    r2 = client.post(
        "/whitelist",
        json={"merchant": "  SOCIETY   MAINTENANCE ", "category": "essential_housing"},
    )
    assert r2.status_code == 201
    rec2 = r2.get_json()
    assert rec2["id"] == rec1["id"]
    assert rec2["merchant_key"] == "society maintenance"
    assert rec2["category"] == "essential_housing"

    with closing(get_db_connection(db_file)) as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM essential_whitelist").fetchone()["c"]
        assert count == 1


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"merchant": ""},
        {"merchant": "   "},
        {"merchant": 123},
        {"merchant": "Rent", "category": ["housing"]},
    ],
)
def test_whitelist_invalid_json_payloads_return_400(client, payload: dict[str, Any]) -> None:
    resp = client.post("/whitelist", json=payload)
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_whitelist_non_json_body_returns_400(client) -> None:
    resp = client.post("/whitelist", data="not json", content_type="text/plain")
    assert resp.status_code == 400
    assert "error" in resp.get_json()


# ---------------------------------------------------------------------------
# Error handlers & architectural thin-route guard
# ---------------------------------------------------------------------------


def test_404_and_500_return_clean_json(db_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.routes.api as api_mod

    app = create_app(db_path=db_file)
    app.config["TESTING"] = False
    app.config["PROPAGATE_EXCEPTIONS"] = False
    test_client = app.test_client()

    r404 = test_client.get("/does-not-exist")
    assert r404.status_code == 404
    assert r404.get_json() == {"error": "Resource not found."}

    def boom(_conn: sqlite3.Connection) -> dict[str, Any]:
        raise RuntimeError("simulated unexpected failure")

    monkeypatch.setattr(api_mod, "run_detection", boom)
    r500 = test_client.get("/analyze")
    assert r500.status_code == 500
    assert r500.get_json() == {"error": "Internal server error."}


def test_routes_stay_thin_without_direct_sql_or_engine_imports(app) -> None:
    """AST-audit every actual Flask route handler in api.py and app.py.

    Confirms we inspect the real registered route functions (not an empty stub),
    and enforces zero direct SQL queries, DB execution calls, detection engine
    imports, or inline loops/comprehensions inside route handlers.
    """
    route_files = [
        (
            ROOT_DIR / "backend" / "routes" / "api.py",
            {
                "/upload",
                "/analyze",
                "/subscriptions",
                "/alerts",
                "/alerts/<int:alert_id>",
                "/whitelist",
                "/whitelist/<int:whitelist_id>",
                "/transactions",
                "/sample-csv",
            },
        ),
        (ROOT_DIR / "backend" / "app.py", {"/health", "/", "/assets/<path:filename>"}),
    ]
    forbidden_import_roots = {
        "sqlite3",
        "sqlalchemy",
        "decimal",
        "statistics",
        "datetime",
        "re",
    }
    forbidden_db_methods = {
        "execute",
        "executemany",
        "executescript",
        "cursor",
        "fetchall",
        "fetchone",
        "fetchmany",
    }
    sql_pattern = re.compile(
        r"\b(SELECT\s+.+\s+FROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|"
        r"CREATE\s+TABLE|DROP\s+TABLE|ALTER\s+TABLE)\b",
        re.IGNORECASE | re.DOTALL,
    )
    route_decorator_names = {"route", "get", "post", "put", "patch", "delete"}

    discovered_routes: set[str] = set()

    for file_path, expected_routes in route_files:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(file_path))

        # 1. Module-level import audit
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden_import_roots, f"{file_path.name} imports {alias.name}"
                    assert not alias.name.startswith("backend.engine"), f"{file_path.name} imports {alias.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                top = mod.split(".")[0]
                assert top not in forbidden_import_roots, f"{file_path.name} imports from {mod}"
                assert not mod.startswith("backend.engine"), f"{file_path.name} imports from {mod}"

        # 2. Locate actual decorated Flask route handler functions
        file_routes: dict[str, ast.FunctionDef] = {}
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            for dec in node.decorator_list:
                if (
                    isinstance(dec, ast.Call)
                    and isinstance(dec.func, ast.Attribute)
                    and dec.func.attr in route_decorator_names
                    and dec.args
                    and isinstance(dec.args[0], ast.Constant)
                    and isinstance(dec.args[0].value, str)
                ):
                    file_routes[dec.args[0].value] = node

        assert expected_routes.issubset(file_routes.keys()), (
            f"Missing expected route handlers in {file_path.name}: "
            f"{expected_routes - set(file_routes.keys())}"
        )
        discovered_routes.update(file_routes.keys())

        # 3. Audit every actual route handler body
        for route_path, func_node in file_routes.items():
            assert len(func_node.body) >= 1, f"Route {route_path} has empty body"
            for inner in ast.walk(func_node):
                if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute):
                    assert inner.func.attr not in forbidden_db_methods, (
                        f"Route {route_path} ({func_node.name}) calls direct DB method "
                        f".{inner.func.attr}()"
                    )
                if isinstance(inner, ast.Constant) and isinstance(inner.value, str):
                    assert not sql_pattern.search(inner.value), (
                        f"Route {route_path} ({func_node.name}) contains raw SQL literal"
                    )
                assert not isinstance(
                    inner,
                    (ast.For, ast.While, ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp),
                ), (
                    f"Route {route_path} ({func_node.name}) contains inline loop/comprehension "
                    f"({type(inner).__name__}); move computation to backend/services/ or backend/engine/"
                )

    # 4. Cross-check against the live Flask app URL map
    live_rules = {rule.rule for rule in app.url_map.iter_rules() if rule.endpoint != "static"}
    assert discovered_routes == {
        "/",
        "/assets/<path:filename>",
        "/health",
        "/upload",
        "/analyze",
        "/subscriptions",
        "/alerts",
        "/alerts/<int:alert_id>",
        "/whitelist",
        "/whitelist/<int:whitelist_id>",
        "/transactions",
        "/sample-csv",
    }
    assert discovered_routes.issubset(live_rules)


def test_dashboard_support_endpoints_transactions_alert_patch_whitelist_crud_and_sample_csv(
    client,
) -> None:
    # 1. Built-in synthetic sample CSV endpoint
    sample_resp = client.get("/api/sample-csv?dataset=clean")
    assert sample_resp.status_code == 200
    sample_body = sample_resp.get_json()
    assert sample_body["filename"] == "transactions_clean.csv"
    assert "Netflix" in sample_body["csv_text"]
    assert client.get("/api/sample-csv?dataset=unknown").status_code == 400

    # 2. Upload via /api/upload and analyze via /api/analyze
    assert _upload_csv(client, CLEAN_CSV.read_bytes()).status_code == 201
    assert client.get("/api/analyze").status_code == 200

    # 3. GET /transactions with filters
    all_tx = client.get("/api/transactions")
    assert all_tx.status_code == 200
    tx_items = all_tx.get_json()
    assert len(tx_items) == 106
    assert all(isinstance(t["amount_paise"], int) for t in tx_items)

    spotify_tx = client.get("/api/transactions?merchant_key=spotify").get_json()
    assert len(spotify_tx) == 6
    assert all(t["classification"] == "price_hike" for t in spotify_tx)

    # 4. PATCH /alerts/<id> marks alert reviewed and persists
    alerts = client.get("/api/alerts").get_json()
    first_id = alerts[0]["id"]
    patch_resp = client.patch(f"/api/alerts/{first_id}", json={"is_read": True})
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["is_read"] is True
    assert len(client.get("/api/alerts?unread_only=true").get_json()) == 2
    assert client.patch("/api/alerts/99999", json={"is_read": True}).status_code == 404
    assert client.patch(f"/api/alerts/{first_id}", json={"is_read": "yes"}).status_code == 400

    # 5. GET /whitelist & DELETE /whitelist/<id>
    created = client.post("/api/whitelist", json={"merchant": "Spotify", "category": "music"}).get_json()
    wl_list = client.get("/api/whitelist").get_json()
    assert len(wl_list) == 1 and wl_list[0]["id"] == created["id"]
    del_resp = client.delete(f"/api/whitelist/{created['id']}")
    assert del_resp.status_code == 200
    assert client.get("/api/whitelist").get_json() == []
    assert client.delete(f"/api/whitelist/{created['id']}").status_code == 404
