"""Pure-Python detection engine for SubGuard.

Hard rule: modules in backend/engine/ must never import Flask or the database.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config" / "settings.yaml"


def load_settings(config_path: Path | str | None = None) -> dict[str, Any]:
    """Load detection rules and thresholds from config/settings.yaml."""
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}, got {type(data).__name__}")
    return data


def format_paise(amount_paise: int) -> str:
    """Format integer paise as a rupee string (e.g. 14900 -> '149.00') without floats."""
    if isinstance(amount_paise, bool) or not isinstance(amount_paise, int):
        raise TypeError(f"amount_paise must be int, got {type(amount_paise).__name__}")
    sign = "-" if amount_paise < 0 else ""
    rupees, paise = divmod(abs(amount_paise), 100)
    return f"{sign}{rupees}.{paise:02d}"
