"""Generate docs/TEST_REPORT.md from pytest JUnit XML and scripts/evaluate.py output.

Runs `.venv` pytest with `--junitxml` inside a temporary directory and runs
`scripts/evaluate.py`, parses both outputs without scraping pytest text counts,
computes all counts and 1-decimal-place percentages in code, and writes
`docs/TEST_REPORT.md` as UTF-8.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_PATH = ROOT_DIR / "docs" / "TEST_REPORT.md"

FLAG_LABELS = frozenset({"subscription", "price_hike", "trial_trap", "suspicious"})
BENIGN_LABELS = frozenset({"essential", "not_subscription", "not_enough_data"})

CORE_RULE_SPECS: tuple[tuple[str, str, str], ...] = (
    ("essentials", "test_engine_essentials", "tests/test_engine_essentials.py"),
    ("normalize", "test_engine_normalize", "tests/test_engine_normalize.py"),
    ("pipeline", "test_engine_pipeline", "tests/test_engine_pipeline.py"),
    ("price_hike", "test_engine_price_hike", "tests/test_engine_price_hike.py"),
    ("recurrence", "test_engine_recurrence", "tests/test_engine_recurrence.py"),
    ("trial_trap", "test_engine_trial_trap", "tests/test_engine_trial_trap.py"),
    ("evaluate", "test_evaluate", "tests/test_evaluate.py"),
)

EXTRA_MODULE_RULE_NAMES: dict[str, str] = {
    "test_generate_test_report": "test_report",
}

TOPIC_RULES: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "essentials": (
        ("Keyword matching & whitelist", ("keyword", "non_essentials_and_word_boundary", "whitelist")),
        ("Bill variance tolerance", ("variation", "increase", "jump")),
        ("Configuration & input validation", ("non_essential_evaluate", "reads_keywords", "rejects_float")),
    ),
    "normalize": (
        ("Name cleaning & normalization", ("normalize_clean", "normalize_messy")),
        ("Transaction grouping & parity", ("sample_csv_matches", "group_transactions_sorts")),
        ("Engine boundaries & validation", ("rejects_float", "never_imports_flask")),
    ),
    "pipeline": (
        ("Sample dataset & answer-key parity", ("canonical_constants", "analyze_clean_and_messy")),
        ("Label classification & precedence", ("seven_canonical", "essential_with_")),
        ("Whitelist & configuration overrides", ("whitelist", "config_overrides")),
        ("Suspicious jump detection", ("unknown_merchant", "known_merchant_sharp_jump")),
        ("CSV validation & parsing", ("csv", "parse_rupees", "parse_strict_iso_date")),
        ("Adversarial inputs & engine boundaries", ("adversarial", "normalizing_to_empty", "no_flask")),
        ("Insufficient history & edge cases", ("two_charge", "empty_transactions", "omitting_merchant", "tie_breaking")),
    ),
    "price_hike": (
        ("Hike detection & exact percentage", ("spotify_price_hike", "unknown_app_sharp_jump")),
        ("Threshold & floor boundaries", ("minimum_three", "threshold", "paise_floor")),
        ("Non-hike patterns", ("steady_subscription", "price_drop", "irregular_merchant")),
        ("Insufficient history & validation", ("too_little_history", "reads_threshold", "rejects_float")),
    ),
    "recurrence": (
        ("Cadence detection (weekly / monthly / yearly)", ("monthly_", "weekly_", "yearly_")),
        ("Amount tolerance & sample parity", ("small_amount_drift", "sample_csv_netflix")),
        ("Irregular & non-subscription filtering", ("swiggy_style", "irregular_gaps", "wildly_varying")),
        ("Insufficient history & validation", ("too_little_history", "reads_min_occurrences", "rejects_float")),
    ),
    "trial_trap": (
        ("Trial conversion detection", ("focuscraft_trial_trap", "post_trial_renewal")),
        ("Trial window & amount boundaries", ("window_boundaries", "large_first_charge", "small_second_charge", "reversed_amounts")),
        ("New-merchant & history guards", ("existing_merchant", "long_history")),
        ("Insufficient history & validation", ("single_charge", "reads_cap", "rejects_float")),
    ),
    "evaluate": (
        ("Dataset evaluation & categorization", ("evaluate_dataset",)),
        ("CLI output & strict exit code", ("evaluate_cli",)),
    ),
    "test_report": (
        ("JUnit XML & topic collapsing", ("junit", "xml", "collapse", "topic")),
        ("Evaluation stdout parsing & rate math", ("evaluate", "rate", "parse_eval")),
        ("End-to-end report generation & layout", ("report", "generate", "sections", "end_to_end")),
    ),
}

_DATASET_RE = re.compile(r"^Dataset:\s*(.+?)\s*$")
_BUCKET_HEADERS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^Hits\s*\(\d+\):\s*$"), "Hit"),
    (re.compile(r"^Misses\s*\(\d+\):\s*$"), "Miss"),
    (re.compile(r"^False Flags\s*\(\d+\):\s*$"), "False Flag"),
)
_SEPARATOR_RE = re.compile(r"^-+(?:\+-+)+$")


def _utf8_env() -> dict[str, str]:
    """Return a subprocess environment dict enforcing UTF-8 I/O."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def _extract_module_name(classname: str, name: str) -> str:
    """Extract the pytest module name from a JUnit <testcase> element."""
    clean_class = classname.strip()
    clean_name = name.strip()
    if clean_class.startswith("tests."):
        parts = clean_class.split(".", 2)
        if len(parts) >= 2 and parts[1]:
            return parts[1]
    if clean_class == "tests" or not clean_class:
        if clean_name.startswith("tests."):
            parts = clean_name.split(".", 2)
            if len(parts) >= 2 and parts[1]:
                return parts[1]
        return clean_name or "unknown"
    return clean_class.split(".", 1)[0]


def parse_junit_xml(xml_source: str | Path) -> dict[str, Any]:
    """Parse JUnit XML (file path or XML string) into summary & testcase dicts."""
    if isinstance(xml_source, Path):
        xml_text = xml_source.read_text(encoding="utf-8")
    else:
        xml_text = xml_source

    if not xml_text.strip():
        raise ValueError("JUnit XML content is empty.")

    root = ET.fromstring(xml_text)
    suites = [root] if root.tag == "testsuite" else root.findall(".//testsuite")
    if not suites and root.tag != "testsuites":
        raise ValueError(f"Unexpected JUnit XML root tag: {root.tag!r}")

    runtime_sec = 0.0
    for suite in suites:
        raw_time = suite.attrib.get("time", "0")
        try:
            runtime_sec += float(raw_time)
        except (TypeError, ValueError):
            pass

    testcases: list[dict[str, str]] = []
    for tc in root.findall(".//testcase"):
        classname = tc.attrib.get("classname", "")
        name = tc.attrib.get("name", "")
        module = _extract_module_name(classname, name)

        if tc.find("failure") is not None or tc.find("error") is not None:
            status = "failed"
        elif tc.find("skipped") is not None:
            status = "skipped"
        else:
            status = "passed"

        testcases.append(
            {
                "module": module,
                "classname": classname,
                "name": name,
                "status": status,
            }
        )

    total = len(testcases)
    passed = sum(1 for tc in testcases if tc["status"] == "passed")
    failed = sum(1 for tc in testcases if tc["status"] == "failed")
    skipped = sum(1 for tc in testcases if tc["status"] == "skipped")
    pass_rate_pct = (passed / total * 100.0) if total > 0 else 0.0

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "pass_rate_pct": pass_rate_pct,
        "runtime_sec": runtime_sec,
        "testcases": testcases,
    }


def _compute_dataset_metrics(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Compute Hit, Miss, and False-flag counts and rates for one dataset."""
    hits = sum(1 for row in rows if row["status"] == "Hit")
    misses = sum(1 for row in rows if row["status"] == "Miss")
    false_flags = sum(1 for row in rows if row["status"] == "False Flag")

    expected_merchants = sum(1 for row in rows if row["expected"] != "<missing>")
    non_flag_merchants = sum(
        1
        for row in rows
        if row["expected"] in BENIGN_LABELS or row["expected"] == "<missing>"
    )

    hit_rate_pct = (hits / expected_merchants * 100.0) if expected_merchants > 0 else 0.0
    miss_rate_pct = (misses / expected_merchants * 100.0) if expected_merchants > 0 else 0.0
    false_flag_rate_pct = (
        (false_flags / non_flag_merchants * 100.0) if non_flag_merchants > 0 else 0.0
    )

    return {
        "hits": hits,
        "misses": misses,
        "false_flags": false_flags,
        "expected_merchants": expected_merchants,
        "non_flag_merchants": non_flag_merchants,
        "hit_rate_pct": hit_rate_pct,
        "miss_rate_pct": miss_rate_pct,
        "false_flag_rate_pct": false_flag_rate_pct,
    }


def parse_evaluate_output(stdout: str) -> dict[str, dict[str, Any]]:
    """Parse scripts/evaluate.py stdout tables into per-dataset rows and rates."""
    datasets: dict[str, dict[str, Any]] = {}
    current_dataset: str | None = None
    current_bucket: str | None = None

    for line in stdout.splitlines():
        stripped = line.strip()

        dataset_match = _DATASET_RE.match(stripped)
        if dataset_match:
            current_dataset = dataset_match.group(1)
            datasets.setdefault(current_dataset, {"dataset_name": current_dataset, "rows": []})
            current_bucket = None
            continue

        if current_dataset is None:
            continue

        matched_bucket: str | None = None
        for pattern, bucket_label in _BUCKET_HEADERS:
            if pattern.match(stripped):
                matched_bucket = bucket_label
                break
        if matched_bucket is not None:
            current_bucket = matched_bucket
            continue

        if current_bucket is None:
            continue

        if not stripped or stripped.startswith("Raw Output (") or stripped.startswith("===="):
            current_bucket = None
            continue

        if stripped.startswith("Merchant") and "|" in stripped:
            continue

        if _SEPARATOR_RE.match(stripped):
            continue

        if "|" not in line:
            continue

        parts = [cell.strip() for cell in line.split("|", 4)]
        if len(parts) != 5:
            continue

        merchant, expected, predicted, next_expected_date, reason = parts
        if merchant == "(none)":
            continue

        datasets[current_dataset]["rows"].append(
            {
                "merchant": merchant,
                "expected": expected,
                "got": predicted,
                "predicted": predicted,
                "next_expected_date": next_expected_date,
                "reason": reason,
                "status": current_bucket,
            }
        )

    if not datasets:
        raise ValueError("No dataset sections found in evaluate.py stdout.")

    for entry in datasets.values():
        entry["rows"].sort(key=lambda r: r["merchant"].lower())
        entry.update(_compute_dataset_metrics(entry["rows"]))

    return datasets


def _resolve_rule_rows(testcases: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Aggregate testcases into Section B rows ordered by spec."""
    by_module: dict[str, list[dict[str, str]]] = {}
    for tc in testcases:
        by_module.setdefault(tc["module"], []).append(tc)

    rows: list[dict[str, Any]] = []
    seen_modules: set[str] = set()

    def _make_row(rule_area: str, module_name: str, file_path: str) -> dict[str, Any]:
        cases = by_module.get(module_name, [])
        total = len(cases)
        passed = sum(1 for c in cases if c["status"] == "passed")
        failed = sum(1 for c in cases if c["status"] == "failed")
        skipped = sum(1 for c in cases if c["status"] == "skipped")
        pass_pct = (passed / total * 100.0) if total > 0 else 0.0
        return {
            "rule_area": rule_area,
            "module": module_name,
            "test_file": file_path,
            "total": total,
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "pass_pct": pass_pct,
            "testcases": cases,
        }

    for rule_area, module_name, file_path in CORE_RULE_SPECS:
        seen_modules.add(module_name)
        rows.append(_make_row(rule_area, module_name, file_path))

    extra_modules = sorted(m for m in by_module if m not in seen_modules)
    for module_name in extra_modules:
        rule_area = EXTRA_MODULE_RULE_NAMES.get(
            module_name,
            module_name[5:] if module_name.startswith("test_") else module_name,
        )
        file_path = f"tests/{module_name}.py" if module_name.startswith("test_") else module_name
        rows.append(_make_row(rule_area, module_name, file_path))

    return rows


def _collapse_test_cases(testcases: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Collapse parametrized `name[param]` testcases into `name (N cases)` entries."""
    grouped: OrderedDict[tuple[str, bool], dict[str, Any]] = OrderedDict()

    for tc in testcases:
        raw_name = tc["name"]
        if "[" in raw_name and raw_name.endswith("]"):
            base_name = raw_name.split("[", 1)[0]
            is_param = True
        else:
            base_name = raw_name
            is_param = False

        key = (base_name, is_param)
        if key not in grouped:
            grouped[key] = {
                "base_name": base_name,
                "is_parametrized": is_param,
                "count": 0,
                "failed": 0,
                "skipped": 0,
            }
        grouped[key]["count"] += 1
        if tc["status"] == "failed":
            grouped[key]["failed"] += 1
        elif tc["status"] == "skipped":
            grouped[key]["skipped"] += 1

    collapsed: list[dict[str, Any]] = []
    for entry in grouped.values():
        base_name = entry["base_name"]
        count = entry["count"]
        failed = entry["failed"]
        skipped = entry["skipped"]

        if entry["is_parametrized"]:
            label = f"{base_name} ({count} cases)"
        else:
            label = base_name

        notes: list[str] = []
        if failed > 0:
            notes.append(f"{failed} failed")
        if skipped > 0:
            notes.append(f"{skipped} skipped")
        if notes:
            label = f"{label} [{', '.join(notes)}]"

        collapsed.append({"base_name": base_name, "label": label, **entry})

    return collapsed


def _assign_topic(rule_area: str, base_name: str) -> str:
    """Map a test function's base name to a human-readable topic bucket."""
    lower = base_name.lower()
    for topic, patterns in TOPIC_RULES.get(rule_area, ()):
        if any(pat in lower for pat in patterns):
            return topic
    return "General"


def _group_tests_by_topic(
    rule_area: str, testcases: list[dict[str, str]]
) -> list[tuple[str, list[str]]]:
    """Group collapsed test labels into ordered topic buckets for a rule area."""
    collapsed = _collapse_test_cases(testcases)
    buckets: OrderedDict[str, list[str]] = OrderedDict()

    # Preserve declared topic order before adding any fallback bucket.
    for topic, _ in TOPIC_RULES.get(rule_area, ()):
        buckets[topic] = []

    for item in collapsed:
        topic = _assign_topic(rule_area, item["base_name"])
        buckets.setdefault(topic, []).append(item["label"])

    return [(topic, labels) for topic, labels in buckets.items() if labels]


def _get_git_commit(root_dir: Path) -> str:
    """Return short git commit hash or 'unknown' if unavailable."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(root_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def _pick_dataset(
    eval_results: dict[str, dict[str, Any]], preferred: str, fallback_index: int
) -> tuple[str, dict[str, Any]]:
    """Select preferred dataset key or fall back deterministically by insertion order."""
    if preferred in eval_results:
        return preferred, eval_results[preferred]
    keys = list(eval_results.keys())
    if fallback_index < len(keys):
        key = keys[fallback_index]
        return key, eval_results[key]
    empty = {
        "dataset_name": preferred,
        "rows": [],
        **_compute_dataset_metrics([]),
    }
    return preferred, empty


def render_report(
    junit_data: dict[str, Any],
    eval_results: dict[str, dict[str, Any]],
    pytest_raw_output: str,
    evaluate_raw_output: str,
    *,
    generated_at: str | None = None,
    git_commit: str = "unknown",
    python_version: str | None = None,
) -> str:
    """Render the complete docs/TEST_REPORT.md Markdown document."""
    timestamp = generated_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    py_ver = python_version or platform.python_version()

    total = junit_data["total"]
    passed = junit_data["passed"]
    failed = junit_data["failed"]
    skipped = junit_data["skipped"]
    pass_rate_pct = junit_data["pass_rate_pct"]
    runtime_sec = junit_data["runtime_sec"]

    clean_name, clean_eval = _pick_dataset(eval_results, "transactions_clean.csv", 0)
    messy_name, messy_eval = _pick_dataset(eval_results, "transactions_messy.csv", 1)

    status_line = "Status: ALL PASSING" if failed == 0 else f"Status: {failed} FAILING"

    lines: list[str] = [
        "# SubGuard Test Report",
        f"- **Date:** {timestamp}",
        f"- **Git Commit:** {git_commit}",
        f"- **Python:** {py_ver}",
        "",
        "## A. SUMMARY",
        (
            f"- **Overall:** {total} tests | {passed} passed | {failed} failed | "
            f"{skipped} skipped | {pass_rate_pct:.1f}% pass rate | {runtime_sec:.2f}s runtime"
        ),
        (
            f"- **Evaluate:** Clean CSV (`{clean_name}`) hit rate "
            f"{clean_eval['hits']}/{clean_eval['expected_merchants']} "
            f"({clean_eval['hit_rate_pct']:.1f}%), {clean_eval['misses']} misses, "
            f"{clean_eval['false_flags']} false flags; Messy CSV (`{messy_name}`) hit rate "
            f"{messy_eval['hits']}/{messy_eval['expected_merchants']} "
            f"({messy_eval['hit_rate_pct']:.1f}%), {messy_eval['misses']} misses, "
            f"{messy_eval['false_flags']} false flags"
        ),
        f"- **{status_line}**",
        "",
        "## B. TESTS BY RULE",
        "",
        "Rule area | Test file | Total | Passed | Failed | Pass %",
        "--- | --- | ---: | ---: | ---: | ---:",
    ]

    rule_rows = _resolve_rule_rows(junit_data["testcases"])
    for row in rule_rows:
        lines.append(
            f"{row['rule_area']} | `{row['test_file']}` | "
            f"{row['total']} | {row['passed']} | {row['failed']} | {row['pass_pct']:.1f}%"
        )

    lines.append(
        f"**TOTAL** | All test files | {total} | {passed} | {failed} | {pass_rate_pct:.1f}%"
    )
    if skipped > 0:
        lines.append(f"\n*Note: {skipped} skipped test(s) included in Total.*")

    lines.append("")
    for row in rule_rows:
        if not row["testcases"]:
            continue
        lines.append(f"### {row['rule_area']} (`{row['test_file']}`)")
        for topic, labels in _group_tests_by_topic(row["rule_area"], row["testcases"]):
            joined = ", ".join(f"`{lbl}`" for lbl in labels)
            lines.append(f"- **{topic}:** {joined}")
        lines.append("")

    lines.extend(["## C. EVALUATION ON SAMPLE DATA", ""])

    for ds_name, ds in ((clean_name, clean_eval), (messy_name, messy_eval)):
        lines.extend(
            [
                f"### {ds_name}",
                "",
                "Merchant | Expected | Got | Status",
                "--- | --- | --- | ---",
            ]
        )
        if ds["rows"]:
            for r in ds["rows"]:
                lines.append(
                    f"{r['merchant']} | `{r['expected']}` | `{r['got']}` | {r['status']}"
                )
        else:
            lines.append("(none) | - | - | -")

        lines.extend(
            [
                "",
                (
                    f"- `Hit rate = hits / expected merchants`: "
                    f"{ds['hits']} / {ds['expected_merchants']} = {ds['hit_rate_pct']:.1f}%"
                ),
                (
                    f"- `Miss rate = misses / expected merchants`: "
                    f"{ds['misses']} / {ds['expected_merchants']} = {ds['miss_rate_pct']:.1f}%"
                ),
                (
                    f"- `False-flag rate = false flags / merchants that should NOT be flagged`: "
                    f"{ds['false_flags']} / {ds['non_flag_merchants']} = {ds['false_flag_rate_pct']:.1f}%"
                ),
                "",
            ]
        )

    diff_pp = abs(clean_eval["hit_rate_pct"] - messy_eval["hit_rate_pct"])
    if (
        clean_eval["hits"] == messy_eval["hits"]
        and clean_eval["misses"] == messy_eval["misses"]
        and clean_eval["false_flags"] == messy_eval["false_flags"]
        and clean_eval["expected_merchants"] == messy_eval["expected_merchants"]
    ):
        comparison_note = "identical results across clean and messy inputs"
    else:
        comparison_note = f"{diff_pp:.1f} percentage point hit-rate difference"

    lines.extend(
        [
            (
                f"**Clean vs messy:** Clean (`{clean_name}`) "
                f"{clean_eval['hit_rate_pct']:.1f}% hit rate "
                f"({clean_eval['misses']} misses, {clean_eval['false_flags']} false flags) "
                f"vs Messy (`{messy_name}`) {messy_eval['hit_rate_pct']:.1f}% hit rate "
                f"({messy_eval['misses']} misses, {messy_eval['false_flags']} false flags) "
                f"— {comparison_note}."
            ),
            "",
            "## D. HOW TO READ THIS",
            "1. A 100% test pass rate means the code behaves as the automated test suite currently expects.",
            "2. The evaluation percentages come from synthetic CSV datasets with planted cases.",
            "3. Those evaluation scores show how the rule logic behaves on known scenarios, NOT real-world accuracy — do not quote them as real accuracy anywhere.",
            "4. Misses show expected patterns the engine failed to classify correctly, while false flags show benign or one-off merchants wrongly flagged as subscriptions or traps.",
            "5. When a test fails, check the failing rule area in Section B and the full traceback in Section E, fix the code or outdated test expectation, and re-run pytest and this report generator.",
            "",
            "## E. RAW OUTPUT (appendix)",
            "",
            "### Full pytest -v Output",
            "```text",
            pytest_raw_output.rstrip("\r\n"),
            "```",
            "[Back to top](#subguard-test-report)",
            "",
            "### Full evaluate.py Output",
            "```text",
            evaluate_raw_output.rstrip("\r\n"),
            "```",
            "[Back to top](#subguard-test-report)",
            "",
        ]
    )

    return "\n".join(lines)


def generate_report(
    root_dir: Path | str = ROOT_DIR,
    output_path: Path | str | None = None,
) -> tuple[Path, dict[str, Any], dict[str, dict[str, Any]]]:
    """Execute pytest + evaluate.py, parse results, and write docs/TEST_REPORT.md."""
    resolved_root = Path(root_dir).resolve()
    resolved_output = (
        Path(output_path)
        if output_path is not None
        else resolved_root / "docs" / "TEST_REPORT.md"
    )
    env = _utf8_env()

    with tempfile.TemporaryDirectory() as tmp_dir:
        xml_path = Path(tmp_dir) / "pytest_report.xml"
        pytest_proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-v", f"--junitxml={xml_path}"],
            cwd=str(resolved_root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )

        pytest_raw = pytest_proc.stdout
        if pytest_proc.stderr:
            pytest_raw = (
                f"{pytest_raw.rstrip()}\n\n[stderr]\n{pytest_proc.stderr}"
                if pytest_raw
                else pytest_proc.stderr
            )

        if not xml_path.exists():
            raise RuntimeError(
                f"pytest did not produce JUnit XML (exit code {pytest_proc.returncode}).\n"
                f"{pytest_raw}"
            )

        junit_data = parse_junit_xml(xml_path)

    eval_proc = subprocess.run(
        [sys.executable, str(resolved_root / "scripts" / "evaluate.py")],
        cwd=str(resolved_root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )
    if eval_proc.returncode != 0:
        raise RuntimeError(
            f"evaluate.py failed with exit code {eval_proc.returncode}:\n"
            f"{eval_proc.stderr or eval_proc.stdout}"
        )

    eval_raw = eval_proc.stdout
    eval_results = parse_evaluate_output(eval_raw)

    report_text = render_report(
        junit_data=junit_data,
        eval_results=eval_results,
        pytest_raw_output=pytest_raw,
        evaluate_raw_output=eval_raw,
        git_commit=_get_git_commit(resolved_root),
        python_version=platform.python_version(),
    )

    resolved_output.parent.mkdir(parents=True, exist_ok=True)
    resolved_output.write_text(report_text, encoding="utf-8")
    return resolved_output, junit_data, eval_results


def build_arg_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for scripts/generate_test_report.py."""
    parser = argparse.ArgumentParser(
        description="Run pytest and scripts/evaluate.py and write docs/TEST_REPORT.md."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Output Markdown path (default: {DEFAULT_OUTPUT_PATH})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for generating docs/TEST_REPORT.md."""
    args = build_arg_parser().parse_args(argv)
    try:
        out_path, junit_data, _ = generate_report(
            root_dir=ROOT_DIR,
            output_path=args.output,
        )
    except (RuntimeError, ValueError, ET.ParseError, OSError, subprocess.SubprocessError) as exc:
        print(f"Report generation failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"Generated {out_path} "
        f"({junit_data['passed']}/{junit_data['total']} passed, "
        f"{junit_data['pass_rate_pct']:.1f}%)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
