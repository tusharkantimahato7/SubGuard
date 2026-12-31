"""Black-box acceptance and unit tests for scripts/evaluate.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from scripts.evaluate import evaluate_dataset

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = ROOT_DIR / "data" / "sample" / "transactions_clean.csv"
MESSY_CSV = ROOT_DIR / "data" / "sample" / "transactions_messy.csv"
ANSWER_KEY = ROOT_DIR / "data" / "answer_key" / "expected_labels.json"
EVALUATE_SCRIPT = ROOT_DIR / "scripts" / "evaluate.py"


def test_evaluate_dataset_clean_and_messy_achieve_16_of_16_hits() -> None:
    for csv_path, dataset_name in (
        (CLEAN_CSV, "transactions_clean.csv"),
        (MESSY_CSV, "transactions_messy.csv"),
    ):
        result = evaluate_dataset(
            csv_path,
            ANSWER_KEY,
            dataset_name=dataset_name,
        )
        assert result["dataset_name"] == dataset_name
        assert result["total_merchants"] == 16
        assert len(result["hits"]) == 16
        assert result["misses"] == []
        assert result["false_flags"] == []
        assert result["accuracy_pct"] == 100.0
        assert "raw_output" in result
        assert result["raw_output"]["summary"]["transaction_count"] == 106
        assert result["raw_output"]["summary"]["merchant_count"] == 16


def test_evaluate_dataset_categorizes_hits_misses_and_false_flags(tmp_path: Path) -> None:
    # Build a synthetic CSV whose engine predictions cover:
    # - netflix -> subscription (Hit: expected subscription)
    # - swiggy -> subscription (False Flag: expected not_subscription, predicted FLAG_LABEL)
    # - decathlon -> price_hike (False Flag: expected not_enough_data, predicted FLAG_LABEL)
    # - spotify -> not_subscription (Miss: expected price_hike, predicted BENIGN_LABEL)
    # - focuscraft pro -> subscription (Miss: expected trial_trap, predicted wrong FLAG_LABEL)
    # - zylosync app -> omitted from CSV (Miss: expected suspicious, predicted <missing>)
    # - unexpected merchant -> subscription (False Flag: expected <missing>, predicted FLAG_LABEL)
    synthetic_csv = tmp_path / "synthetic.csv"
    synthetic_csv.write_text(
        "\n".join(
            [
                "date,merchant,amount,payment_type",
                # Netflix: steady monthly -> subscription (Hit)
                "2026-07-05,Netflix,149.00,UPI",
                "2026-08-05,Netflix,149.00,UPI",
                "2026-09-05,Netflix,149.00,UPI",
                # Swiggy: regular monthly steady -> subscription (False Flag vs not_subscription)
                "2026-07-06,Swiggy,250.00,UPI",
                "2026-08-06,Swiggy,250.00,UPI",
                "2026-09-06,Swiggy,250.00,UPI",
                # Decathlon: regular price hike -> price_hike (False Flag vs not_enough_data)
                "2026-07-07,Decathlon,100.00,CARD",
                "2026-08-07,Decathlon,100.00,CARD",
                "2026-09-07,Decathlon,180.00,CARD",
                # Spotify: irregular dates -> not_subscription (Miss vs price_hike)
                "2026-07-01,Spotify,119.00,UPI",
                "2026-07-03,Spotify,119.00,UPI",
                "2026-08-20,Spotify,179.00,UPI",
                # FocusCraft Pro: regular monthly -> subscription (Miss vs trial_trap)
                "2026-07-08,FocusCraft Pro,499.00,UPI",
                "2026-08-08,FocusCraft Pro,499.00,UPI",
                "2026-09-08,FocusCraft Pro,499.00,UPI",
                # Unknown Extra App: regular monthly -> subscription (False Flag vs <missing>)
                "2026-07-09,Unknown Extra App,99.00,UPI",
                "2026-08-09,Unknown Extra App,99.00,UPI",
                "2026-09-09,Unknown Extra App,99.00,UPI",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    synthetic_answer_key = {
        "merchants": {
            "netflix": {"clean_name": "Netflix", "expected_label": "subscription"},
            "swiggy": {"clean_name": "Swiggy", "expected_label": "not_subscription"},
            "decathlon": {"clean_name": "Decathlon", "expected_label": "not_enough_data"},
            "spotify": {"clean_name": "Spotify", "expected_label": "price_hike"},
            "focuscraft pro": {"clean_name": "FocusCraft Pro", "expected_label": "trial_trap"},
            "zylosync app": {"clean_name": "ZyloSync App", "expected_label": "suspicious"},
        }
    }
    key_path = tmp_path / "expected.json"
    key_path.write_text(json.dumps(synthetic_answer_key), encoding="utf-8")

    result = evaluate_dataset(
        synthetic_csv,
        key_path,
        dataset_name="synthetic.csv",
    )

    hit_keys = {r["merchant_key"] for r in result["hits"]}
    miss_keys = {r["merchant_key"] for r in result["misses"]}
    false_flag_keys = {r["merchant_key"] for r in result["false_flags"]}

    assert hit_keys == {"netflix"}
    assert miss_keys == {"spotify", "focuscraft pro", "zylosync app"}
    assert false_flag_keys == {"swiggy", "decathlon", "unknown extra app"}
    assert result["total_merchants"] == 7


def test_evaluate_cli_subprocess_outputs_separate_tables_and_raw_output() -> None:
    proc = subprocess.run(
        [sys.executable, str(EVALUATE_SCRIPT), "--strict"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"stderr:\n{proc.stderr}\nstdout:\n{proc.stdout}"
    stdout = proc.stdout

    assert "Dataset: transactions_clean.csv" in stdout
    assert "Dataset: transactions_messy.csv" in stdout
    assert "Hits: 16/16 (100.0%)" in stdout
    assert stdout.count("Hits (16):") == 2
    assert stdout.count("Misses (0):") == 2
    assert stdout.count("False Flags (0):") == 2
    assert "Raw Output (transactions_clean.csv):" in stdout
    assert "Raw Output (transactions_messy.csv):" in stdout


def test_evaluate_cli_strict_exits_nonzero_on_mismatch(tmp_path: Path) -> None:
    one_csv = tmp_path / "one.csv"
    one_csv.write_text(
        "\n".join(
            [
                "date,merchant,amount,payment_type",
                "2026-07-05,Netflix,149.00,UPI",
                "2026-08-05,Netflix,149.00,UPI",
                "2026-09-05,Netflix,149.00,UPI",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    bad_key = tmp_path / "bad_key.json"
    bad_key.write_text(
        json.dumps(
            {
                "merchants": {
                    "netflix": {"clean_name": "Netflix", "expected_label": "not_subscription"}
                }
            }
        ),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(EVALUATE_SCRIPT),
            "--clean-csv",
            str(one_csv),
            "--messy-csv",
            str(one_csv),
            "--answer-key",
            str(bad_key),
            "--strict",
        ],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 1
    assert "False Flags (1):" in proc.stdout
