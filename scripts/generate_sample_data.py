"""Generate ~6 months of synthetic transaction CSVs and answer key for SubGuard.

All monetary amounts are handled internally as integer paise (never floats) and
formatted as rupee decimals (e.g. 14900 -> "149.00") when written to CSV.
Synthetic data only — no real bank or UPI records.
"""

from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT_DIR / "data" / "sample"
ANSWER_KEY_DIR = ROOT_DIR / "data" / "answer_key"

CLEAN_CSV_PATH = SAMPLE_DIR / "transactions_clean.csv"
MESSY_CSV_PATH = SAMPLE_DIR / "transactions_messy.csv"
ANSWER_KEY_PATH = ANSWER_KEY_DIR / "expected_labels.json"

SEED = 42
START_DATE = date(2026, 7, 1)
END_DATE = date(2026, 12, 31)
CSV_COLUMNS = ["date", "merchant", "amount", "payment_type"]


@dataclass(frozen=True)
class TxRow:
    tx_date: date
    clean_merchant: str
    messy_merchant: str
    amount_paise: int
    payment_type: str


def format_paise(amount_paise: int) -> str:
    """Format positive integer paise as a decimal rupee string without floats."""
    if amount_paise <= 0:
        raise ValueError(f"Amount must be positive paise, got {amount_paise}")
    rupees, paise = divmod(amount_paise, 100)
    return f"{rupees}.{paise:02d}"


def make_messy_name(
    rng: random.Random,
    base: str,
    *,
    prefixes: tuple[str, ...] = ("UPI/", "UPI-", "POS ", "AUTOPAY ", ""),
    domains: tuple[str, ...] = ("", ".COM"),
) -> str:
    """Create a realistic messy bank/UPI merchant string from a clean name."""
    prefix = rng.choice(prefixes)
    domain = rng.choice(domains)
    upper = base.upper()
    ref_num = rng.randint(1000, 9999)
    sep = rng.choice(["*", " #", " "])
    return f"{prefix}{upper}{domain}{sep}{ref_num}".strip()


def build_dataset(seed: int = SEED) -> tuple[list[TxRow], dict]:
    """Build deterministic ~6-month synthetic transactions and expected labels."""
    rng = random.Random(seed)
    rows: list[TxRow] = []

    # 1. Steady subscription: Netflix Rs 149 monthly (6 months)
    netflix_dates = [
        date(2026, 7, 5),
        date(2026, 8, 5),
        date(2026, 9, 4),
        date(2026, 10, 5),
        date(2026, 11, 5),
        date(2026, 12, 5),
    ]
    netflix_messy = [
        "NETFLIX.COM*8823",
        "UPI-NETFLIX.COM*4190",
        "AUTOPAY NETFLIX*7712",
        "NETFLIX.COM*3304",
        "POS NETFLIX*5120",
        "NETFLIX.COM*6049",
    ]
    for tx_date, messy in zip(netflix_dates, netflix_messy):
        rows.append(TxRow(tx_date, "Netflix", messy, 14900, "UPI AutoPay"))

    # 2. Price hike: Spotify Rs 119 -> Rs 179 monthly (4 months @ 119, 2 @ 179)
    spotify_schedule = [
        (date(2026, 7, 12), 11900, "SPOTIFY*1029"),
        (date(2026, 8, 12), 11900, "UPI/SPOTIFY*8841"),
        (date(2026, 9, 12), 11900, "SPOTIFY.COM*5520"),
        (date(2026, 10, 12), 11900, "AUTOPAY SPOTIFY*6190"),
        (date(2026, 11, 12), 17900, "SPOTIFY #4412"),
        (date(2026, 12, 12), 17900, "SPOTIFY.COM*9031"),
    ]
    for tx_date, paise, messy in spotify_schedule:
        rows.append(TxRow(tx_date, "Spotify", messy, paise, "Credit Card"))

    # 3. Unknown app sharp jump: ZyloSync App Rs 99 -> Rs 299 (suspicious)
    zylosync_schedule = [
        (date(2026, 7, 18), 9900, "ZYLOSYNC APP*3104"),
        (date(2026, 8, 18), 9900, "UPI-ZYLOSYNC APP*7821"),
        (date(2026, 9, 17), 9900, "ZYLOSYNC APP.COM*4490"),
        (date(2026, 10, 18), 9900, "AUTOPAY ZYLOSYNC APP 1182"),
        (date(2026, 11, 18), 29900, "ZYLOSYNC APP #6603"),
        (date(2026, 12, 18), 29900, "POS ZYLOSYNC APP*9241"),
    ]
    for tx_date, paise, messy in zylosync_schedule:
        rows.append(TxRow(tx_date, "ZyloSync App", messy, paise, "Debit Card"))

    # 4. Free-trial trap: FocusCraft Pro Rs 2 initial, Rs 499 seven days later
    rows.append(
        TxRow(date(2026, 12, 4), "FocusCraft Pro", "FOCUSCRAFT PRO*1102", 200, "UPI AutoPay")
    )
    rows.append(
        TxRow(date(2026, 12, 11), "FocusCraft Pro", "UPI/FOCUSCRAFT PRO*8874", 49900, "UPI AutoPay")
    )

    # 5. Varying electricity bill (essential)
    electricity_schedule = [
        (date(2026, 7, 10), 142000, "BBPS BESCOM ELECTRICITY*401"),
        (date(2026, 8, 11), 168500, "UPI-BESCOM ELECTRICITY 992"),
        (date(2026, 9, 10), 194000, "BESCOM ELECTRICITY*118"),
        (date(2026, 10, 10), 153000, "BBPS BESCOM ELECTRICITY 604"),
        (date(2026, 11, 10), 131000, "UPI/BESCOM ELECTRICITY*775"),
        (date(2026, 12, 10), 149500, "BESCOM ELECTRICITY #209"),
    ]
    for tx_date, paise, messy in electricity_schedule:
        rows.append(TxRow(tx_date, "BESCOM Electricity", messy, paise, "UPI"))

    # 6. Fixed rent (essential)
    rent_schedule = [
        (date(2026, 7, 1), 1200000, "NEFT HOUSE RENT 7001"),
        (date(2026, 8, 1), 1200000, "UPI/HOUSE RENT*8002"),
        (date(2026, 9, 1), 1200000, "NEFT HOUSE RENT 9003"),
        (date(2026, 10, 1), 1200000, "UPI-HOUSE RENT*1004"),
        (date(2026, 11, 1), 1200000, "NEFT HOUSE RENT 1105"),
        (date(2026, 12, 1), 1200000, "UPI/HOUSE RENT*1206"),
    ]
    for tx_date, paise, messy in rent_schedule:
        rows.append(TxRow(tx_date, "House Rent", messy, paise, "NetBanking"))

    # 7. Broadband (essential)
    broadband_schedule = [
        (date(2026, 7, 8), 79900, "AIRTEL BROADBAND*7712"),
        (date(2026, 8, 8), 79900, "BBPS AIRTEL BROADBAND 441"),
        (date(2026, 9, 8), 79900, "UPI-AIRTEL BROADBAND*209"),
        (date(2026, 10, 8), 79900, "AIRTEL BROADBAND #512"),
        (date(2026, 11, 8), 79900, "BBPS AIRTEL BROADBAND*834"),
        (date(2026, 12, 8), 79900, "UPI/AIRTEL BROADBAND 918"),
    ]
    for tx_date, paise, messy in broadband_schedule:
        rows.append(TxRow(tx_date, "Airtel Broadband", messy, paise, "UPI AutoPay"))

    # 8. Random one-off noise (frequent food/shopping/rides, irregular gaps & varying amounts)
    total_days = (END_DATE - START_DATE).days
    noise_specs = [
        ("Swiggy", 18, 16500, 84500, ("UPI", "Credit Card"), ("UPI/", "UPI-", "POS ", "")),
        ("Zomato", 14, 19000, 76000, ("UPI", "Debit Card"), ("UPI/", "UPI-", "")),
        ("Amazon", 10, 24900, 349900, ("Credit Card", "UPI"), ("UPI/", "POS ", "")),
        ("Blinkit", 12, 12000, 68000, ("UPI",), ("UPI/", "UPI-", "")),
        ("Uber", 10, 9500, 48000, ("UPI", "Credit Card"), ("UPI/", "POS ", "")),
    ]
    messy_samples: dict[str, list[str]] = {}
    for merchant, count, min_paise, max_paise, pay_types, prefixes in noise_specs:
        # Pick distinct irregular days across the 6-month window
        day_offsets = sorted(rng.sample(range(0, total_days + 1), count))
        messy_samples[merchant] = []
        for offset in day_offsets:
            tx_date = START_DATE + timedelta(days=offset)
            # Round to whole rupees in integer paise for realistic synthetic amounts
            rupees = rng.randint(min_paise // 100, max_paise // 100)
            paise = rupees * 100
            pay_type = rng.choice(pay_types)
            messy = make_messy_name(
                rng,
                merchant,
                prefixes=prefixes,
                domains=("", ".COM") if merchant in ("Amazon", "Uber", "Zomato") else ("",),
            )
            messy_samples[merchant].append(messy)
            rows.append(TxRow(tx_date, merchant, messy, paise, pay_type))

    # 9. Single-charge one-off merchants (too little history -> not_enough_data)
    single_charges = [
        (date(2026, 8, 22), "Decathlon", "POS DECATHLON*8812", 189900, "Credit Card"),
        (date(2026, 9, 14), "Apollo Pharmacy", "UPI-APOLLO PHARMACY*3301", 46500, "UPI"),
        (date(2026, 10, 27), "BookMyShow", "BOOKMYSHOW.COM*19204", 64000, "UPI"),
        (date(2026, 11, 29), "Croma", "POS CROMA*5501", 429900, "Credit Card"),
    ]
    for tx_date, clean, messy, paise, pay_type in single_charges:
        rows.append(TxRow(tx_date, clean, messy, paise, pay_type))

    # Sort chronologically (tie-break by clean merchant and amount)
    rows.sort(key=lambda r: (r.tx_date, r.clean_merchant, r.amount_paise))

    answer_key = {
        "metadata": {
            "synthetic": True,
            "seed": seed,
            "date_range": {
                "start": START_DATE.isoformat(),
                "end": END_DATE.isoformat(),
            },
            "row_count": len(rows),
            "datasets": [
                "data/sample/transactions_clean.csv",
                "data/sample/transactions_messy.csv",
            ],
        },
        "merchants": {
            "netflix": {
                "clean_name": "Netflix",
                "expected_label": "subscription",
                "notes": "Steady monthly subscription: Rs 149 x 6 months.",
                "messy_examples": netflix_messy[:3],
            },
            "spotify": {
                "clean_name": "Spotify",
                "expected_label": "price_hike",
                "notes": "Recurring subscription price hike: Rs 119 (4 months) -> Rs 179 (2 months).",
                "messy_examples": [m for _, _, m in spotify_schedule[:3]],
            },
            "zylosync app": {
                "clean_name": "ZyloSync App",
                "expected_label": "suspicious",
                "notes": "Sharp unexplained jump from unknown app: Rs 99 (4 months) -> Rs 299 (2 months).",
                "messy_examples": [m for _, _, m in zylosync_schedule[:3]],
            },
            "focuscraft pro": {
                "clean_name": "FocusCraft Pro",
                "expected_label": "trial_trap",
                "notes": "Free-trial trap: Rs 2 initial charge followed 7 days later by Rs 499.",
                "messy_examples": ["FOCUSCRAFT PRO*1102", "UPI/FOCUSCRAFT PRO*8874"],
            },
            "bescom electricity": {
                "clean_name": "BESCOM Electricity",
                "expected_label": "essential",
                "notes": "Essential utility: monthly electricity bill with varying amounts (Rs 1310-1940).",
                "messy_examples": [m for _, _, m in electricity_schedule[:3]],
            },
            "house rent": {
                "clean_name": "House Rent",
                "expected_label": "essential",
                "notes": "Essential bill: fixed monthly rent of Rs 12000 x 6 months.",
                "messy_examples": [m for _, _, m in rent_schedule[:3]],
            },
            "airtel broadband": {
                "clean_name": "Airtel Broadband",
                "expected_label": "essential",
                "notes": "Essential utility: fixed monthly broadband bill of Rs 799 x 6 months.",
                "messy_examples": [m for _, _, m in broadband_schedule[:3]],
            },
            "swiggy": {
                "clean_name": "Swiggy",
                "expected_label": "not_subscription",
                "notes": "Frequent food orders (18x) with irregular gaps and varying amounts.",
                "messy_examples": messy_samples["Swiggy"][:3],
            },
            "zomato": {
                "clean_name": "Zomato",
                "expected_label": "not_subscription",
                "notes": "Frequent food orders (14x) with irregular gaps and varying amounts.",
                "messy_examples": messy_samples["Zomato"][:3],
            },
            "amazon": {
                "clean_name": "Amazon",
                "expected_label": "not_subscription",
                "notes": "Irregular shopping orders (10x) with varying amounts.",
                "messy_examples": messy_samples["Amazon"][:3],
            },
            "blinkit": {
                "clean_name": "Blinkit",
                "expected_label": "not_subscription",
                "notes": "Irregular grocery orders (12x) with varying amounts.",
                "messy_examples": messy_samples["Blinkit"][:3],
            },
            "uber": {
                "clean_name": "Uber",
                "expected_label": "not_subscription",
                "notes": "Irregular rides (10x) with varying amounts.",
                "messy_examples": messy_samples["Uber"][:3],
            },
            "decathlon": {
                "clean_name": "Decathlon",
                "expected_label": "not_enough_data",
                "notes": "Single one-off purchase (1 charge only).",
                "messy_examples": ["POS DECATHLON*8812"],
            },
            "apollo pharmacy": {
                "clean_name": "Apollo Pharmacy",
                "expected_label": "not_enough_data",
                "notes": "Single one-off purchase (1 charge only).",
                "messy_examples": ["UPI-APOLLO PHARMACY*3301"],
            },
            "bookmyshow": {
                "clean_name": "BookMyShow",
                "expected_label": "not_enough_data",
                "notes": "Single one-off purchase (1 charge only).",
                "messy_examples": ["BOOKMYSHOW.COM*19204"],
            },
            "croma": {
                "clean_name": "Croma",
                "expected_label": "not_enough_data",
                "notes": "Single one-off purchase (1 charge only).",
                "messy_examples": ["POS CROMA*5501"],
            },
        },
    }

    return rows, answer_key


def write_csv(path: Path, rows: list[TxRow], *, messy: bool) -> None:
    """Write transactions to CSV with columns date,merchant,amount,payment_type."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_COLUMNS)
        for r in rows:
            merchant = r.messy_merchant if messy else r.clean_merchant
            writer.writerow([
                r.tx_date.isoformat(),
                merchant,
                format_paise(r.amount_paise),
                r.payment_type,
            ])


def main() -> None:
    rows, answer_key = build_dataset(seed=SEED)
    write_csv(CLEAN_CSV_PATH, rows, messy=False)
    write_csv(MESSY_CSV_PATH, rows, messy=True)

    ANSWER_KEY_DIR.mkdir(parents=True, exist_ok=True)
    with ANSWER_KEY_PATH.open("w", encoding="utf-8") as fh:
        json.dump(answer_key, fh, indent=2)
        fh.write("\n")

    print(f"Wrote {len(rows)} rows to {CLEAN_CSV_PATH.relative_to(ROOT_DIR)}")
    print(f"Wrote {len(rows)} rows to {MESSY_CSV_PATH.relative_to(ROOT_DIR)}")
    print(
        f"Wrote {len(answer_key['merchants'])} expected merchant labels to "
        f"{ANSWER_KEY_PATH.relative_to(ROOT_DIR)}"
    )


if __name__ == "__main__":
    main()
