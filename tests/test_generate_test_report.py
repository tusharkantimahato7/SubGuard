"""Fast, isolated unit and acceptance tests for scripts/generate_test_report.py."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from scripts import generate_test_report as gtr


def _make_sample_junit_xml(*, wrapped: bool = True, include_failures: bool = False) -> str:
    """Build a compact synthetic JUnit XML string with parametrized & rule cases."""
    failure_case = (
        '    <testcase classname="tests.test_engine_price_hike" name="test_hike_threshold[edge]" time="0.020">'
        '<failure message="mismatch">AssertionError: expected price_hike</failure></testcase>'
        if include_failures
        else '    <testcase classname="tests.test_engine_price_hike" name="test_hike_threshold[edge]" time="0.020"/>'
    )
    error_case = (
        '    <testcase classname="tests.test_evaluate" name="test_evaluate_cli_smoke" time="0.015">'
        '<error message="boom">RuntimeError: boom</error></testcase>'
        if include_failures
        else '    <testcase classname="tests.test_evaluate" name="test_evaluate_cli_smoke" time="0.015"/>'
    )
    cases = "\n".join(
        [
            '    <testcase classname="tests.test_engine_essentials" name="test_keyword_match[rent]" time="0.010"/>',
            '    <testcase classname="tests.test_engine_essentials" name="test_keyword_match[broadband]" time="0.010"/>',
            '    <testcase classname="tests.test_engine_essentials" name="test_keyword_match[insurance]" time="0.010"/>',
            '    <testcase classname="tests.test_engine_normalize" name="test_normalize_clean_name" time="0.005"/>',
            '    <testcase classname="tests.test_engine_pipeline" name="test_seven_canonical_labels[sub]" time="0.030"/>',
            '    <testcase classname="tests.test_engine_pipeline" name="test_seven_canonical_labels[trap]" time="0.030"/>',
            failure_case,
            '    <testcase classname="tests.test_engine_recurrence" name="test_monthly_cadence" time="0.012"/>',
            '    <testcase classname="tests.test_engine_trial_trap" name="test_focuscraft_trial_trap" time="0.011"/>',
            error_case,
            '    <testcase classname="tests.test_generate_test_report" name="test_report_smoke" time="0.008"/>',
        ]
    )
    failures_attr = "1" if include_failures else "0"
    errors_attr = "1" if include_failures else "0"
    suite = (
        f'<testsuite name="pytest" errors="{errors_attr}" failures="{failures_attr}" '
        f'skipped="0" tests="11" time="1.250">\n{cases}\n  </testsuite>'
    )
    if wrapped:
        return f'<?xml version="1.0" encoding="utf-8"?>\n<testsuites name="pytest tests">\n  {suite}\n</testsuites>\n'
    return f'<?xml version="1.0" encoding="utf-8"?>\n{suite}\n'


def _make_sample_evaluate_stdout() -> str:
    """Build synthetic scripts/evaluate.py stdout covering Hits, Misses, False Flags, (none), and '|' in Reason."""
    return "\n".join(
        [
            "=" * 80,
            "Dataset: transactions_clean.csv",
            "CSV Path: data/sample/transactions_clean.csv",
            "Merchants: 4 | Hits: 4/4 (100.0%) | Misses: 0 | False Flags: 0",
            "=" * 80,
            "",
            "Hits (4):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "Netflix  | subscription | subscription | 2026-10-05 | Steady monthly cadence | verified ₹149.00",
            "Bescom   | essential    | essential    | 2026-10-10 | Utility keyword matched — excluded from traps",
            "Swiggy   | not_subscription | not_subscription | - | Irregular food orders",
            "OneOff   | not_enough_data | not_enough_data | - | Only 1 charge observed",
            "",
            "Misses (0):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "(none)   | -        | -   | -                  | -",
            "",
            "False Flags (0):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "(none)   | -        | -   | -                  | -",
            "",
            "Raw Output (transactions_clean.csv):",
            '{"summary": {"merchant_count": 4}}',
            "",
            "=" * 80,
            "Dataset: transactions_messy.csv",
            "CSV Path: data/sample/transactions_messy.csv",
            "Merchants: 5 | Hits: 2/5 (40.0%) | Misses: 1 | False Flags: 2",
            "=" * 80,
            "",
            "Hits (2):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "Netflix  | subscription | subscription | 2026-10-05 | Steady monthly charge",
            "Bescom   | essential    | essential    | 2026-10-10 | Essential electricity bill",
            "",
            "Misses (1):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "Spotify  | price_hike | not_subscription | - | Irregular dates | gap check failed",
            "",
            "False Flags (2):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "Swiggy   | not_subscription | subscription | 2026-10-06 | Monthly coincidence",
            "Mystery  | <missing>        | suspicious   | -          | Unexpected extra row",
            "",
            "Raw Output (transactions_messy.csv):",
            '{"summary": {"merchant_count": 5}}',
            "",
        ]
    )


@pytest.mark.parametrize("wrapped", [True, False])
def test_parse_junit_xml_supports_testsuites_and_standalone_testsuite(wrapped: bool) -> None:
    xml_str = _make_sample_junit_xml(wrapped=wrapped, include_failures=False)
    parsed = gtr.parse_junit_xml(xml_str)

    assert parsed["total"] == 11
    assert parsed["passed"] == 11
    assert parsed["failed"] == 0
    assert parsed["skipped"] == 0
    assert parsed["pass_rate_pct"] == pytest.approx(100.0)
    assert parsed["runtime_sec"] == pytest.approx(1.25)
    assert len(parsed["testcases"]) == 11


def test_parse_junit_xml_counts_failures_errors_skipped_and_empty_suite(tmp_path: Path) -> None:
    xml_str = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="s1" time="0.50">
    <testcase classname="tests.test_engine_essentials" name="test_pass" time="0.10"/>
    <testcase classname="tests.test_engine_price_hike" name="test_fail[a]" time="0.10"><failure>bad</failure></testcase>
    <testcase classname="tests.test_engine_price_hike" name="test_fail[b]" time="0.10"><error>err</error></testcase>
    <testcase classname="tests.test_engine_recurrence" name="test_skip" time="0.05"><skipped>later</skipped></testcase>
  </testsuite>
  <testsuite name="s2" time="0.25">
    <testcase classname="tests" name="tests.test_engine_pipeline" time="0.20"/>
  </testsuite>
</testsuites>
"""
    xml_file = tmp_path / "junit.xml"
    xml_file.write_text(xml_str, encoding="utf-8")

    parsed = gtr.parse_junit_xml(xml_file)
    assert parsed["total"] == 5
    assert parsed["passed"] == 2
    assert parsed["failed"] == 2
    assert parsed["skipped"] == 1
    assert parsed["pass_rate_pct"] == pytest.approx(40.0)
    assert parsed["runtime_sec"] == pytest.approx(0.75)
    assert parsed["testcases"][-1]["module"] == "test_engine_pipeline"

    empty = gtr.parse_junit_xml('<testsuite name="empty" time="0.0"/>')
    assert empty["total"] == 0
    assert empty["pass_rate_pct"] == 0.0


def test_collapse_parametrized_cases_and_status_line_in_rendered_report() -> None:
    eval_data = gtr.parse_evaluate_output(_make_sample_evaluate_stdout())

    passing_junit = gtr.parse_junit_xml(_make_sample_junit_xml(wrapped=True, include_failures=False))
    passing_md = gtr.render_report(
        passing_junit,
        eval_data,
        "11 passed in 1.25s",
        _make_sample_evaluate_stdout(),
        generated_at="2026-12-31 12:00:00",
        git_commit="abc1234",
        python_version="3.14.3",
    )
    assert "- **Status: ALL PASSING**" in passing_md
    assert "`test_keyword_match (3 cases)`" in passing_md
    assert "`test_seven_canonical_labels (2 cases)`" in passing_md
    assert "`test_normalize_clean_name`" in passing_md

    failing_junit = gtr.parse_junit_xml(_make_sample_junit_xml(wrapped=True, include_failures=True))
    failing_md = gtr.render_report(
        failing_junit,
        eval_data,
        "2 failed, 9 passed in 1.25s",
        _make_sample_evaluate_stdout(),
        generated_at="2026-12-31 12:00:00",
        git_commit="abc1234",
        python_version="3.14.3",
    )
    assert "- **Status: 2 FAILING**" in failing_md
    assert "`test_hike_threshold (1 cases) [1 failed]`" in failing_md


def test_parse_evaluate_output_handles_pipes_placeholders_and_rate_math() -> None:
    parsed = gtr.parse_evaluate_output(_make_sample_evaluate_stdout())

    clean = parsed["transactions_clean.csv"]
    assert clean["hits"] == 4
    assert clean["misses"] == 0
    assert clean["false_flags"] == 0
    assert clean["expected_merchants"] == 4
    assert clean["non_flag_merchants"] == 3
    assert clean["hit_rate_pct"] == pytest.approx(100.0)
    assert clean["miss_rate_pct"] == pytest.approx(0.0)
    assert clean["false_flag_rate_pct"] == pytest.approx(0.0)

    netflix_clean = next(r for r in clean["rows"] if r["merchant"] == "Netflix")
    assert netflix_clean["reason"] == "Steady monthly cadence | verified ₹149.00"

    messy = parsed["transactions_messy.csv"]
    assert messy["hits"] == 2
    assert messy["misses"] == 1
    assert messy["false_flags"] == 2
    # 4 rows have expected != "<missing>" (Netflix, Bescom, Spotify, Swiggy); Mystery is <missing>
    assert messy["expected_merchants"] == 4
    # non_flag_merchants includes BENIGN_LABELS (Bescom, Swiggy) + "<missing>" (Mystery) = 3
    assert messy["non_flag_merchants"] == 3
    assert f"{messy['hit_rate_pct']:.1f}%" == "50.0%"
    assert f"{messy['miss_rate_pct']:.1f}%" == "25.0%"
    assert f"{messy['false_flag_rate_pct']:.1f}%" == "66.7%"

    spotify_messy = next(r for r in messy["rows"] if r["merchant"] == "Spotify")
    assert spotify_messy["reason"] == "Irregular dates | gap check failed"


def test_parse_evaluate_output_zero_division_guards() -> None:
    only_missing_stdout = "\n".join(
        [
            "Dataset: empty_expected.csv",
            "Hits (0):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "(none)   | -        | -   | -                  | -",
            "Misses (0):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "(none)   | -        | -   | -                  | -",
            "False Flags (0):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "(none)   | -        | -   | -                  | -",
            "",
        ]
    )
    parsed = gtr.parse_evaluate_output(only_missing_stdout)
    entry = parsed["empty_expected.csv"]
    assert entry["expected_merchants"] == 0
    assert entry["non_flag_merchants"] == 0
    assert entry["hit_rate_pct"] == 0.0
    assert entry["miss_rate_pct"] == 0.0
    assert entry["false_flag_rate_pct"] == 0.0

    # Also test non_flag_merchants == 0 when only FLAG_LABELS are present
    flag_only_stdout = "\n".join(
        [
            "Dataset: flag_only.csv",
            "Hits (1):",
            "Merchant | Expected | Got | Next Expected Date | Reason",
            "---------+----------+-----+--------------------+-------",
            "Netflix  | subscription | subscription | 2026-10-05 | Steady",
            "",
        ]
    )
    flag_entry = gtr.parse_evaluate_output(flag_only_stdout)["flag_only.csv"]
    assert flag_entry["expected_merchants"] == 1
    assert flag_entry["non_flag_merchants"] == 0
    assert flag_entry["hit_rate_pct"] == pytest.approx(100.0)
    assert flag_entry["false_flag_rate_pct"] == 0.0


def _install_mock_subprocess(
    monkeypatch: pytest.MonkeyPatch,
    *,
    pytest_returncode: int = 0,
    write_xml: bool = True,
    xml_content: str = "",
    pytest_stdout: str = "11 passed in 1.25s\n",
    eval_returncode: int = 0,
    eval_stdout: str = "",
    git_hash: str = "deadbee",
) -> list[list[str]]:
    """Monkeypatch subprocess.run so generate_report/main never invokes real pytest."""
    recorded_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        recorded_cmds.append(list(cmd))
        if "-m" in cmd and "pytest" in cmd:
            if write_xml:
                xml_arg = next(a for a in cmd if a.startswith("--junitxml="))
                xml_path = Path(xml_arg.split("=", 1)[1])
                xml_path.write_text(xml_content, encoding="utf-8")
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=pytest_returncode,
                stdout=pytest_stdout,
                stderr="",
            )
        if any(str(a).endswith("evaluate.py") for a in cmd):
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=eval_returncode,
                stdout=eval_stdout,
                stderr="evaluate boom" if eval_returncode != 0 else "",
            )
        if cmd[:2] == ["git", "rev-parse"]:
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=f"{git_hash}\n",
                stderr="",
            )
        raise AssertionError(f"Unexpected subprocess command: {cmd!r}")

    monkeypatch.setattr(gtr.subprocess, "run", fake_run)
    return recorded_cmds


def test_end_to_end_main_passing_writes_full_utf8_report_structure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    xml_content = _make_sample_junit_xml(wrapped=True, include_failures=False)
    eval_stdout = _make_sample_evaluate_stdout()
    pytest_stdout = "tests/test_engine_essentials.py::test_keyword_match[rent] PASSED — ₹149\n11 passed in 1.25s\n"
    cmds = _install_mock_subprocess(
        monkeypatch,
        pytest_returncode=0,
        write_xml=True,
        xml_content=xml_content,
        pytest_stdout=pytest_stdout,
        eval_returncode=0,
        eval_stdout=eval_stdout,
        git_hash="a1b2c3d",
    )

    out_path = tmp_path / "TEST_REPORT.md"
    exit_code = gtr.main(["--output", str(out_path)])

    assert exit_code == 0
    assert out_path.exists()
    # Ensure mocked pytest was invoked with --junitxml in a temp dir, never recursively
    assert any("-m" in c and "pytest" in c for c in cmds)

    report = out_path.read_text(encoding="utf-8")
    top_lines = report.splitlines()[:5]
    assert top_lines[0] == "# SubGuard Test Report"
    assert top_lines[1].startswith("- **Date:** ")
    assert top_lines[2] == "- **Git Commit:** a1b2c3d"
    assert top_lines[3].startswith("- **Python:** ")

    # All five section headings A-E
    for heading in (
        "## A. SUMMARY",
        "## B. TESTS BY RULE",
        "## C. EVALUATION ON SAMPLE DATA",
        "## D. HOW TO READ THIS",
        "## E. RAW OUTPUT",
    ):
        assert heading in report

    assert "- **Status: ALL PASSING**" in report

    # Section B table columns, rule rows, TOTAL row, collapsed parametrized labels
    assert "Rule area | Test file | Total | Passed | Failed | Pass %" in report
    for rule_area in (
        "essentials",
        "normalize",
        "pipeline",
        "price_hike",
        "recurrence",
        "trial_trap",
        "evaluate",
        "test_report",
    ):
        assert f"\n{rule_area} | " in report
    assert "**TOTAL** | All test files | 11 | 11 | 0 | 100.0%" in report
    assert "`test_keyword_match (3 cases)`" in report
    assert "`test_seven_canonical_labels (2 cases)`" in report

    # Section C tables, formulas, and Clean vs messy comparison
    assert "### transactions_clean.csv" in report
    assert "### transactions_messy.csv" in report
    assert "Merchant | Expected | Got | Status" in report
    assert "Hit rate = hits / expected merchants" in report
    assert "Miss rate = misses / expected merchants" in report
    assert "False-flag rate = false flags / merchants that should NOT be flagged" in report
    assert "**Clean vs messy:**" in report

    # Section D exactly 5 non-empty lines directly under heading
    sec_d = report.split("## D. HOW TO READ THIS\n", 1)[1].split("\n## E. RAW OUTPUT", 1)[0]
    sec_d_lines = [line for line in sec_d.splitlines() if line.strip()]
    assert len(sec_d_lines) == 5

    # Section E fenced code blocks + Back to top links
    sec_e = report.split("## E. RAW OUTPUT", 1)[1]
    assert sec_e.count("```text") == 2
    assert sec_e.count("[Back to top](#subguard-test-report)") == 2
    assert pytest_stdout.strip() in sec_e
    assert "Steady monthly cadence | verified ₹149.00" in sec_e


def test_end_to_end_main_failing_pytest_with_valid_xml_still_writes_report_and_exits_0(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    xml_content = _make_sample_junit_xml(wrapped=True, include_failures=True)
    eval_stdout = _make_sample_evaluate_stdout()
    _install_mock_subprocess(
        monkeypatch,
        pytest_returncode=1,
        write_xml=True,
        xml_content=xml_content,
        pytest_stdout="2 failed, 9 passed in 1.25s\n",
        eval_returncode=0,
        eval_stdout=eval_stdout,
    )

    out_path = tmp_path / "TEST_REPORT.md"
    exit_code = gtr.main(["--output", str(out_path)])

    assert exit_code == 0
    assert out_path.exists()
    report = out_path.read_text(encoding="utf-8")
    assert "- **Status: 2 FAILING**" in report
    assert "**TOTAL** | All test files | 11 | 9 | 2 | 81.8%" in report


def test_end_to_end_main_missing_xml_exits_nonzero(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _install_mock_subprocess(
        monkeypatch,
        pytest_returncode=2,
        write_xml=False,
        pytest_stdout="INTERNALERROR> collection crashed\n",
    )

    out_path = tmp_path / "TEST_REPORT.md"
    exit_code = gtr.main(["--output", str(out_path)])

    assert exit_code != 0
    assert not out_path.exists()


def test_end_to_end_main_failing_evaluate_exits_nonzero(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _install_mock_subprocess(
        monkeypatch,
        pytest_returncode=0,
        write_xml=True,
        xml_content=_make_sample_junit_xml(wrapped=True, include_failures=False),
        eval_returncode=1,
        eval_stdout="",
    )

    out_path = tmp_path / "TEST_REPORT.md"
    exit_code = gtr.main(["--output", str(out_path)])

    assert exit_code != 0
    assert not out_path.exists()
