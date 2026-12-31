# SubGuard Validation Report

## 1. At a glance

- **Automated test suite:** `175` total tests | `175` passed | `0` failed | `100.0%` pass rate | `1.69s` runtime
- **Clean sample CSV (`data/sample/transactions_clean.csv`):** `16/16` hits (`100.0%` hit rate) | `0` misses | `0` false flags (`0/12`, `0.0%` false-flag rate)
- **Messy sample CSV (`data/sample/transactions_messy.csv`):** `16/16` hits (`100.0%` hit rate) | `0` misses | `0` false flags (`0/12`, `0.0%` false-flag rate)
- **Volume evaluated (per CSV):** `106` transactions across `16` merchants
- **Label counts (identical on clean and messy CSVs):** `essential`: `3` | `trial_trap`: `1` | `suspicious`: `1` | `price_hike`: `1` | `subscription`: `1` | `not_enough_data`: `4` | `not_subscription`: `5`

> All evaluation data is synthetic with planted cases. These percentages show how the logic behaves on known cases, not real-world accuracy.

## 2. What the system checks

SubGuard scans an uploaded transaction CSV (`date`, `merchant`, `amount`, `payment_type`) using plain rules and simple statistics.

- **Regular schedule detection:** Spots merchants that bill on a steady weekly, monthly, or yearly rhythm with consistent amounts (at least `3` charges) and estimates the next expected charge date.
- **Price changes:** Flags recurring subscriptions when the latest charge rises meaningfully above the earlier median (above `15%` and at least `Rs 10.00`). Sharp unexplained jumps from unknown merchants (above `150%` and at least `Rs 100.00`) are labeled `suspicious` rather than called fraud.
- **Free-trial traps:** Flags new merchants that take a tiny first charge (up to `Rs 50.00`) followed `3` to `14` days later by a much larger charge (at least `5x` the first charge and at least `Rs 100.00`).
- **Essential payments are protected:** Rent, electricity, broadband, insurance, EMIs, and user-whitelisted bills always stay labeled `essential`. Normal utility bill swings up to `40%` are not flagged as traps.
- **Messy merchant names are cleaned:** Strips bank and UPI prefixes (`UPI/`, `POS`, `AUTOPAY`, `BBPS`, `NEFT`, etc.), domain endings (`.com`, `.in`), and trailing reference numbers so variants of the same merchant group together.
- **Clear warnings and strict CSV checks:** Validates headers, ISO dates (`YYYY-MM-DD`), and positive decimal amounts before running rules, and returns a plain-English reason for every label.

SubGuard only warns based on uploaded CSV files. **It does not block or cancel payments, and it does not connect to banks or UPI accounts.**

## 3. Tests by rule area

Area | Test file | Tests | Passed | Pass %
--- | --- | ---: | ---: | ---:
`essentials` | `tests/test_engine_essentials.py` | 22 | 22 | 100.0%
`normalize` | `tests/test_engine_normalize.py` | 28 | 28 | 100.0%
`pipeline` | `tests/test_engine_pipeline.py` | 67 | 67 | 100.0%
`price_hike` | `tests/test_engine_price_hike.py` | 14 | 14 | 100.0%
`recurrence` | `tests/test_engine_recurrence.py` | 13 | 13 | 100.0%
`trial_trap` | `tests/test_engine_trial_trap.py` | 17 | 17 | 100.0%
`evaluate` | `tests/test_evaluate.py` | 4 | 4 | 100.0%
`test_report` | `tests/test_generate_test_report.py` | 10 | 10 | 100.0%
**Total** | **All test files** | **175** | **175** | **100.0%**

- **`essentials` (`tests/test_engine_essentials.py`):** Protects household bills and user-whitelisted merchants from trap flags while tolerating normal bill variance and avoiding partial-word false matches.
  Tests: `test_config_essential_keywords_match (8 cases)`, `test_non_essentials_and_word_boundary_protection (7 cases)`, `test_user_whitelist_matches_custom_merchant_even_with_messy_name`, `test_sample_csv_essentials_not_flagged_for_small_variation`, `test_small_amount_increase_on_essential_not_flagged`, `test_large_amount_jump_on_essential_keeps_essential_label_with_note`, `test_non_essential_evaluate_returns_false`, `test_reads_keywords_from_config`, `test_evaluate_essential_rejects_float_amounts`.
- **`normalize` (`tests/test_engine_normalize.py`):** Protects merchant grouping so noisy bank/UPI strings merge into the same merchant key as clean names, and enforces engine import and integer-money boundaries.
  Tests: `test_normalize_clean_names (6 cases)`, `test_normalize_messy_names (18 cases)`, `test_messy_sample_csv_matches_clean_and_answer_key`, `test_group_transactions_sorts_and_merges_messy_variants`, `test_group_transactions_rejects_float_amounts`, `test_engine_never_imports_flask_or_database`.
- **`pipeline` (`tests/test_engine_pipeline.py`):** Protects end-to-end label priority (`essential` before `trial_trap`, `suspicious`, `price_hike`, and `recurrence`), strict CSV input validation, and rejection of malformed dates, amounts, and forbidden imports.
  Tests: `test_canonical_constants_match_spec`, `test_analyze_clean_and_messy_csv_match_all_expected_labels`, `test_all_seven_canonical_labels (7 cases)`, `test_essential_with_large_jump_stays_essential_not_price_hike_or_suspicious`, `test_essential_with_few_charges_stays_essential (2 cases)`, `test_essential_with_trial_like_jump_stays_essential`, `test_unknown_merchant_sharp_jump_on_irregular_dates_is_not_subscription`, `test_unknown_merchant_sharp_jump_on_regular_dates_is_suspicious_without_fraud_wording`, `test_known_merchant_sharp_jump_is_price_hike_not_suspicious`, `test_unknown_merchant_at_exact_suspicious_pct_or_below_paise_floor_falls_back_to_price_hike`, `test_two_charge_non_trial_non_essential_is_not_enough_data`, `test_user_whitelist_and_existing_merchants_forwarding`, `test_empty_transactions_handling`, `test_config_overrides_respected_for_suspicious_and_recurrence`, `test_load_transactions_csv_clean_and_messy_row_schema`, `test_validate_and_load_csv_text_allows_extra_columns_and_header_only`, `test_csv_header_and_row_structure_errors (10 cases)`, `test_csv_rejects_invalid_dates (6 cases)`, `test_csv_rejects_invalid_amounts (8 cases)`, `test_csv_rejects_empty_merchant`, `test_load_transactions_csv_handles_bom_and_rejects_non_utf8_and_missing`, `test_parse_rupees_to_paise_rejects_non_str (4 cases)`, `test_parse_strict_iso_date_rejects_non_str (4 cases)`, `test_adversarial_datetime_and_compact_date_rejected_by_pipeline_and_classify`, `test_adversarial_non_int_amounts_rejected (2 cases)`, `test_merchant_normalizing_to_empty_skipped_cleanly_in_run_pipeline`, `test_classify_merchant_accepts_tx_dicts_omitting_merchant_key`, `test_deterministic_display_name_tie_breaking`, `test_pipeline_module_has_no_flask_or_db_imports`, `test_parse_rupees_and_csv_reject_extreme_exponent_with_value_or_csv_error`, `test_parse_rupees_to_paise_preserves_exact_precision_beyond_28_digits`, `test_validate_and_load_csv_text_handles_leading_utf8_bom`.
- **`price_hike` (`tests/test_engine_price_hike.py`):** Protects exact percentage calculations, threshold and minimum-rupee boundaries, and ensures steady charges, price drops, and irregular spending are not flagged as hikes.
  Tests: `test_spotify_price_hike_flagged_with_exact_pct`, `test_unknown_app_sharp_jump_flagged_with_exact_pct`, `test_minimum_three_charges_price_hike`, `test_exactly_at_threshold_is_not_flagged`, `test_just_above_threshold_is_flagged`, `test_small_absolute_rupee_increase_below_paise_floor_not_flagged`, `test_steady_subscription_not_flagged`, `test_price_drop_not_flagged`, `test_irregular_merchant_jump_not_flagged_as_price_hike`, `test_too_little_history_returns_not_enough_data (3 cases)`, `test_reads_threshold_from_config`, `test_price_hike_rejects_float_amounts`.
- **`recurrence` (`tests/test_engine_recurrence.py`):** Protects weekly, monthly, and yearly cadence detection while keeping frequent but irregular merchants (such as food delivery) out of subscription alerts.
  Tests: `test_monthly_regular_subscription_flagged`, `test_weekly_regular_subscription_flagged`, `test_yearly_regular_subscription_flagged`, `test_small_amount_drift_within_tolerance_still_flagged`, `test_swiggy_style_frequent_irregular_merchant_not_flagged`, `test_same_amount_with_irregular_gaps_not_flagged`, `test_regular_gaps_with_wildly_varying_amounts_not_flagged_as_steady_recurrence`, `test_too_little_history_returns_not_enough_data (3 cases)`, `test_reads_min_occurrences_from_config`, `test_sample_csv_netflix_flagged_and_irregular_noise_not_flagged`, `test_detect_recurrence_rejects_float_amounts`.
- **`trial_trap` (`tests/test_engine_trial_trap.py`):** Protects early detection of tiny-trial-to-large-charge conversions while respecting the `3`-to-`14`-day window, amount caps, and existing-merchant exclusions.
  Tests: `test_focuscraft_trial_trap_flagged_in_clean_and_messy_csv`, `test_trial_trap_with_one_post_trial_renewal_still_flagged`, `test_trial_window_boundaries (7 cases)`, `test_large_first_charge_not_flagged`, `test_small_second_charge_not_flagged`, `test_reversed_amounts_not_flagged`, `test_existing_merchant_not_flagged_as_new_trial_trap`, `test_long_history_merchant_not_flagged_as_new_trial_trap`, `test_single_charge_returns_not_enough_data`, `test_reads_cap_from_config`, `test_trial_trap_rejects_float_amounts`.
- **`evaluate` (`tests/test_evaluate.py`):** Protects the sample-dataset evaluation script so hits, misses, false flags, and strict non-zero exit behavior are reported accurately.
  Tests: `test_evaluate_dataset_clean_and_messy_achieve_16_of_16_hits`, `test_evaluate_dataset_categorizes_hits_misses_and_false_flags`, `test_evaluate_cli_subprocess_outputs_separate_tables_and_raw_output`, `test_evaluate_cli_strict_exits_nonzero_on_mismatch`.
- **`test_report` (`tests/test_generate_test_report.py`):** Protects automated test-report parsing, rate math, zero-division guards, and report generation output.
  Tests: `test_parse_junit_xml_supports_testsuites_and_standalone_testsuite (2 cases)`, `test_parse_junit_xml_counts_failures_errors_skipped_and_empty_suite`, `test_collapse_parametrized_cases_and_status_line_in_rendered_report`, `test_parse_evaluate_output_handles_pipes_placeholders_and_rate_math`, `test_parse_evaluate_output_zero_division_guards`, `test_end_to_end_main_passing_writes_full_utf8_report_structure`, `test_end_to_end_main_failing_pytest_with_valid_xml_still_writes_report_and_exits_0`, `test_end_to_end_main_missing_xml_exits_nonzero`, `test_end_to_end_main_failing_evaluate_exits_nonzero`.

## 4. Evaluation on sample data

### Clean dataset (`data/sample/transactions_clean.csv`)

Merchant | Expected | Got | Status | Reason
--- | --- | --- | --- | ---
Airtel Broadband | `essential` | `essential` | Hit | Matched keyword `broadband`; protected from trap flags.
Amazon | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 489.00-3460.00`) across `10` charges.
Apollo Pharmacy | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
BESCOM Electricity | `essential` | `essential` | Hit | Matched keyword `electricity`; `-2.29%` change is within `40%` tolerance.
Blinkit | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 129.00-553.00`) across `12` charges.
BookMyShow | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
Croma | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
Decathlon | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
FocusCraft Pro | `trial_trap` | `trial_trap` | Hit | New merchant: `Rs 2.00` followed `7` days later by `Rs 499.00`.
House Rent | `essential` | `essential` | Hit | Matched keyword `rent`; protected from trap flags.
Netflix | `subscription` | `subscription` | Hit | `6` monthly charges about every `31` days for `~Rs 149.00`.
Spotify | `price_hike` | `price_hike` | Hit | Latest `Rs 179.00` is `50.42%` (`+Rs 60.00`) above earlier median `Rs 119.00`.
Swiggy | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 258.00-798.00`) across `18` charges.
Uber | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 109.00-457.00`) across `10` charges.
Zomato | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 190.00-716.00`) across `14` charges.
ZyloSync App | `suspicious` | `suspicious` | Hit | Unknown merchant: latest `Rs 299.00` is `202.02%` (`+Rs 200.00`) above earlier median `Rs 99.00`.

### Messy dataset (`data/sample/transactions_messy.csv`)

Merchant | Expected | Got | Status | Reason
--- | --- | --- | --- | ---
AIRTEL BROADBAND #512 | `essential` | `essential` | Hit | Matched keyword `broadband`; protected from trap flags.
AMAZON #2343 | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 489.00-3460.00`) across `10` charges.
UPI-APOLLO PHARMACY*3301 | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
BBPS BESCOM ELECTRICITY 604 | `essential` | `essential` | Hit | Matched keyword `electricity`; `-2.29%` change is within `40%` tolerance.
BLINKIT #9288 | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 129.00-553.00`) across `12` charges.
BOOKMYSHOW.COM*19204 | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
POS CROMA*5501 | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
POS DECATHLON*8812 | `not_enough_data` | `not_enough_data` | Hit | Only `1` charge found (needs at least `3`).
FOCUSCRAFT PRO*1102 | `trial_trap` | `trial_trap` | Hit | New merchant: `Rs 2.00` followed `7` days later by `Rs 499.00`.
NEFT HOUSE RENT 1105 | `essential` | `essential` | Hit | Matched keyword `rent`; protected from trap flags.
AUTOPAY NETFLIX*7712 | `subscription` | `subscription` | Hit | `6` monthly charges about every `31` days for `~Rs 149.00`.
AUTOPAY SPOTIFY*6190 | `price_hike` | `price_hike` | Hit | Latest `Rs 179.00` is `50.42%` (`+Rs 60.00`) above earlier median `Rs 119.00`.
POS SWIGGY #7065 | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 258.00-798.00`) across `18` charges.
POS UBER*4652 | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 109.00-457.00`) across `10` charges.
UPI-ZOMATO #2832 | `not_subscription` | `not_subscription` | Hit | Irregular gaps and varying amounts (`Rs 190.00-716.00`) across `14` charges.
AUTOPAY ZYLOSYNC APP 1182 | `suspicious` | `suspicious` | Hit | Unknown merchant: latest `Rs 299.00` is `202.02%` (`+Rs 200.00`) above earlier median `Rs 99.00`.

Formulas (both datasets produce the same scores):

- `hit rate = hits / expected merchants` = `16 / 16` = `100.0%` (`0` misses)
- `false-flag rate = false flags / merchants that should NOT be flagged` = `0 / 12` = `0.0%`

**Clean vs messy:** Name cleanup produces identical results on both files — `16/16` (`100.0%`) hit rate, `0` misses, and `0` false flags on `data/sample/transactions_clean.csv` and `data/sample/transactions_messy.csv`.

## 5. Design rules we enforce

Three architecture rules are checked across the codebase with source scans and automated tests:

- **Detection logic is separate from Flask and the database:** Scanning all `import` and `from` lines across the `7` files in `backend/engine/` returns `47` lines total — only Python standard library modules (`re`, `collections`, `datetime`, `decimal`, `typing`, plus `pathlib.Path` in `backend/engine/__init__.py` solely to locate `config/settings.yaml`), `yaml` (in `backend/engine/__init__.py`), and internal `backend.engine` modules. Searching `backend/engine/*.py` for `flask`, `sqlite3`, `sqlalchemy`, `backend.db`, or `backend.services` returns only docstring comments stating the rule — zero imports. CSV reading and validation live separately in `backend/services/csv_validation.py`, and AST tests enforce this boundary on every test run.
- **Money is stored as integer paise:** Searching `backend/engine/*.py`, `backend/services/*.py`, and `scripts/evaluate.py` for `float` returns `9` lines total — `6` `TypeError` guards rejecting float amounts (`amount_paise must be an int (never float)`) and `3` docstrings/comments stating the integer-paise rule. CSV rupee strings are parsed with `Decimal` and scaled to integer paise in `backend/services/csv_validation.py`, percentage changes use `Decimal` (`ROUND_HALF_UP`) in `backend/engine/price_hike.py`, and currency formatting uses integer `divmod(..., 100)` in `backend/engine/__init__.py`.
- **All thresholds are in a config file:** All detection settings (cycle day windows, minimum charge counts, amount tolerance, hike and suspicious thresholds, trial-trap caps and day windows, `12` known merchants, and `16` essential keywords plus variance tolerance) live in `config/settings.yaml` and are loaded via `load_settings()` (`27` `load_settings` / `settings[...]` references across `backend/engine/*.py`). Scanning numeric literals in `backend/engine/*.py` confirms remaining numbers are structural or arithmetic constants (median indexing, `* 100`, `<= 0` positive checks, regex patterns, and zero-initialized counters) rather than hardcoded business thresholds.

## 6. Edge cases we tried (honest results)

Case | What happened | Verdict
--- | --- | ---
Same merchant charged twice on one day | Raw dates are not deduplicated before gap checks, so a duplicate same-day charge creates a `0`-day gap. On a 3-month history with `1` duplicate (`4` charges, gaps `[0, 31, 31]`, `2/3 = 66.7% < 80%`), both `subscription` and `price_hike` drop to `not_subscription`. A duplicate `Rs 1.00` initial charge on day 1 also causes `trial_trap` to miss (`0`-day gap between the first two entries). Longer 6-month histories with `1` duplicate (`7` charges, `5/6 = 83.3%`) still pass as `subscription`. | Fix planned
Annual subscription (3 charges; 1-day leap-year drift) | All 3-charge annual probes classify accurately as `subscription` (or `price_hike` on a 3rd-year jump from `Rs 999.00` to `Rs 1499.00`, `50.05%`); 2-charge annual histories return `not_enough_data` (`min_occurrences: 3`). However, `next_expected_date` adds `median_gap_days` rather than calendar years, causing a ±`1`-day drift around leap years (`2026-05-11` after `[366, 365]` gaps and `2028-05-09` crossing leap day `2028-02-29`). | Known limitation
Skipped month / 60-day gap | A single skipped month (`60`-day gap) drops 4-charge (`2/3 = 66.7%`) and 5-charge (`3/4 = 75.0%`) monthly histories below the `80%` gap threshold, turning `subscription` and `price_hike` into `not_subscription`. Detection recovers at `6` charges (`4/5 = 80.0%`). | Known limitation
Price drop, revert after a hike, or sustained hike | A partial drop after a hike (`119 -> 119 -> 179 -> 149` and `119 -> 119 -> 119 -> 179 -> 149`) still triggers a false `price_hike` (`+25.21%` above earlier median `Rs 119.00`) even though the latest bill fell from `Rs 179.00`. Reverting to `Rs 119.00`, a clean price drop (`179 -> 179 -> 119`), or staying at a hiked price for `4` months (`119, 119, 179, 179, 179, 179`) drops the active subscription to `not_subscription` because all-time amount spread exceeds the `5%` tolerance. | Fix planned
Merchant name case and spacing | Case differences, extra spaces, tabs, and non-breaking spaces normalize and group accurately (e.g., `Netflix`, `NETFLIX`, and `  netflix  ` merge to `netflix`; `Airtel   Broadband` and `airtel broadband` merge to `airtel broadband`), and user-whitelist entries normalize the same way. Minor cosmetic quirk: when raw variants tie in count, ASCII tie-breaking can pick an uppercase or double-spaced display label without affecting classification. | Works
10,000-row file (standard timing vs large merchant list + whitelist) | A `10,000`-row CSV (`1,600` merchants, `364,034` bytes) runs in `0.7832s` end-to-end from disk (`0.0924s` CSV load; in-memory `0.0843s` parse + `0.6836s` `run_pipeline` = `0.7679s`). Passing a large existing-merchant list (`1,600` merchants) plus `3` whitelist entries slowed `run_pipeline` to `35.3602s` (`~51.7x` slower) because list entries are re-normalized per merchant (the same per-merchant loop also applies to `known_merchants` and `user_whitelist`). | Fix planned
File format (BOM, Windows CRLF, rupee symbol, commas) | UTF-8 BOM and Windows `\r\n` line endings with plain decimal amounts (`149.00`), including padded headers, load cleanly both in memory and from disk (`3` rows loaded). Amounts with a rupee symbol (`₹149.00`) or quoted thousands commas (`"1,299.00"`) are rejected by design with a clear row-numbered `CSVValidationError` (`not a valid decimal number`), and unquoted commas (`1,299.00`) fail with `malformed row column count`. Minor quirks noted: mid-file blank lines are skipped, and `Decimal` accepts `1e2` and `+149.00`. | Works

## 7. Limitations and next steps

### Current limitations

- **Synthetic data only:** All tests and evaluations use generated synthetic CSV files (`106` rows, `16` merchants, spanning `2026-07-01` to `2026-12-31`), not real bank statements.
- **CSV input only:** SubGuard reads uploaded CSV files only. It has no live bank or UPI connection and cannot block or cancel charges.
- **Hand-made merchant and keyword lists:** The `12` entries in `suspicious.known_merchants` and `16` entries in `essentials.keywords` in `config/settings.yaml` are static and hand-written. Legitimate unlisted services can be treated as unknown merchants, and unlisted essentials require manual whitelisting.
- **Skipped months and price changes are handled imperfectly:** A single skipped month (`60`-day gap) breaks detection on 4- and 5-charge monthly histories; one-off price reverts, clean price drops, and sustained multi-month hikes can drop an active subscription to `not_subscription`; and a partial drop after a hike can still fire `price_hike`.
- **Same-day duplicates, leap-year date drift, and large-list scaling:** Same-day duplicate debits create `0`-day gaps that distort regularity checks; annual `next_expected_date` can drift by ±`1` day around leap years; and large `existing_merchants` / whitelist lists cause a `35.3602s` slowdown on `10,000` rows due to repeated normalization.

### Next steps

- Deduplicate or aggregate same-day charges before computing gaps and checking trial conversions.
- Update price-hike and recurrence checks so price drops, reverts, and sustained plan changes stay classified cleanly without dropping active subscriptions or firing false hikes on a drop.
- Pre-normalize `existing_merchants`, `known_merchants`, and `user_whitelist` once per pipeline run instead of once per merchant.
- Use calendar-year arithmetic for annual `next_expected_date` estimates and add safer handling for a single skipped month on short histories.
- Connect the validated detection engine to the web UI and local storage layer while keeping `backend/engine/` free of web and database imports.

## 8. How to reproduce

Run from the repository root using the project virtual environment:

```powershell
.venv\Scripts\python.exe -m pytest -v
.venv\Scripts\python.exe scripts/evaluate.py
```

To fail with a non-zero exit code if any miss or false flag occurs on the sample datasets:

```powershell
.venv\Scripts\python.exe scripts/evaluate.py --strict
```

## 9. Appendix: sanitized raw output

Absolute local file paths in the captured outputs below have been replaced with project-relative paths.

### Full `pytest -v` output

```text
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-8.4.2, pluggy-1.7.0 -- .venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: .
collecting ... collected 175 items

tests/test_engine_essentials.py::test_config_essential_keywords_match[House Rent-rent] PASSED [  0%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[NEFT HOUSE RENT 7001-rent] PASSED [  1%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[BESCOM Electricity-electricity] PASSED [  1%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[BBPS BESCOM ELECTRICITY*401-electricity] PASSED [  2%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[Airtel Broadband-broadband] PASSED [  2%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[UPI-AIRTEL BROADBAND*209-broadband] PASSED [  3%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[LIC Term Insurance-insurance] PASSED [  4%]
tests/test_engine_essentials.py::test_config_essential_keywords_match[HDFC Home Loan EMI-emi] PASSED [  4%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[Netflix] PASSED [  5%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[Spotify] PASSED [  5%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[Spotify Premium] PASSED [  6%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[Torrent Cloud] PASSED [  6%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[ZyloSync App] PASSED [  7%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[FocusCraft Pro] PASSED [  8%]
tests/test_engine_essentials.py::test_non_essentials_and_word_boundary_protection[Swiggy] PASSED [  8%]
tests/test_engine_essentials.py::test_user_whitelist_matches_custom_merchant_even_with_messy_name PASSED [  9%]
tests/test_engine_essentials.py::test_sample_csv_essentials_not_flagged_for_small_variation PASSED [  9%]
tests/test_engine_essentials.py::test_small_amount_increase_on_essential_not_flagged PASSED [ 10%]
tests/test_engine_essentials.py::test_large_amount_jump_on_essential_keeps_essential_label_with_note PASSED [ 10%]
tests/test_engine_essentials.py::test_non_essential_evaluate_returns_false PASSED [ 11%]
tests/test_engine_essentials.py::test_reads_keywords_from_config PASSED  [ 12%]
tests/test_engine_essentials.py::test_evaluate_essential_rejects_float_amounts PASSED [ 12%]
tests/test_engine_normalize.py::test_normalize_clean_names[Netflix-netflix] PASSED [ 13%]
tests/test_engine_normalize.py::test_normalize_clean_names[Spotify-spotify] PASSED [ 13%]
tests/test_engine_normalize.py::test_normalize_clean_names[House Rent-house rent] PASSED [ 14%]
tests/test_engine_normalize.py::test_normalize_clean_names[BESCOM Electricity-bescom electricity] PASSED [ 14%]
tests/test_engine_normalize.py::test_normalize_clean_names[  Airtel   Broadband  -airtel broadband] PASSED [ 15%]
tests/test_engine_normalize.py::test_normalize_clean_names[ZyloSync App-zylosync app] PASSED [ 16%]
tests/test_engine_normalize.py::test_normalize_messy_names[NETFLIX.COM*8823-netflix] PASSED [ 16%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI-NETFLIX.COM*4190-netflix] PASSED [ 17%]
tests/test_engine_normalize.py::test_normalize_messy_names[AUTOPAY NETFLIX*7712-netflix] PASSED [ 17%]
tests/test_engine_normalize.py::test_normalize_messy_names[POS NETFLIX*5120-netflix] PASSED [ 18%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI/AUTOPAY NETFLIX.COM*9999-netflix] PASSED [ 18%]
tests/test_engine_normalize.py::test_normalize_messy_names[SPOTIFY #4412-spotify] PASSED [ 19%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI/SPOTIFY*8841-spotify] PASSED [ 20%]
tests/test_engine_normalize.py::test_normalize_messy_names[ZYLOSYNC APP.COM*4490-zylosync app] PASSED [ 20%]
tests/test_engine_normalize.py::test_normalize_messy_names[AUTOPAY ZYLOSYNC APP 1182-zylosync app] PASSED [ 21%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI/FOCUSCRAFT PRO*8874-focuscraft pro] PASSED [ 21%]
tests/test_engine_normalize.py::test_normalize_messy_names[BBPS BESCOM ELECTRICITY*401-bescom electricity] PASSED [ 22%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI-BESCOM ELECTRICITY 992-bescom electricity] PASSED [ 22%]
tests/test_engine_normalize.py::test_normalize_messy_names[NEFT HOUSE RENT 7001-house rent] PASSED [ 23%]
tests/test_engine_normalize.py::test_normalize_messy_names[BBPS AIRTEL BROADBAND 441-airtel broadband] PASSED [ 24%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI/UBER.COM*4644-uber] PASSED [ 24%]
tests/test_engine_normalize.py::test_normalize_messy_names[POS AMAZON.COM #4502-amazon] PASSED [ 25%]
tests/test_engine_normalize.py::test_normalize_messy_names[BOOKMYSHOW.COM*19204-bookmyshow] PASSED [ 25%]
tests/test_engine_normalize.py::test_normalize_messy_names[UPI-APOLLO PHARMACY*3301-apollo pharmacy] PASSED [ 26%]
tests/test_engine_normalize.py::test_messy_sample_csv_matches_clean_and_answer_key PASSED [ 26%]
tests/test_engine_normalize.py::test_group_transactions_sorts_and_merges_messy_variants PASSED [ 27%]
tests/test_engine_normalize.py::test_group_transactions_rejects_float_amounts PASSED [ 28%]
tests/test_engine_normalize.py::test_engine_never_imports_flask_or_database PASSED [ 28%]
tests/test_engine_pipeline.py::test_canonical_constants_match_spec PASSED [ 29%]
tests/test_engine_pipeline.py::test_analyze_clean_and_messy_csv_match_all_expected_labels PASSED [ 29%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[House Rent-txs0-essential-True] PASSED [ 30%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[FocusCraft Pro-txs1-trial_trap-True] PASSED [ 30%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[ZyloSync App-txs2-suspicious-True] PASSED [ 31%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[Spotify-txs3-price_hike-True] PASSED [ 32%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[Netflix-txs4-subscription-True] PASSED [ 32%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[Decathlon-txs5-not_enough_data-False] PASSED [ 33%]
tests/test_engine_pipeline.py::test_all_seven_canonical_labels[Swiggy-txs6-not_subscription-False] PASSED [ 33%]
tests/test_engine_pipeline.py::test_essential_with_large_jump_stays_essential_not_price_hike_or_suspicious PASSED [ 34%]
tests/test_engine_pipeline.py::test_essential_with_few_charges_stays_essential[1] PASSED [ 34%]
tests/test_engine_pipeline.py::test_essential_with_few_charges_stays_essential[2] PASSED [ 35%]
tests/test_engine_pipeline.py::test_essential_with_trial_like_jump_stays_essential PASSED [ 36%]
tests/test_engine_pipeline.py::test_unknown_merchant_sharp_jump_on_irregular_dates_is_not_subscription PASSED [ 36%]
tests/test_engine_pipeline.py::test_unknown_merchant_sharp_jump_on_regular_dates_is_suspicious_without_fraud_wording PASSED [ 37%]
tests/test_engine_pipeline.py::test_known_merchant_sharp_jump_is_price_hike_not_suspicious PASSED [ 37%]
tests/test_engine_pipeline.py::test_unknown_merchant_at_exact_suspicious_pct_or_below_paise_floor_falls_back_to_price_hike PASSED [ 38%]
tests/test_engine_pipeline.py::test_two_charge_non_trial_non_essential_is_not_enough_data PASSED [ 38%]
tests/test_engine_pipeline.py::test_user_whitelist_and_existing_merchants_forwarding PASSED [ 39%]
tests/test_engine_pipeline.py::test_empty_transactions_handling PASSED   [ 40%]
tests/test_engine_pipeline.py::test_config_overrides_respected_for_suspicious_and_recurrence PASSED [ 40%]
tests/test_engine_pipeline.py::test_load_transactions_csv_clean_and_messy_row_schema PASSED [ 41%]
tests/test_engine_pipeline.py::test_validate_and_load_csv_text_allows_extra_columns_and_header_only PASSED [ 41%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[-empty] PASSED [ 42%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[   \n  \n-empty] PASSED [ 42%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[merchant,amount,payment_type\nNetflix,149.00,UPI\n-date] PASSED [ 43%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,amount,payment_type\n2026-07-05,149.00,UPI\n-merchant] PASSED [ 44%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,merchant,payment_type\n2026-07-05,Netflix,UPI\n-amount] PASSED [ 44%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,merchant,amount\n2026-07-05,Netflix,149.00\n-payment_type] PASSED [ 45%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,merchant,,payment_type\n2026-07-05,Netflix,149.00,UPI\n-empty] PASSED [ 45%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,merchant,amount,payment_type,date\n2026-07-05,Netflix,149.00,UPI,x\n-duplicate] PASSED [ 46%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,merchant,amount,payment_type\n2026-07-05,Netflix,149.00\n-row 2] PASSED [ 46%]
tests/test_engine_pipeline.py::test_csv_header_and_row_structure_errors[date,merchant,amount,payment_type\n2026-07-05,Netflix,149.00,UPI,extra\n-row 2] PASSED [ 47%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_dates[2026/07/01] PASSED [ 48%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_dates[01-07-2026] PASSED [ 48%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_dates[20260701] PASSED [ 49%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_dates[2026-02-30] PASSED [ 49%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_dates[2026-7-1] PASSED [ 50%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_dates[] PASSED   [ 50%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[0] PASSED [ 51%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[0.00] PASSED [ 52%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[-50.00] PASSED [ 52%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[abc] PASSED [ 53%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[12.345] PASSED [ 53%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[NaN] PASSED [ 54%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[Infinity] PASSED [ 54%]
tests/test_engine_pipeline.py::test_csv_rejects_invalid_amounts[] PASSED [ 55%]
tests/test_engine_pipeline.py::test_csv_rejects_empty_merchant PASSED    [ 56%]
tests/test_engine_pipeline.py::test_load_transactions_csv_handles_bom_and_rejects_non_utf8_and_missing PASSED [ 56%]
tests/test_engine_pipeline.py::test_parse_rupees_to_paise_rejects_non_str[149.0] PASSED [ 57%]
tests/test_engine_pipeline.py::test_parse_rupees_to_paise_rejects_non_str[149] PASSED [ 57%]
tests/test_engine_pipeline.py::test_parse_rupees_to_paise_rejects_non_str[True] PASSED [ 58%]
tests/test_engine_pipeline.py::test_parse_rupees_to_paise_rejects_non_str[None] PASSED [ 58%]
tests/test_engine_pipeline.py::test_parse_strict_iso_date_rejects_non_str[bad_input0] PASSED [ 59%]
tests/test_engine_pipeline.py::test_parse_strict_iso_date_rejects_non_str[bad_input1] PASSED [ 60%]
tests/test_engine_pipeline.py::test_parse_strict_iso_date_rejects_non_str[None] PASSED [ 60%]
tests/test_engine_pipeline.py::test_parse_strict_iso_date_rejects_non_str[20260705] PASSED [ 61%]
tests/test_engine_pipeline.py::test_adversarial_datetime_and_compact_date_rejected_by_pipeline_and_classify PASSED [ 61%]
tests/test_engine_pipeline.py::test_adversarial_non_int_amounts_rejected[149.0] PASSED [ 62%]
tests/test_engine_pipeline.py::test_adversarial_non_int_amounts_rejected[True] PASSED [ 62%]
tests/test_engine_pipeline.py::test_merchant_normalizing_to_empty_skipped_cleanly_in_run_pipeline PASSED [ 63%]
tests/test_engine_pipeline.py::test_classify_merchant_accepts_tx_dicts_omitting_merchant_key PASSED [ 64%]
tests/test_engine_pipeline.py::test_deterministic_display_name_tie_breaking PASSED [ 64%]
tests/test_engine_pipeline.py::test_pipeline_module_has_no_flask_or_db_imports PASSED [ 65%]
tests/test_engine_pipeline.py::test_parse_rupees_and_csv_reject_extreme_exponent_with_value_or_csv_error PASSED [ 65%]
tests/test_engine_pipeline.py::test_parse_rupees_to_paise_preserves_exact_precision_beyond_28_digits PASSED [ 66%]
tests/test_engine_pipeline.py::test_validate_and_load_csv_text_handles_leading_utf8_bom PASSED [ 66%]
tests/test_engine_price_hike.py::test_spotify_price_hike_flagged_with_exact_pct PASSED [ 67%]
tests/test_engine_price_hike.py::test_unknown_app_sharp_jump_flagged_with_exact_pct PASSED [ 68%]
tests/test_engine_price_hike.py::test_minimum_three_charges_price_hike PASSED [ 68%]
tests/test_engine_price_hike.py::test_exactly_at_threshold_is_not_flagged PASSED [ 69%]
tests/test_engine_price_hike.py::test_just_above_threshold_is_flagged PASSED [ 69%]
tests/test_engine_price_hike.py::test_small_absolute_rupee_increase_below_paise_floor_not_flagged PASSED [ 70%]
tests/test_engine_price_hike.py::test_steady_subscription_not_flagged PASSED [ 70%]
tests/test_engine_price_hike.py::test_price_drop_not_flagged PASSED      [ 71%]
tests/test_engine_price_hike.py::test_irregular_merchant_jump_not_flagged_as_price_hike PASSED [ 72%]
tests/test_engine_price_hike.py::test_too_little_history_returns_not_enough_data[0] PASSED [ 72%]
tests/test_engine_price_hike.py::test_too_little_history_returns_not_enough_data[1] PASSED [ 73%]
tests/test_engine_price_hike.py::test_too_little_history_returns_not_enough_data[2] PASSED [ 73%]
tests/test_engine_price_hike.py::test_reads_threshold_from_config PASSED [ 74%]
tests/test_engine_price_hike.py::test_price_hike_rejects_float_amounts PASSED [ 74%]
tests/test_engine_recurrence.py::test_monthly_regular_subscription_flagged PASSED [ 75%]
tests/test_engine_recurrence.py::test_weekly_regular_subscription_flagged PASSED [ 76%]
tests/test_engine_recurrence.py::test_yearly_regular_subscription_flagged PASSED [ 76%]
tests/test_engine_recurrence.py::test_small_amount_drift_within_tolerance_still_flagged PASSED [ 77%]
tests/test_engine_recurrence.py::test_swiggy_style_frequent_irregular_merchant_not_flagged PASSED [ 77%]
tests/test_engine_recurrence.py::test_same_amount_with_irregular_gaps_not_flagged PASSED [ 78%]
tests/test_engine_recurrence.py::test_regular_gaps_with_wildly_varying_amounts_not_flagged_as_steady_recurrence PASSED [ 78%]
tests/test_engine_recurrence.py::test_too_little_history_returns_not_enough_data[0] PASSED [ 79%]
tests/test_engine_recurrence.py::test_too_little_history_returns_not_enough_data[1] PASSED [ 80%]
tests/test_engine_recurrence.py::test_too_little_history_returns_not_enough_data[2] PASSED [ 80%]
tests/test_engine_recurrence.py::test_reads_min_occurrences_from_config PASSED [ 81%]
tests/test_engine_recurrence.py::test_sample_csv_netflix_flagged_and_irregular_noise_not_flagged PASSED [ 81%]
tests/test_engine_recurrence.py::test_detect_recurrence_rejects_float_amounts PASSED [ 82%]
tests/test_engine_trial_trap.py::test_focuscraft_trial_trap_flagged_in_clean_and_messy_csv PASSED [ 82%]
tests/test_engine_trial_trap.py::test_trial_trap_with_one_post_trial_renewal_still_flagged PASSED [ 83%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[0-False] PASSED [ 84%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[2-False] PASSED [ 84%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[3-True] PASSED [ 85%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[7-True] PASSED [ 85%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[14-True] PASSED [ 86%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[15-False] PASSED [ 86%]
tests/test_engine_trial_trap.py::test_trial_window_boundaries[30-False] PASSED [ 87%]
tests/test_engine_trial_trap.py::test_large_first_charge_not_flagged PASSED [ 88%]
tests/test_engine_trial_trap.py::test_small_second_charge_not_flagged PASSED [ 88%]
tests/test_engine_trial_trap.py::test_reversed_amounts_not_flagged PASSED [ 89%]
tests/test_engine_trial_trap.py::test_existing_merchant_not_flagged_as_new_trial_trap PASSED [ 89%]
tests/test_engine_trial_trap.py::test_long_history_merchant_not_flagged_as_new_trial_trap PASSED [ 90%]
tests/test_engine_trial_trap.py::test_single_charge_returns_not_enough_data PASSED [ 90%]
tests/test_engine_trial_trap.py::test_reads_cap_from_config PASSED       [ 91%]
tests/test_engine_trial_trap.py::test_trial_trap_rejects_float_amounts PASSED [ 92%]
tests/test_evaluate.py::test_evaluate_dataset_clean_and_messy_achieve_16_of_16_hits PASSED [ 92%]
tests/test_evaluate.py::test_evaluate_dataset_categorizes_hits_misses_and_false_flags PASSED [ 93%]
tests/test_evaluate.py::test_evaluate_cli_subprocess_outputs_separate_tables_and_raw_output PASSED [ 93%]
tests/test_evaluate.py::test_evaluate_cli_strict_exits_nonzero_on_mismatch PASSED [ 94%]
tests/test_generate_test_report.py::test_parse_junit_xml_supports_testsuites_and_standalone_testsuite[True] PASSED [ 94%]
tests/test_generate_test_report.py::test_parse_junit_xml_supports_testsuites_and_standalone_testsuite[False] PASSED [ 95%]
tests/test_generate_test_report.py::test_parse_junit_xml_counts_failures_errors_skipped_and_empty_suite PASSED [ 96%]
tests/test_generate_test_report.py::test_collapse_parametrized_cases_and_status_line_in_rendered_report PASSED [ 96%]
tests/test_generate_test_report.py::test_parse_evaluate_output_handles_pipes_placeholders_and_rate_math PASSED [ 97%]
tests/test_generate_test_report.py::test_parse_evaluate_output_zero_division_guards PASSED [ 97%]
tests/test_generate_test_report.py::test_end_to_end_main_passing_writes_full_utf8_report_structure PASSED [ 98%]
tests/test_generate_test_report.py::test_end_to_end_main_failing_pytest_with_valid_xml_still_writes_report_and_exits_0 PASSED [ 98%]
tests/test_generate_test_report.py::test_end_to_end_main_missing_xml_exits_nonzero PASSED [ 99%]
tests/test_generate_test_report.py::test_end_to_end_main_failing_evaluate_exits_nonzero PASSED [100%]

============================= 175 passed in 1.69s =============================
```

[Back to top](#subguard-validation-report)

### Full `scripts/evaluate.py` output

```text
================================================================================
Dataset: transactions_clean.csv
CSV Path: data\sample\transactions_clean.csv
Merchants: 16 | Hits: 16/16 (100.0%) | Misses: 0 | False Flags: 0
================================================================================

Hits (16):
Merchant           | Expected         | Predicted        | Next Expected Date | Reason                                                                                                                                                                       
-------------------+------------------+------------------+--------------------+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
Airtel Broadband   | essential        | essential        | 2027-01-08         | Essential bill (matched keyword 'broadband') — not flagged as a subscription trap.                                                                                           
Amazon             | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges — not a subscription.                                                                          
Apollo Pharmacy    | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
BESCOM Electricity | essential        | essential        | 2027-01-09         | Essential bill (matched keyword 'electricity') — not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.
Blinkit            | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges — not a subscription.                                                                           
BookMyShow         | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
Croma              | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
Decathlon          | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
FocusCraft Pro     | trial_trap       | trial_trap       | 2027-01-10         | Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.                                               
House Rent         | essential        | essential        | 2027-01-01         | Essential bill (matched keyword 'rent') — not flagged as a subscription trap.                                                                                                
Netflix            | subscription     | subscription     | 2027-01-05         | 6 monthly charges about every 31 days for ~Rs 149.00.                                                                                                                        
Spotify            | price_hike       | price_hike       | 2027-01-12         | Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.                                                                    
Swiggy             | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 258.00-798.00) across 18 charges — not a subscription.                                                                           
Uber               | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 109.00-457.00) across 10 charges — not a subscription.                                                                           
Zomato             | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 190.00-716.00) across 14 charges — not a subscription.                                                                           
ZyloSync App       | suspicious       | suspicious       | 2027-01-18         | Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.                               

Misses (0):
Merchant | Expected | Predicted | Next Expected Date | Reason
---------+----------+-----------+--------------------+-------
(none)   | -        | -         | -                  | -     

False Flags (0):
Merchant | Expected | Predicted | Next Expected Date | Reason
---------+----------+-----------+--------------------+-------
(none)   | -        | -         | -                  | -     

Raw Output (transactions_clean.csv):
{
  "merchants": {
    "airtel broadband": {
      "merchant_key": "airtel broadband",
      "merchant": "Airtel Broadband",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'broadband') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-08",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 79900,
      "median_amount_paise": 79900,
      "total_amount_paise": 479400,
      "first_charge_date": "2026-07-08",
      "last_charge_date": "2026-12-08",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "Airtel Broadband"
      ]
    },
    "amazon": {
      "merchant_key": "amazon",
      "merchant": "Amazon",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 294100,
      "median_amount_paise": 254250,
      "total_amount_paise": 2235300,
      "first_charge_date": "2026-07-20",
      "last_charge_date": "2026-11-15",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Amazon"
      ]
    },
    "apollo pharmacy": {
      "merchant_key": "apollo pharmacy",
      "merchant": "Apollo Pharmacy",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 46500,
      "median_amount_paise": 46500,
      "total_amount_paise": 46500,
      "first_charge_date": "2026-09-14",
      "last_charge_date": "2026-09-14",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "Apollo Pharmacy"
      ]
    },
    "bescom electricity": {
      "merchant_key": "bescom electricity",
      "merchant": "BESCOM Electricity",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'electricity') \u2014 not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.",
      "next_expected_date": "2027-01-09",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 149500,
      "median_amount_paise": 151250,
      "total_amount_paise": 938000,
      "first_charge_date": "2026-07-10",
      "last_charge_date": "2026-12-10",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BESCOM Electricity"
      ]
    },
    "blinkit": {
      "merchant_key": "blinkit",
      "merchant": "Blinkit",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 12,
      "latest_amount_paise": 22500,
      "median_amount_paise": 33450,
      "total_amount_paise": 413900,
      "first_charge_date": "2026-07-03",
      "last_charge_date": "2026-12-19",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "Blinkit"
      ]
    },
    "bookmyshow": {
      "merchant_key": "bookmyshow",
      "merchant": "BookMyShow",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 64000,
      "median_amount_paise": 64000,
      "total_amount_paise": 64000,
      "first_charge_date": "2026-10-27",
      "last_charge_date": "2026-10-27",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BookMyShow"
      ]
    },
    "croma": {
      "merchant_key": "croma",
      "merchant": "Croma",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 429900,
      "median_amount_paise": 429900,
      "total_amount_paise": 429900,
      "first_charge_date": "2026-11-29",
      "last_charge_date": "2026-11-29",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "Croma"
      ]
    },
    "decathlon": {
      "merchant_key": "decathlon",
      "merchant": "Decathlon",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 189900,
      "median_amount_paise": 189900,
      "total_amount_paise": 189900,
      "first_charge_date": "2026-08-22",
      "last_charge_date": "2026-08-22",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "Decathlon"
      ]
    },
    "focuscraft pro": {
      "merchant_key": "focuscraft pro",
      "merchant": "FocusCraft Pro",
      "label": "trial_trap",
      "reason": "Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.",
      "next_expected_date": "2027-01-10",
      "cadence": null,
      "charge_count": 2,
      "latest_amount_paise": 49900,
      "median_amount_paise": 25050,
      "total_amount_paise": 50100,
      "first_charge_date": "2026-12-04",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "FocusCraft Pro"
      ]
    },
    "house rent": {
      "merchant_key": "house rent",
      "merchant": "House Rent",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'rent') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-01",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 1200000,
      "median_amount_paise": 1200000,
      "total_amount_paise": 7200000,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-01",
      "payment_types": [
        "NetBanking"
      ],
      "raw_merchants": [
        "House Rent"
      ]
    },
    "netflix": {
      "merchant_key": "netflix",
      "merchant": "Netflix",
      "label": "subscription",
      "reason": "6 monthly charges about every 31 days for ~Rs 149.00.",
      "next_expected_date": "2027-01-05",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 14900,
      "median_amount_paise": 14900,
      "total_amount_paise": 89400,
      "first_charge_date": "2026-07-05",
      "last_charge_date": "2026-12-05",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "Netflix"
      ]
    },
    "spotify": {
      "merchant_key": "spotify",
      "merchant": "Spotify",
      "label": "price_hike",
      "reason": "Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.",
      "next_expected_date": "2027-01-12",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 17900,
      "median_amount_paise": 11900,
      "total_amount_paise": 83400,
      "first_charge_date": "2026-07-12",
      "last_charge_date": "2026-12-12",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "Spotify"
      ]
    },
    "swiggy": {
      "merchant_key": "swiggy",
      "merchant": "Swiggy",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 258.00-798.00) across 18 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 18,
      "latest_amount_paise": 42200,
      "median_amount_paise": 48750,
      "total_amount_paise": 952300,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-21",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Swiggy"
      ]
    },
    "uber": {
      "merchant_key": "uber",
      "merchant": "Uber",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 109.00-457.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 24800,
      "median_amount_paise": 24250,
      "total_amount_paise": 259900,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-27",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Uber"
      ]
    },
    "zomato": {
      "merchant_key": "zomato",
      "merchant": "Zomato",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 190.00-716.00) across 14 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 14,
      "latest_amount_paise": 60200,
      "median_amount_paise": 44950,
      "total_amount_paise": 649700,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "Debit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Zomato"
      ]
    },
    "zylosync app": {
      "merchant_key": "zylosync app",
      "merchant": "ZyloSync App",
      "label": "suspicious",
      "reason": "Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.",
      "next_expected_date": "2027-01-18",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 29900,
      "median_amount_paise": 9900,
      "total_amount_paise": 99400,
      "first_charge_date": "2026-07-18",
      "last_charge_date": "2026-12-18",
      "payment_types": [
        "Debit Card"
      ],
      "raw_merchants": [
        "ZyloSync App"
      ]
    }
  },
  "results": [
    {
      "merchant_key": "airtel broadband",
      "merchant": "Airtel Broadband",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'broadband') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-08",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 79900,
      "median_amount_paise": 79900,
      "total_amount_paise": 479400,
      "first_charge_date": "2026-07-08",
      "last_charge_date": "2026-12-08",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "Airtel Broadband"
      ]
    },
    {
      "merchant_key": "amazon",
      "merchant": "Amazon",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 294100,
      "median_amount_paise": 254250,
      "total_amount_paise": 2235300,
      "first_charge_date": "2026-07-20",
      "last_charge_date": "2026-11-15",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Amazon"
      ]
    },
    {
      "merchant_key": "apollo pharmacy",
      "merchant": "Apollo Pharmacy",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 46500,
      "median_amount_paise": 46500,
      "total_amount_paise": 46500,
      "first_charge_date": "2026-09-14",
      "last_charge_date": "2026-09-14",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "Apollo Pharmacy"
      ]
    },
    {
      "merchant_key": "bescom electricity",
      "merchant": "BESCOM Electricity",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'electricity') \u2014 not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.",
      "next_expected_date": "2027-01-09",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 149500,
      "median_amount_paise": 151250,
      "total_amount_paise": 938000,
      "first_charge_date": "2026-07-10",
      "last_charge_date": "2026-12-10",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BESCOM Electricity"
      ]
    },
    {
      "merchant_key": "blinkit",
      "merchant": "Blinkit",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 12,
      "latest_amount_paise": 22500,
      "median_amount_paise": 33450,
      "total_amount_paise": 413900,
      "first_charge_date": "2026-07-03",
      "last_charge_date": "2026-12-19",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "Blinkit"
      ]
    },
    {
      "merchant_key": "bookmyshow",
      "merchant": "BookMyShow",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 64000,
      "median_amount_paise": 64000,
      "total_amount_paise": 64000,
      "first_charge_date": "2026-10-27",
      "last_charge_date": "2026-10-27",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BookMyShow"
      ]
    },
    {
      "merchant_key": "croma",
      "merchant": "Croma",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 429900,
      "median_amount_paise": 429900,
      "total_amount_paise": 429900,
      "first_charge_date": "2026-11-29",
      "last_charge_date": "2026-11-29",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "Croma"
      ]
    },
    {
      "merchant_key": "decathlon",
      "merchant": "Decathlon",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 189900,
      "median_amount_paise": 189900,
      "total_amount_paise": 189900,
      "first_charge_date": "2026-08-22",
      "last_charge_date": "2026-08-22",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "Decathlon"
      ]
    },
    {
      "merchant_key": "focuscraft pro",
      "merchant": "FocusCraft Pro",
      "label": "trial_trap",
      "reason": "Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.",
      "next_expected_date": "2027-01-10",
      "cadence": null,
      "charge_count": 2,
      "latest_amount_paise": 49900,
      "median_amount_paise": 25050,
      "total_amount_paise": 50100,
      "first_charge_date": "2026-12-04",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "FocusCraft Pro"
      ]
    },
    {
      "merchant_key": "house rent",
      "merchant": "House Rent",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'rent') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-01",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 1200000,
      "median_amount_paise": 1200000,
      "total_amount_paise": 7200000,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-01",
      "payment_types": [
        "NetBanking"
      ],
      "raw_merchants": [
        "House Rent"
      ]
    },
    {
      "merchant_key": "netflix",
      "merchant": "Netflix",
      "label": "subscription",
      "reason": "6 monthly charges about every 31 days for ~Rs 149.00.",
      "next_expected_date": "2027-01-05",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 14900,
      "median_amount_paise": 14900,
      "total_amount_paise": 89400,
      "first_charge_date": "2026-07-05",
      "last_charge_date": "2026-12-05",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "Netflix"
      ]
    },
    {
      "merchant_key": "spotify",
      "merchant": "Spotify",
      "label": "price_hike",
      "reason": "Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.",
      "next_expected_date": "2027-01-12",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 17900,
      "median_amount_paise": 11900,
      "total_amount_paise": 83400,
      "first_charge_date": "2026-07-12",
      "last_charge_date": "2026-12-12",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "Spotify"
      ]
    },
    {
      "merchant_key": "swiggy",
      "merchant": "Swiggy",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 258.00-798.00) across 18 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 18,
      "latest_amount_paise": 42200,
      "median_amount_paise": 48750,
      "total_amount_paise": 952300,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-21",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Swiggy"
      ]
    },
    {
      "merchant_key": "uber",
      "merchant": "Uber",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 109.00-457.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 24800,
      "median_amount_paise": 24250,
      "total_amount_paise": 259900,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-27",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Uber"
      ]
    },
    {
      "merchant_key": "zomato",
      "merchant": "Zomato",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 190.00-716.00) across 14 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 14,
      "latest_amount_paise": 60200,
      "median_amount_paise": 44950,
      "total_amount_paise": 649700,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "Debit Card",
        "UPI"
      ],
      "raw_merchants": [
        "Zomato"
      ]
    },
    {
      "merchant_key": "zylosync app",
      "merchant": "ZyloSync App",
      "label": "suspicious",
      "reason": "Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.",
      "next_expected_date": "2027-01-18",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 29900,
      "median_amount_paise": 9900,
      "total_amount_paise": 99400,
      "first_charge_date": "2026-07-18",
      "last_charge_date": "2026-12-18",
      "payment_types": [
        "Debit Card"
      ],
      "raw_merchants": [
        "ZyloSync App"
      ]
    }
  ],
  "summary": {
    "transaction_count": 106,
    "merchant_count": 16,
    "label_counts": {
      "essential": 3,
      "trial_trap": 1,
      "suspicious": 1,
      "price_hike": 1,
      "subscription": 1,
      "not_enough_data": 4,
      "not_subscription": 5
    }
  }
}

================================================================================
Dataset: transactions_messy.csv
CSV Path: data\sample\transactions_messy.csv
Merchants: 16 | Hits: 16/16 (100.0%) | Misses: 0 | False Flags: 0
================================================================================

Hits (16):
Merchant                    | Expected         | Predicted        | Next Expected Date | Reason                                                                                                                                                                       
----------------------------+------------------+------------------+--------------------+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
AIRTEL BROADBAND #512       | essential        | essential        | 2027-01-08         | Essential bill (matched keyword 'broadband') — not flagged as a subscription trap.                                                                                           
AMAZON #2343                | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges — not a subscription.                                                                          
UPI-APOLLO PHARMACY*3301    | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
BBPS BESCOM ELECTRICITY 604 | essential        | essential        | 2027-01-09         | Essential bill (matched keyword 'electricity') — not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.
BLINKIT #9288               | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges — not a subscription.                                                                           
BOOKMYSHOW.COM*19204        | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
POS CROMA*5501              | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
POS DECATHLON*8812          | not_enough_data  | not_enough_data  | -                  | Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).                                                                                             
FOCUSCRAFT PRO*1102         | trial_trap       | trial_trap       | 2027-01-10         | Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.                                               
NEFT HOUSE RENT 1105        | essential        | essential        | 2027-01-01         | Essential bill (matched keyword 'rent') — not flagged as a subscription trap.                                                                                                
AUTOPAY NETFLIX*7712        | subscription     | subscription     | 2027-01-05         | 6 monthly charges about every 31 days for ~Rs 149.00.                                                                                                                        
AUTOPAY SPOTIFY*6190        | price_hike       | price_hike       | 2027-01-12         | Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.                                                                    
POS SWIGGY #7065            | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 258.00-798.00) across 18 charges — not a subscription.                                                                           
POS UBER*4652               | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 109.00-457.00) across 10 charges — not a subscription.                                                                           
UPI-ZOMATO #2832            | not_subscription | not_subscription | -                  | Irregular date gaps and varying amounts (Rs 190.00-716.00) across 14 charges — not a subscription.                                                                           
AUTOPAY ZYLOSYNC APP 1182   | suspicious       | suspicious       | 2027-01-18         | Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.                               

Misses (0):
Merchant | Expected | Predicted | Next Expected Date | Reason
---------+----------+-----------+--------------------+-------
(none)   | -        | -         | -                  | -     

False Flags (0):
Merchant | Expected | Predicted | Next Expected Date | Reason
---------+----------+-----------+--------------------+-------
(none)   | -        | -         | -                  | -     

Raw Output (transactions_messy.csv):
{
  "merchants": {
    "airtel broadband": {
      "merchant_key": "airtel broadband",
      "merchant": "AIRTEL BROADBAND #512",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'broadband') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-08",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 79900,
      "median_amount_paise": 79900,
      "total_amount_paise": 479400,
      "first_charge_date": "2026-07-08",
      "last_charge_date": "2026-12-08",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "AIRTEL BROADBAND #512",
        "AIRTEL BROADBAND*7712",
        "BBPS AIRTEL BROADBAND 441",
        "BBPS AIRTEL BROADBAND*834",
        "UPI-AIRTEL BROADBAND*209",
        "UPI/AIRTEL BROADBAND 918"
      ]
    },
    "amazon": {
      "merchant_key": "amazon",
      "merchant": "AMAZON #2343",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 294100,
      "median_amount_paise": 254250,
      "total_amount_paise": 2235300,
      "first_charge_date": "2026-07-20",
      "last_charge_date": "2026-11-15",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "AMAZON #2343",
        "AMAZON*7615",
        "POS AMAZON #7396",
        "POS AMAZON*6147",
        "POS AMAZON.COM #4502",
        "POS AMAZON.COM*8973",
        "UPI/AMAZON 8811",
        "UPI/AMAZON*2528",
        "UPI/AMAZON*4044",
        "UPI/AMAZON*9883"
      ]
    },
    "apollo pharmacy": {
      "merchant_key": "apollo pharmacy",
      "merchant": "UPI-APOLLO PHARMACY*3301",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 46500,
      "median_amount_paise": 46500,
      "total_amount_paise": 46500,
      "first_charge_date": "2026-09-14",
      "last_charge_date": "2026-09-14",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "UPI-APOLLO PHARMACY*3301"
      ]
    },
    "bescom electricity": {
      "merchant_key": "bescom electricity",
      "merchant": "BBPS BESCOM ELECTRICITY 604",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'electricity') \u2014 not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.",
      "next_expected_date": "2027-01-09",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 149500,
      "median_amount_paise": 151250,
      "total_amount_paise": 938000,
      "first_charge_date": "2026-07-10",
      "last_charge_date": "2026-12-10",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BBPS BESCOM ELECTRICITY 604",
        "BBPS BESCOM ELECTRICITY*401",
        "BESCOM ELECTRICITY #209",
        "BESCOM ELECTRICITY*118",
        "UPI-BESCOM ELECTRICITY 992",
        "UPI/BESCOM ELECTRICITY*775"
      ]
    },
    "blinkit": {
      "merchant_key": "blinkit",
      "merchant": "BLINKIT #9288",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 12,
      "latest_amount_paise": 22500,
      "median_amount_paise": 33450,
      "total_amount_paise": 413900,
      "first_charge_date": "2026-07-03",
      "last_charge_date": "2026-12-19",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BLINKIT #9288",
        "BLINKIT 8007",
        "BLINKIT*3532",
        "BLINKIT*9666",
        "UPI-BLINKIT #1685",
        "UPI-BLINKIT 2512",
        "UPI-BLINKIT 5088",
        "UPI-BLINKIT*6617",
        "UPI/BLINKIT #7054",
        "UPI/BLINKIT*2891",
        "UPI/BLINKIT*6464",
        "UPI/BLINKIT*9938"
      ]
    },
    "bookmyshow": {
      "merchant_key": "bookmyshow",
      "merchant": "BOOKMYSHOW.COM*19204",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 64000,
      "median_amount_paise": 64000,
      "total_amount_paise": 64000,
      "first_charge_date": "2026-10-27",
      "last_charge_date": "2026-10-27",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BOOKMYSHOW.COM*19204"
      ]
    },
    "croma": {
      "merchant_key": "croma",
      "merchant": "POS CROMA*5501",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 429900,
      "median_amount_paise": 429900,
      "total_amount_paise": 429900,
      "first_charge_date": "2026-11-29",
      "last_charge_date": "2026-11-29",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "POS CROMA*5501"
      ]
    },
    "decathlon": {
      "merchant_key": "decathlon",
      "merchant": "POS DECATHLON*8812",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 189900,
      "median_amount_paise": 189900,
      "total_amount_paise": 189900,
      "first_charge_date": "2026-08-22",
      "last_charge_date": "2026-08-22",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "POS DECATHLON*8812"
      ]
    },
    "focuscraft pro": {
      "merchant_key": "focuscraft pro",
      "merchant": "FOCUSCRAFT PRO*1102",
      "label": "trial_trap",
      "reason": "Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.",
      "next_expected_date": "2027-01-10",
      "cadence": null,
      "charge_count": 2,
      "latest_amount_paise": 49900,
      "median_amount_paise": 25050,
      "total_amount_paise": 50100,
      "first_charge_date": "2026-12-04",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "FOCUSCRAFT PRO*1102",
        "UPI/FOCUSCRAFT PRO*8874"
      ]
    },
    "house rent": {
      "merchant_key": "house rent",
      "merchant": "NEFT HOUSE RENT 1105",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'rent') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-01",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 1200000,
      "median_amount_paise": 1200000,
      "total_amount_paise": 7200000,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-01",
      "payment_types": [
        "NetBanking"
      ],
      "raw_merchants": [
        "NEFT HOUSE RENT 1105",
        "NEFT HOUSE RENT 7001",
        "NEFT HOUSE RENT 9003",
        "UPI-HOUSE RENT*1004",
        "UPI/HOUSE RENT*1206",
        "UPI/HOUSE RENT*8002"
      ]
    },
    "netflix": {
      "merchant_key": "netflix",
      "merchant": "AUTOPAY NETFLIX*7712",
      "label": "subscription",
      "reason": "6 monthly charges about every 31 days for ~Rs 149.00.",
      "next_expected_date": "2027-01-05",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 14900,
      "median_amount_paise": 14900,
      "total_amount_paise": 89400,
      "first_charge_date": "2026-07-05",
      "last_charge_date": "2026-12-05",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "AUTOPAY NETFLIX*7712",
        "NETFLIX.COM*3304",
        "NETFLIX.COM*6049",
        "NETFLIX.COM*8823",
        "POS NETFLIX*5120",
        "UPI-NETFLIX.COM*4190"
      ]
    },
    "spotify": {
      "merchant_key": "spotify",
      "merchant": "AUTOPAY SPOTIFY*6190",
      "label": "price_hike",
      "reason": "Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.",
      "next_expected_date": "2027-01-12",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 17900,
      "median_amount_paise": 11900,
      "total_amount_paise": 83400,
      "first_charge_date": "2026-07-12",
      "last_charge_date": "2026-12-12",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "AUTOPAY SPOTIFY*6190",
        "SPOTIFY #4412",
        "SPOTIFY*1029",
        "SPOTIFY.COM*5520",
        "SPOTIFY.COM*9031",
        "UPI/SPOTIFY*8841"
      ]
    },
    "swiggy": {
      "merchant_key": "swiggy",
      "merchant": "POS SWIGGY #7065",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 258.00-798.00) across 18 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 18,
      "latest_amount_paise": 42200,
      "median_amount_paise": 48750,
      "total_amount_paise": 952300,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-21",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "POS SWIGGY #7065",
        "POS SWIGGY 4456",
        "POS SWIGGY*4752",
        "POS SWIGGY*5333",
        "SWIGGY 5422",
        "SWIGGY 5803",
        "SWIGGY 8668",
        "SWIGGY*8517",
        "UPI-SWIGGY #4611",
        "UPI-SWIGGY #9348",
        "UPI-SWIGGY 1750",
        "UPI-SWIGGY 8019",
        "UPI-SWIGGY*2674",
        "UPI/SWIGGY #2654",
        "UPI/SWIGGY #7924",
        "UPI/SWIGGY 3621",
        "UPI/SWIGGY 9751",
        "UPI/SWIGGY*6573"
      ]
    },
    "uber": {
      "merchant_key": "uber",
      "merchant": "POS UBER*4652",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 109.00-457.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 24800,
      "median_amount_paise": 24250,
      "total_amount_paise": 259900,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-27",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "POS UBER*4652",
        "POS UBER*5173",
        "POS UBER*5349",
        "POS UBER.COM 8149",
        "POS UBER.COM*5564",
        "UBER.COM #6344",
        "UBER.COM #9785",
        "UBER.COM 3041",
        "UPI/UBER #6967",
        "UPI/UBER.COM*4644"
      ]
    },
    "zomato": {
      "merchant_key": "zomato",
      "merchant": "UPI-ZOMATO #2832",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 190.00-716.00) across 14 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 14,
      "latest_amount_paise": 60200,
      "median_amount_paise": 44950,
      "total_amount_paise": 649700,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "Debit Card",
        "UPI"
      ],
      "raw_merchants": [
        "UPI-ZOMATO #2832",
        "UPI-ZOMATO 9837",
        "UPI-ZOMATO.COM 4470",
        "UPI-ZOMATO.COM 4510",
        "UPI-ZOMATO.COM 8177",
        "UPI/ZOMATO #2049",
        "UPI/ZOMATO*2290",
        "UPI/ZOMATO*4139",
        "UPI/ZOMATO*6413",
        "UPI/ZOMATO.COM*7669",
        "ZOMATO 3103",
        "ZOMATO*1117",
        "ZOMATO*2612",
        "ZOMATO.COM #6804"
      ]
    },
    "zylosync app": {
      "merchant_key": "zylosync app",
      "merchant": "AUTOPAY ZYLOSYNC APP 1182",
      "label": "suspicious",
      "reason": "Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.",
      "next_expected_date": "2027-01-18",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 29900,
      "median_amount_paise": 9900,
      "total_amount_paise": 99400,
      "first_charge_date": "2026-07-18",
      "last_charge_date": "2026-12-18",
      "payment_types": [
        "Debit Card"
      ],
      "raw_merchants": [
        "AUTOPAY ZYLOSYNC APP 1182",
        "POS ZYLOSYNC APP*9241",
        "UPI-ZYLOSYNC APP*7821",
        "ZYLOSYNC APP #6603",
        "ZYLOSYNC APP*3104",
        "ZYLOSYNC APP.COM*4490"
      ]
    }
  },
  "results": [
    {
      "merchant_key": "airtel broadband",
      "merchant": "AIRTEL BROADBAND #512",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'broadband') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-08",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 79900,
      "median_amount_paise": 79900,
      "total_amount_paise": 479400,
      "first_charge_date": "2026-07-08",
      "last_charge_date": "2026-12-08",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "AIRTEL BROADBAND #512",
        "AIRTEL BROADBAND*7712",
        "BBPS AIRTEL BROADBAND 441",
        "BBPS AIRTEL BROADBAND*834",
        "UPI-AIRTEL BROADBAND*209",
        "UPI/AIRTEL BROADBAND 918"
      ]
    },
    {
      "merchant_key": "amazon",
      "merchant": "AMAZON #2343",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 489.00-3460.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 294100,
      "median_amount_paise": 254250,
      "total_amount_paise": 2235300,
      "first_charge_date": "2026-07-20",
      "last_charge_date": "2026-11-15",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "AMAZON #2343",
        "AMAZON*7615",
        "POS AMAZON #7396",
        "POS AMAZON*6147",
        "POS AMAZON.COM #4502",
        "POS AMAZON.COM*8973",
        "UPI/AMAZON 8811",
        "UPI/AMAZON*2528",
        "UPI/AMAZON*4044",
        "UPI/AMAZON*9883"
      ]
    },
    {
      "merchant_key": "apollo pharmacy",
      "merchant": "UPI-APOLLO PHARMACY*3301",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 46500,
      "median_amount_paise": 46500,
      "total_amount_paise": 46500,
      "first_charge_date": "2026-09-14",
      "last_charge_date": "2026-09-14",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "UPI-APOLLO PHARMACY*3301"
      ]
    },
    {
      "merchant_key": "bescom electricity",
      "merchant": "BBPS BESCOM ELECTRICITY 604",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'electricity') \u2014 not flagged as a subscription trap. Normal amount variation (-2.29%) is within the 40% essentials tolerance and not flagged.",
      "next_expected_date": "2027-01-09",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 149500,
      "median_amount_paise": 151250,
      "total_amount_paise": 938000,
      "first_charge_date": "2026-07-10",
      "last_charge_date": "2026-12-10",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BBPS BESCOM ELECTRICITY 604",
        "BBPS BESCOM ELECTRICITY*401",
        "BESCOM ELECTRICITY #209",
        "BESCOM ELECTRICITY*118",
        "UPI-BESCOM ELECTRICITY 992",
        "UPI/BESCOM ELECTRICITY*775"
      ]
    },
    {
      "merchant_key": "blinkit",
      "merchant": "BLINKIT #9288",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 129.00-553.00) across 12 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 12,
      "latest_amount_paise": 22500,
      "median_amount_paise": 33450,
      "total_amount_paise": 413900,
      "first_charge_date": "2026-07-03",
      "last_charge_date": "2026-12-19",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BLINKIT #9288",
        "BLINKIT 8007",
        "BLINKIT*3532",
        "BLINKIT*9666",
        "UPI-BLINKIT #1685",
        "UPI-BLINKIT 2512",
        "UPI-BLINKIT 5088",
        "UPI-BLINKIT*6617",
        "UPI/BLINKIT #7054",
        "UPI/BLINKIT*2891",
        "UPI/BLINKIT*6464",
        "UPI/BLINKIT*9938"
      ]
    },
    {
      "merchant_key": "bookmyshow",
      "merchant": "BOOKMYSHOW.COM*19204",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 64000,
      "median_amount_paise": 64000,
      "total_amount_paise": 64000,
      "first_charge_date": "2026-10-27",
      "last_charge_date": "2026-10-27",
      "payment_types": [
        "UPI"
      ],
      "raw_merchants": [
        "BOOKMYSHOW.COM*19204"
      ]
    },
    {
      "merchant_key": "croma",
      "merchant": "POS CROMA*5501",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 429900,
      "median_amount_paise": 429900,
      "total_amount_paise": 429900,
      "first_charge_date": "2026-11-29",
      "last_charge_date": "2026-11-29",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "POS CROMA*5501"
      ]
    },
    {
      "merchant_key": "decathlon",
      "merchant": "POS DECATHLON*8812",
      "label": "not_enough_data",
      "reason": "Not enough data: only 1 charge(s) found (need at least 3 to confirm recurrence).",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 1,
      "latest_amount_paise": 189900,
      "median_amount_paise": 189900,
      "total_amount_paise": 189900,
      "first_charge_date": "2026-08-22",
      "last_charge_date": "2026-08-22",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "POS DECATHLON*8812"
      ]
    },
    {
      "merchant_key": "focuscraft pro",
      "merchant": "FOCUSCRAFT PRO*1102",
      "label": "trial_trap",
      "reason": "Possible free-trial trap: new merchant charged a tiny Rs 2.00 on 2026-12-04, followed 7 days later by Rs 499.00 on 2026-12-11.",
      "next_expected_date": "2027-01-10",
      "cadence": null,
      "charge_count": 2,
      "latest_amount_paise": 49900,
      "median_amount_paise": 25050,
      "total_amount_paise": 50100,
      "first_charge_date": "2026-12-04",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "FOCUSCRAFT PRO*1102",
        "UPI/FOCUSCRAFT PRO*8874"
      ]
    },
    {
      "merchant_key": "house rent",
      "merchant": "NEFT HOUSE RENT 1105",
      "label": "essential",
      "reason": "Essential bill (matched keyword 'rent') \u2014 not flagged as a subscription trap.",
      "next_expected_date": "2027-01-01",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 1200000,
      "median_amount_paise": 1200000,
      "total_amount_paise": 7200000,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-01",
      "payment_types": [
        "NetBanking"
      ],
      "raw_merchants": [
        "NEFT HOUSE RENT 1105",
        "NEFT HOUSE RENT 7001",
        "NEFT HOUSE RENT 9003",
        "UPI-HOUSE RENT*1004",
        "UPI/HOUSE RENT*1206",
        "UPI/HOUSE RENT*8002"
      ]
    },
    {
      "merchant_key": "netflix",
      "merchant": "AUTOPAY NETFLIX*7712",
      "label": "subscription",
      "reason": "6 monthly charges about every 31 days for ~Rs 149.00.",
      "next_expected_date": "2027-01-05",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 14900,
      "median_amount_paise": 14900,
      "total_amount_paise": 89400,
      "first_charge_date": "2026-07-05",
      "last_charge_date": "2026-12-05",
      "payment_types": [
        "UPI AutoPay"
      ],
      "raw_merchants": [
        "AUTOPAY NETFLIX*7712",
        "NETFLIX.COM*3304",
        "NETFLIX.COM*6049",
        "NETFLIX.COM*8823",
        "POS NETFLIX*5120",
        "UPI-NETFLIX.COM*4190"
      ]
    },
    {
      "merchant_key": "spotify",
      "merchant": "AUTOPAY SPOTIFY*6190",
      "label": "price_hike",
      "reason": "Price hike detected: latest charge Rs 179.00 is 50.42% (+Rs 60.00) above the earlier median of Rs 119.00.",
      "next_expected_date": "2027-01-12",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 17900,
      "median_amount_paise": 11900,
      "total_amount_paise": 83400,
      "first_charge_date": "2026-07-12",
      "last_charge_date": "2026-12-12",
      "payment_types": [
        "Credit Card"
      ],
      "raw_merchants": [
        "AUTOPAY SPOTIFY*6190",
        "SPOTIFY #4412",
        "SPOTIFY*1029",
        "SPOTIFY.COM*5520",
        "SPOTIFY.COM*9031",
        "UPI/SPOTIFY*8841"
      ]
    },
    {
      "merchant_key": "swiggy",
      "merchant": "POS SWIGGY #7065",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 258.00-798.00) across 18 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 18,
      "latest_amount_paise": 42200,
      "median_amount_paise": 48750,
      "total_amount_paise": 952300,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-21",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "POS SWIGGY #7065",
        "POS SWIGGY 4456",
        "POS SWIGGY*4752",
        "POS SWIGGY*5333",
        "SWIGGY 5422",
        "SWIGGY 5803",
        "SWIGGY 8668",
        "SWIGGY*8517",
        "UPI-SWIGGY #4611",
        "UPI-SWIGGY #9348",
        "UPI-SWIGGY 1750",
        "UPI-SWIGGY 8019",
        "UPI-SWIGGY*2674",
        "UPI/SWIGGY #2654",
        "UPI/SWIGGY #7924",
        "UPI/SWIGGY 3621",
        "UPI/SWIGGY 9751",
        "UPI/SWIGGY*6573"
      ]
    },
    {
      "merchant_key": "uber",
      "merchant": "POS UBER*4652",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 109.00-457.00) across 10 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 10,
      "latest_amount_paise": 24800,
      "median_amount_paise": 24250,
      "total_amount_paise": 259900,
      "first_charge_date": "2026-07-07",
      "last_charge_date": "2026-12-27",
      "payment_types": [
        "Credit Card",
        "UPI"
      ],
      "raw_merchants": [
        "POS UBER*4652",
        "POS UBER*5173",
        "POS UBER*5349",
        "POS UBER.COM 8149",
        "POS UBER.COM*5564",
        "UBER.COM #6344",
        "UBER.COM #9785",
        "UBER.COM 3041",
        "UPI/UBER #6967",
        "UPI/UBER.COM*4644"
      ]
    },
    {
      "merchant_key": "zomato",
      "merchant": "UPI-ZOMATO #2832",
      "label": "not_subscription",
      "reason": "Irregular date gaps and varying amounts (Rs 190.00-716.00) across 14 charges \u2014 not a subscription.",
      "next_expected_date": null,
      "cadence": null,
      "charge_count": 14,
      "latest_amount_paise": 60200,
      "median_amount_paise": 44950,
      "total_amount_paise": 649700,
      "first_charge_date": "2026-07-01",
      "last_charge_date": "2026-12-11",
      "payment_types": [
        "Debit Card",
        "UPI"
      ],
      "raw_merchants": [
        "UPI-ZOMATO #2832",
        "UPI-ZOMATO 9837",
        "UPI-ZOMATO.COM 4470",
        "UPI-ZOMATO.COM 4510",
        "UPI-ZOMATO.COM 8177",
        "UPI/ZOMATO #2049",
        "UPI/ZOMATO*2290",
        "UPI/ZOMATO*4139",
        "UPI/ZOMATO*6413",
        "UPI/ZOMATO.COM*7669",
        "ZOMATO 3103",
        "ZOMATO*1117",
        "ZOMATO*2612",
        "ZOMATO.COM #6804"
      ]
    },
    {
      "merchant_key": "zylosync app",
      "merchant": "AUTOPAY ZYLOSYNC APP 1182",
      "label": "suspicious",
      "reason": "Suspicious sharp unexplained jump from unknown merchant: latest charge Rs 299.00 is 202.02% (+Rs 200.00) above the earlier median of Rs 99.00.",
      "next_expected_date": "2027-01-18",
      "cadence": "monthly",
      "charge_count": 6,
      "latest_amount_paise": 29900,
      "median_amount_paise": 9900,
      "total_amount_paise": 99400,
      "first_charge_date": "2026-07-18",
      "last_charge_date": "2026-12-18",
      "payment_types": [
        "Debit Card"
      ],
      "raw_merchants": [
        "AUTOPAY ZYLOSYNC APP 1182",
        "POS ZYLOSYNC APP*9241",
        "UPI-ZYLOSYNC APP*7821",
        "ZYLOSYNC APP #6603",
        "ZYLOSYNC APP*3104",
        "ZYLOSYNC APP.COM*4490"
      ]
    }
  ],
  "summary": {
    "transaction_count": 106,
    "merchant_count": 16,
    "label_counts": {
      "essential": 3,
      "trial_trap": 1,
      "suspicious": 1,
      "price_hike": 1,
      "subscription": 1,
      "not_enough_data": 4,
      "not_subscription": 5
    }
  }
}
```

[Back to top](#subguard-validation-report)
