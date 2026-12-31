"""Shared data schema contracts and environment validation for SubGuard.

All backend modules, API integrations, and frontend adapters share these
contracts so teammates can build and evolve modules independently without
breaking cross-module interfaces.

Design rules:
  - Uses Python standard library dataclasses (Pydantic is not installed).
  - Never uses floating-point arithmetic for currency; rupee strings are
    validated with Decimal and converted to exact positive integer paise.
  - Preserves backward compatibility with existing Flask REST API payloads
    (`/transactions`, `/subscriptions`, `/alerts`, `/whitelist`) via adapter
    constructors (`from_api_record`, `from_alert_record`, `from_whitelist_record`).
  - Raises `SchemaValidationError(ValueError)` with structured field errors
    (`[{"field": "...", "reason": "..."}]`) whenever contract validation fails.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date as DateType
from decimal import Decimal, DecimalException
import os
import re
from typing import Any

_STRICT_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

VALID_SUBSCRIPTION_STATUSES: frozenset[str] = frozenset(
    {
        "active",
        "subscription",
        "price_hike",
        "trial_trap",
        "suspicious",
        "essential",
        "upcoming",
        "needs_review",
    }
)

VALID_BILLING_FREQUENCIES: frozenset[str] = frozenset(
    {"weekly", "monthly", "yearly", "variable", "unknown"}
)

VALID_RISK_LEVELS: frozenset[str] = frozenset({"low", "medium", "high"})

VALID_SUSPICIOUS_STATUSES: frozenset[str] = frozenset(
    {"open", "needs_review", "reviewed", "safe", "trusted", "trial_trap", "suspicious"}
)


class SchemaValidationError(ValueError):
    """Raised when input data violates a shared SubGuard schema contract.

    Attributes:
        errors: List of structured dicts `{"field": str, "reason": str}`.
    """

    def __init__(self, errors: list[dict[str, str]]) -> None:
        cleaned = [
            {"field": str(e.get("field", "unknown")), "reason": str(e.get("reason", "Invalid value."))}
            for e in errors
        ] or [{"field": "schema", "reason": "Schema validation failed."}]
        self.errors: list[dict[str, str]] = cleaned
        summary = "; ".join(f"{e['field']}: {e['reason']}" for e in cleaned)
        super().__init__(summary)


def _format_paise(paise: int) -> str:
    rupees, rem = divmod(abs(paise), 100)
    sign = "-" if paise < 0 else ""
    return f"{sign}{rupees}.{rem:02d}"


def _validate_non_empty_str(
    value: Any, field: str, errors: list[dict[str, str]]
) -> str:
    if not isinstance(value, str) or not value.strip():
        errors.append({"field": field, "reason": "Must be a non-empty string."})
        return ""
    return value.strip()


def _validate_optional_str(
    value: Any, field: str, errors: list[dict[str, str]]
) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        errors.append({"field": field, "reason": "Must be a string or null."})
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _validate_iso_date(
    value: Any, field: str, errors: list[dict[str, str]], *, required: bool = True
) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            errors.append({"field": field, "reason": "Must be a YYYY-MM-DD date string."})
        return None
    if isinstance(value, DateType):
        return value.isoformat()
    if not isinstance(value, str):
        errors.append({"field": field, "reason": "Must be a YYYY-MM-DD date string."})
        return None
    cleaned = value.strip()
    if not _STRICT_ISO_DATE_RE.match(cleaned):
        errors.append({"field": field, "reason": f"Invalid date '{value}'; expected YYYY-MM-DD."})
        return None
    try:
        return DateType.fromisoformat(cleaned).isoformat()
    except ValueError as exc:
        errors.append({"field": field, "reason": f"Invalid calendar date '{value}': {exc}"})
        return None


def _validate_positive_rupee_amount(
    value: Any, field: str, errors: list[dict[str, str]]
) -> tuple[str, int]:
    """Validate positive decimal amount (str/Decimal/int, never float) into (rupee_str, paise)."""
    if isinstance(value, bool) or isinstance(value, float):
        errors.append(
            {
                "field": field,
                "reason": "Must be a decimal string, Decimal, or integer rupees (never float).",
            }
        )
        return "0.00", 0

    raw_str = str(value).strip() if value is not None else ""
    if not raw_str:
        errors.append({"field": field, "reason": "Must be a positive decimal amount."})
        return "0.00", 0

    try:
        dec = Decimal(raw_str)
    except DecimalException:
        errors.append({"field": field, "reason": f"Invalid decimal amount '{value}'."})
        return "0.00", 0

    if not dec.is_finite() or dec <= 0:
        errors.append({"field": field, "reason": f"Amount '{value}' must be finite and > 0."})
        return "0.00", 0

    scaled = dec.scaleb(2)
    if scaled != scaled.to_integral_value():
        errors.append(
            {"field": field, "reason": f"Amount '{value}' supports at most 2 decimal places."}
        )
        return "0.00", 0

    paise = int(scaled)
    return _format_paise(paise), paise


def _frequency_days_to_label(frequency_days: int | None) -> str:
    if frequency_days is None:
        return "variable"
    if frequency_days <= 10:
        return "weekly"
    if 24 <= frequency_days <= 35:
        return "monthly"
    if frequency_days >= 350:
        return "yearly"
    return "variable"


@dataclass(frozen=True)
class TransactionContract:
    """Shared contract for an individual payment transaction.

    Required fields:
        date (str): Strict ISO date ``YYYY-MM-DD``.
        merchant (str): Non-empty merchant display name.
        amount (str): Exact positive rupee string formatted to 2 decimals (e.g. ``"149.00"``).
        payment_method (str): Non-empty payment rail (e.g. ``"UPI AutoPay"``, ``"Credit Card"``).

    Optional fields:
        transaction_id (str | None): External or database transaction identifier.
        category (str | None): Optional human-readable spending category.
        amount_paise (int): Exact integer paise backing ``amount``.
    """

    date: str
    merchant: str
    amount: str
    payment_method: str
    transaction_id: str | None = None
    category: str | None = None
    amount_paise: int = 0

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> TransactionContract:
        """Validate and construct a TransactionContract from a mapping."""
        if not isinstance(payload, Mapping):
            raise SchemaValidationError([{"field": "payload", "reason": "Expected a mapping."}])

        errors: list[dict[str, str]] = []
        raw_id = payload.get("transaction_id")
        if raw_id is not None and not isinstance(raw_id, (str, int)):
            errors.append({"field": "transaction_id", "reason": "Must be a string, int, or null."})
            tx_id = None
        else:
            tx_id = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() else None

        tx_date = _validate_iso_date(payload.get("date", payload.get("txn_date")), "date", errors)
        merchant = _validate_non_empty_str(payload.get("merchant"), "merchant", errors)
        amount_str, paise = _validate_positive_rupee_amount(payload.get("amount"), "amount", errors)
        payment_method = _validate_non_empty_str(
            payload.get("payment_method", payload.get("payment_type")),
            "payment_method",
            errors,
        )
        category = _validate_optional_str(payload.get("category"), "category", errors)

        if errors:
            raise SchemaValidationError(errors)

        assert tx_date is not None
        return cls(
            transaction_id=tx_id,
            date=tx_date,
            merchant=merchant,
            amount=amount_str,
            payment_method=payment_method,
            category=category,
            amount_paise=paise,
        )

    @classmethod
    def from_api_record(cls, record: Mapping[str, Any]) -> TransactionContract:
        """Adapt an existing ``GET /transactions`` API record into this contract."""
        raw_id = record.get("id")
        paise = int(record["amount_paise"])
        return cls.from_dict(
            {
                "transaction_id": f"TXN-{int(raw_id):04d}" if raw_id is not None else None,
                "date": record.get("txn_date"),
                "merchant": record.get("merchant"),
                "amount": _format_paise(paise),
                "payment_method": record.get("payment_type"),
                "category": record.get("classification"),
            }
        )

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable shared contract representation."""
        return {
            "transaction_id": self.transaction_id,
            "date": self.date,
            "merchant": self.merchant,
            "amount": self.amount,
            "payment_method": self.payment_method,
            "category": self.category,
        }


@dataclass(frozen=True)
class SubscriptionContract:
    """Shared contract for a detected recurring mandate / subscription.

    Required fields:
        merchant (str): Merchant display name.
        amount (str): Exact positive rupee string formatted to 2 decimals.
        billing_frequency (str): One of ``weekly``, ``monthly``, ``yearly``, ``variable``, ``unknown``.
        status (str): Canonical mandate status (e.g. ``subscription``, ``price_hike``, ``essential``).

    Optional fields:
        subscription_id (str | None): Database or logical subscription identifier.
        next_renewal (str | None): Projected ISO date ``YYYY-MM-DD`` or ``None``.
        amount_paise (int): Exact integer paise backing ``amount``.
    """

    merchant: str
    amount: str
    billing_frequency: str
    status: str
    subscription_id: str | None = None
    next_renewal: str | None = None
    amount_paise: int = 0

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> SubscriptionContract:
        if not isinstance(payload, Mapping):
            raise SchemaValidationError([{"field": "payload", "reason": "Expected a mapping."}])

        errors: list[dict[str, str]] = []
        raw_id = payload.get("subscription_id")
        if raw_id is not None and not isinstance(raw_id, (str, int)):
            errors.append({"field": "subscription_id", "reason": "Must be a string, int, or null."})
            sub_id = None
        else:
            sub_id = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() else None

        merchant = _validate_non_empty_str(payload.get("merchant"), "merchant", errors)
        amount_str, paise = _validate_positive_rupee_amount(payload.get("amount"), "amount", errors)

        freq = _validate_non_empty_str(
            payload.get("billing_frequency"), "billing_frequency", errors
        ).lower()
        if freq and freq not in VALID_BILLING_FREQUENCIES:
            errors.append(
                {
                    "field": "billing_frequency",
                    "reason": f"Unsupported billing_frequency '{freq}'; expected one of {sorted(VALID_BILLING_FREQUENCIES)}.",
                }
            )

        next_renewal = _validate_iso_date(
            payload.get("next_renewal"), "next_renewal", errors, required=False
        )

        status = _validate_non_empty_str(payload.get("status"), "status", errors).lower()
        if status and status not in VALID_SUBSCRIPTION_STATUSES:
            errors.append(
                {
                    "field": "status",
                    "reason": f"Unsupported status '{status}'; expected one of {sorted(VALID_SUBSCRIPTION_STATUSES)}.",
                }
            )

        if errors:
            raise SchemaValidationError(errors)

        return cls(
            subscription_id=sub_id,
            merchant=merchant,
            amount=amount_str,
            billing_frequency=freq,
            next_renewal=next_renewal,
            status=status,
            amount_paise=paise,
        )

    @classmethod
    def from_api_record(cls, record: Mapping[str, Any]) -> SubscriptionContract:
        """Adapt an existing ``GET /subscriptions`` API record into this contract."""
        raw_id = record.get("id")
        paise = int(record["current_amount_paise"])
        freq_days = record.get("frequency_days")
        return cls.from_dict(
            {
                "subscription_id": str(raw_id) if raw_id is not None else None,
                "merchant": record.get("merchant"),
                "amount": _format_paise(paise),
                "billing_frequency": _frequency_days_to_label(
                    int(freq_days) if freq_days is not None else None
                ),
                "next_renewal": record.get("next_expected_date"),
                "status": record.get("status"),
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "subscription_id": self.subscription_id,
            "merchant": self.merchant,
            "amount": self.amount,
            "billing_frequency": self.billing_frequency,
            "next_renewal": self.next_renewal,
            "status": self.status,
        }


@dataclass(frozen=True)
class SuspiciousPaymentContract:
    """Shared contract for an explainable suspicious-payment alert.

    Required fields:
        merchant (str): Merchant display name.
        risk_level (str): One of ``low``, ``medium``, ``high``.
        detection_reason (str): Human-readable numerical reason (never unverified "fraud").
        status (str): Triage state (e.g. ``open``, ``needs_review``, ``reviewed``, ``safe``).

    Optional fields:
        transaction_id (str | None): Related transaction or alert reference ID.
    """

    merchant: str
    risk_level: str
    detection_reason: str
    status: str
    transaction_id: str | None = None

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> SuspiciousPaymentContract:
        if not isinstance(payload, Mapping):
            raise SchemaValidationError([{"field": "payload", "reason": "Expected a mapping."}])

        errors: list[dict[str, str]] = []
        raw_id = payload.get("transaction_id")
        if raw_id is not None and not isinstance(raw_id, (str, int)):
            errors.append({"field": "transaction_id", "reason": "Must be a string, int, or null."})
            tx_id = None
        else:
            tx_id = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() else None

        merchant = _validate_non_empty_str(payload.get("merchant"), "merchant", errors)
        risk = _validate_non_empty_str(payload.get("risk_level"), "risk_level", errors).lower()
        if risk and risk not in VALID_RISK_LEVELS:
            errors.append(
                {
                    "field": "risk_level",
                    "reason": f"Invalid risk_level '{risk}'; expected one of {sorted(VALID_RISK_LEVELS)}.",
                }
            )

        reason = _validate_non_empty_str(
            payload.get("detection_reason"), "detection_reason", errors
        )
        status = _validate_non_empty_str(payload.get("status"), "status", errors).lower()
        if status and status not in VALID_SUSPICIOUS_STATUSES:
            errors.append(
                {
                    "field": "status",
                    "reason": f"Invalid status '{status}'; expected one of {sorted(VALID_SUSPICIOUS_STATUSES)}.",
                }
            )

        if errors:
            raise SchemaValidationError(errors)

        return cls(
            transaction_id=tx_id,
            merchant=merchant,
            risk_level=risk,
            detection_reason=reason,
            status=status,
        )

    @classmethod
    def from_alert_record(
        cls,
        alert: Mapping[str, Any],
        *,
        transaction_id: str | int | None = None,
    ) -> SuspiciousPaymentContract:
        """Adapt an existing ``GET /alerts`` API record into this contract."""
        alert_type = str(alert.get("alert_type", "")).lower()
        risk_level = "high" if alert_type in ("trial_trap", "price_hike") else "medium"
        status = "reviewed" if bool(alert.get("is_read")) else "needs_review"
        resolved_tx_id = (
            f"TXN-{int(transaction_id):04d}"
            if isinstance(transaction_id, int)
            else transaction_id
            if transaction_id is not None
            else f"ALERT-{alert['id']}"
            if alert.get("id") is not None
            else None
        )
        return cls.from_dict(
            {
                "transaction_id": resolved_tx_id,
                "merchant": alert.get("merchant"),
                "risk_level": risk_level,
                "detection_reason": alert.get("message"),
                "status": status,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "merchant": self.merchant,
            "risk_level": self.risk_level,
            "detection_reason": self.detection_reason,
            "status": self.status,
        }


@dataclass(frozen=True)
class EssentialPaymentContract:
    """Shared contract for an essential/trusted merchant protection entry.

    Required fields:
        merchant (str): Merchant display name.
        is_essential (bool): Whether the merchant is protected as an essential payment.

    Optional fields:
        category (str | None): Category label (e.g. ``"Rent"``, ``"Electricity"``, ``"Wi-Fi & Broadband"``).
    """

    merchant: str
    is_essential: bool = True
    category: str | None = None

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> EssentialPaymentContract:
        if not isinstance(payload, Mapping):
            raise SchemaValidationError([{"field": "payload", "reason": "Expected a mapping."}])

        errors: list[dict[str, str]] = []
        merchant = _validate_non_empty_str(payload.get("merchant"), "merchant", errors)
        category = _validate_optional_str(payload.get("category"), "category", errors)
        raw_flag = payload.get("is_essential", True)
        if not isinstance(raw_flag, bool):
            errors.append({"field": "is_essential", "reason": "Must be a boolean."})
            flag = True
        else:
            flag = raw_flag

        if errors:
            raise SchemaValidationError(errors)

        return cls(merchant=merchant, category=category, is_essential=flag)

    @classmethod
    def from_whitelist_record(cls, record: Mapping[str, Any]) -> EssentialPaymentContract:
        """Adapt an existing ``GET /whitelist`` or ``POST /whitelist`` record."""
        return cls.from_dict(
            {
                "merchant": record.get("merchant"),
                "category": record.get("category"),
                "is_essential": True,
            }
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "merchant": self.merchant,
            "category": self.category,
            "is_essential": self.is_essential,
        }


@dataclass(frozen=True)
class EnvironmentConfig:
    """Validated runtime environment configuration (no hardcoded secrets)."""

    flask_env: str
    flask_debug: bool
    flask_host: str
    flask_port: int
    database_path: str
    config_path: str
    secret_key: str | None


def validate_environment(
    environ: Mapping[str, str] | None = None,
    *,
    require_secret_key: bool = False,
) -> EnvironmentConfig:
    """Validate runtime environment variables with safe local defaults.

    Raises:
        SchemaValidationError: If port/debug/env values are malformed or if
            ``SECRET_KEY`` is missing when ``require_secret_key=True``.
    """
    env = os.environ if environ is None else environ
    errors: list[dict[str, str]] = []

    flask_env = (env.get("FLASK_ENV") or "development").strip().lower()
    if flask_env not in ("development", "testing", "production"):
        errors.append(
            {
                "field": "FLASK_ENV",
                "reason": "Must be 'development', 'testing', or 'production'.",
            }
        )

    raw_debug = (env.get("FLASK_DEBUG") or "0").strip().lower()
    if raw_debug not in ("0", "1", "true", "false", "yes", "no"):
        errors.append(
            {"field": "FLASK_DEBUG", "reason": "Must be a boolean flag (0/1/true/false)."}
        )
    flask_debug = raw_debug in ("1", "true", "yes")

    flask_host = (env.get("FLASK_HOST") or "127.0.0.1").strip()
    if not flask_host:
        errors.append({"field": "FLASK_HOST", "reason": "Must be a non-empty host string."})

    raw_port = (env.get("FLASK_PORT") or "5000").strip()
    try:
        flask_port = int(raw_port)
        if not (1 <= flask_port <= 65535):
            raise ValueError("out of range")
    except ValueError:
        errors.append(
            {"field": "FLASK_PORT", "reason": "Must be an integer port between 1 and 65535."}
        )
        flask_port = 5000

    db_path = (env.get("DB_PATH") or env.get("DATABASE_PATH") or "data/subguard.db").strip()
    if not db_path:
        errors.append({"field": "DATABASE_PATH", "reason": "Must not be empty."})

    config_path = (env.get("CONFIG_PATH") or "config/settings.yaml").strip()
    if not config_path:
        errors.append({"field": "CONFIG_PATH", "reason": "Must not be empty."})

    raw_secret = env.get("SECRET_KEY")
    secret_key = raw_secret.strip() if isinstance(raw_secret, str) and raw_secret.strip() else None
    if require_secret_key and not secret_key:
        errors.append(
            {
                "field": "SECRET_KEY",
                "reason": "SECRET_KEY is required in production/strict mode.",
            }
        )

    if errors:
        raise SchemaValidationError(errors)

    return EnvironmentConfig(
        flask_env=flask_env,
        flask_debug=flask_debug,
        flask_host=flask_host,
        flask_port=flask_port,
        database_path=db_path,
        config_path=config_path,
        secret_key=secret_key,
    )


# Concise public aliases for shared contracts
Transaction = TransactionContract
Subscription = SubscriptionContract
SuspiciousPayment = SuspiciousPaymentContract
EssentialPayment = EssentialPaymentContract
