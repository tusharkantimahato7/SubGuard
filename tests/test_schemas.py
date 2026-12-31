"""Unit and API-adapter contract tests for backend/schemas.py."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from backend.app import create_app
from backend.schemas import (
    EssentialPayment,
    SchemaValidationError,
    Subscription,
    SuspiciousPayment,
    Transaction,
    validate_environment,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"


def test_transaction_contract_valid_and_invalid() -> None:
    tx = Transaction.from_dict(
        {
            "transaction_id": "TXN-0001",
            "date": "2026-07-05",
            "merchant": "Netflix",
            "amount": "149.00",
            "payment_method": "UPI AutoPay",
            "category": "Entertainment",
        }
    )
    assert tx.amount_paise == 14900
    assert tx.to_dict() == {
        "transaction_id": "TXN-0001",
        "date": "2026-07-05",
        "merchant": "Netflix",
        "amount": "149.00",
        "payment_method": "UPI AutoPay",
        "category": "Entertainment",
    }

    with pytest.raises(SchemaValidationError) as exc:
        Transaction.from_dict(
            {
                "date": "2026-02-30",
                "merchant": "",
                "amount": 149.0,  # floats must be rejected
                "payment_method": "",
            }
        )
    fields = {e["field"] for e in exc.value.errors}
    assert fields == {"date", "merchant", "amount", "payment_method"}


def test_subscription_suspicious_and_essential_contracts() -> None:
    sub = Subscription.from_dict(
        {
            "subscription_id": "1",
            "merchant": "Spotify",
            "amount": "179.00",
            "billing_frequency": "monthly",
            "next_renewal": "2027-01-12",
            "status": "price_hike",
        }
    )
    assert sub.amount_paise == 17900
    assert sub.to_dict()["billing_frequency"] == "monthly"

    susp = SuspiciousPayment.from_dict(
        {
            "transaction_id": "TXN-0097",
            "merchant": "FocusCraft Pro",
            "risk_level": "high",
            "detection_reason": "Tiny Rs 2.00 charge followed 7 days later by Rs 499.00.",
            "status": "needs_review",
        }
    )
    assert susp.to_dict()["risk_level"] == "high"

    ess = EssentialPayment.from_dict(
        {"merchant": "House Rent", "category": "Rent", "is_essential": True}
    )
    assert ess.to_dict() == {
        "merchant": "House Rent",
        "category": "Rent",
        "is_essential": True,
    }

    with pytest.raises(SchemaValidationError):
        SuspiciousPayment.from_dict(
            {
                "merchant": "Unknown",
                "risk_level": "critical",
                "detection_reason": "Reason",
                "status": "needs_review",
            }
        )

    with pytest.raises(SchemaValidationError):
        EssentialPayment.from_dict({"merchant": "Rent", "is_essential": "yes"})


def test_schema_adapters_match_live_api_payloads(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "schema_api.db")
    client = app.test_client()

    up = client.post(
        "/upload",
        data={"file": (io.BytesIO(CLEAN_CSV.read_bytes()), "transactions_clean.csv")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    assert client.get("/analyze").status_code == 200
    wl_resp = client.post("/whitelist", json={"merchant": "House Rent", "category": "Rent"})
    assert wl_resp.status_code == 201

    tx_records = client.get("/transactions").get_json()
    sub_records = client.get("/subscriptions").get_json()
    alert_records = client.get("/alerts").get_json()
    wl_records = client.get("/whitelist").get_json()

    tx_contracts = [Transaction.from_api_record(r) for r in tx_records]
    sub_contracts = [Subscription.from_api_record(r) for r in sub_records]
    susp_contracts = [SuspiciousPayment.from_alert_record(r) for r in alert_records]
    ess_contracts = [EssentialPayment.from_whitelist_record(r) for r in wl_records]

    assert len(tx_contracts) == 106
    assert len(sub_contracts) == 7
    assert len(susp_contracts) == 3
    assert len(ess_contracts) == 1
    assert ess_contracts[0].to_dict() == {
        "merchant": "House Rent",
        "category": "Rent",
        "is_essential": True,
    }


def test_validate_environment_defaults_and_strict_mode() -> None:
    cfg = validate_environment({})
    assert cfg.flask_env == "development"
    assert cfg.flask_port == 5000
    assert cfg.flask_debug is False
    assert cfg.secret_key is None

    with pytest.raises(SchemaValidationError) as exc:
        validate_environment({"FLASK_PORT": "99999", "FLASK_ENV": "invalid"}, require_secret_key=True)
    fields = {e["field"] for e in exc.value.errors}
    assert {"FLASK_PORT", "FLASK_ENV", "SECRET_KEY"}.issubset(fields)
