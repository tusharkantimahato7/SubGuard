# SubGuard — Current Limitations

This document records the actual, verified limitations of the current SubGuard implementation. Every item below reflects how the codebase behaves today.

---

## 1. CSV-Based Transaction Imports Only

- SubGuard only ingests transactions from manually uploaded **UTF-8 CSV** files.
- Bank statement PDFs, Excel spreadsheets (`.xlsx`/`.xls`), OFX/QIF exports, and SMS/email parsing are **not implemented**.
- Validation is intentionally strict to prevent silent corruption of financial figures:
  - Dates must follow strict `YYYY-MM-DD` format (`05/07/2026` or `2026/07/05` are rejected with row-level errors).
  - Amounts must be plain positive decimals with up to two decimal places; currency symbols (`₹`, `Rs`, `$`) and thousands separators (`1,200.00`) are rejected with explicit error messages.
  - Uploads follow an **all-or-nothing** policy: if one row fails validation, zero rows from that file are inserted.
- In the frontend CSV importer, optional columns (`transaction_id`, `category`) can be previewed and mapped, but only the four core ledger fields (`txn_date`, `merchant`, `amount_paise`, `payment_type`) are stored in SQLite.

## 2. No Direct Bank or UPI Integration

- SubGuard has **no** connection to banks, UPI apps, Account Aggregator APIs, NPCI mandate registries, or payment gateways.
- Transaction data does not sync automatically in real time; users must export and upload a fresh CSV statement and trigger analysis.

## 3. No Automatic UPI or Card Payment Blocking

- Despite the firewall metaphor in the project title, SubGuard is strictly an **advisory monitoring and alerting tool**.
- It **cannot** block debit/credit card authorizations, revoke UPI AutoPay mandates, cancel subscriptions, or initiate disputes/chargebacks. Users must manually cancel unwanted mandates through their bank, UPI app, or merchant portal.

## 4. Detection Accuracy Depends on Transaction History

- **Minimum history threshold:** Recurrence, price-hike, and suspicious-jump rules require at least **3 charges** (`min_occurrences: 3` in `config/settings.yaml`). A new subscription with only 1–2 monthly debits is labeled `not_enough_data` unless it matches the free-trial trap rule.
- **Annual subscriptions require multi-year statements:** Detecting a yearly subscription requires 3 annual charges spanning ~3 years of exported history. A 6-month or 1-year CSV cannot confirm an annual cycle.
- **Skipped months and billing pauses:** A skipped billing month (creating a ~60-day gap) can drop the share of matching date gaps below the `80%` regularity threshold and cause a real subscription to be labeled `not_subscription`.
- **Leap-year and calendar drift:** Annual cycles allow `365 ± 10` days and monthly cycles allow `30 ± 4` days (`26–34` days); unusually long month-end shifts or payment retries outside those windows may fail gap regularity checks.
- **Sustained hike followed by a revert:** Because price-hike detection compares the latest charge against the earlier median, a temporary hike that persists for several billing cycles shifts the median upward and can mask or distort a subsequent price revert.

## 5. Merchant Name Variations

- `backend/engine/normalize.py` cleans common bank and UPI prefixes (`UPI/`, `POS`, `BBPS`, `NEFT`, `AUTOPAY`), `.COM` suffixes, and numeric reference codes (`*8823`, `#4611`).
- However, if a payment aggregator changes a merchant's descriptor completely (for example, billing one month under `RAZORPAY*XYZMEDIA` and the next under `STREAMING SUBSCRIPTION`), the rule engine cannot merge those two descriptors automatically and treats them as separate merchants.
- The `suspicious.known_merchants` list in `config/settings.yaml` is small and manually maintained; unrecognized legitimate services can be routed to unknown-merchant jump rules until added to the config or whitelist.

## 6. Limited Sample Data

- All included sample datasets (`data/sample/transactions_clean.csv` and `data/sample/transactions_messy.csv`) are **synthetic** (106 rows across 16 planted merchants covering 6 months).
- Evaluation metrics (`16/16` hits, `0` misses, `0` false flags) verify rule behavior on known synthetic test cases, not statistical accuracy on real-world multi-bank statement exports.

## 7. Rule-Based Detection Limitations

- All classification decisions rely on deterministic thresholds configured in `config/settings.yaml` (gap windows, `5%` amount tolerance, `15%` price-hike cutoff, `150%` unknown-merchant jump cutoff, `<= ₹50` trial-trap initial charge, `40%` essentials tolerance).
- There is no machine-learning model, merchant reputation feed, or seasonal utility baseline; edge cases near threshold boundaries are decided strictly by static cutoffs.

## 8. False-Positive and False-Negative Possibilities

- **False positives:** A legitimate plan upgrade, add-on purchase on a regular billing date, or an un-whitelisted utility bill whose descriptor lacks a configured essential keyword can be flagged as a `price_hike` or `suspicious` jump. For this reason, SubGuard presents explainable numerical reasons and explicitly avoids labeling merchants as fraudulent.
- **False negatives:** Stealth charges with irregular billing intervals, subscription traps with initial trial fees above `₹50` or conversion delays outside `3–14` days, gradual price increases below `15%`, or small recurring drains on merchants with fewer than 3 charges may not trigger alerts.
- **Workspace & notification scope:** The current build is a single-user local workspace without login authentication, role-based access control, or outbound email/SMS/push alert dispatch (the Settings page notes these capabilities as not implemented).
