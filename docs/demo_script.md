# SubGuard — 90-Second Project Demonstration Script

**Target Duration:** 90 seconds  
**Recommended Setup Before Starting:** Start the backend and frontend on a clean local database (or pre-loaded with `data/sample/transactions_clean.csv`), and keep `data/sample/transactions_clean.csv` ready in your file picker for the live import beat.

---

## 0–15 seconds — Problem & Project Introduction

**On Screen:** Overview dashboard (`/`)

> "Many users lose money every month to forgotten UPI AutoPay mandates, silent subscription price increases, and ₹2 free-trial traps that convert into ₹499 renewals. We built **SubGuard — a Recurring-Mandate & Subscription-Trap Firewall**. Instead of acting as a generic expense tracker, SubGuard analyzes uploaded transaction statements locally to flag hidden recurring traps while protecting essential household bills."

---

## 15–30 seconds — Dashboard & Financial Overview

**On Screen:** Stay on **Overview** (`/`), pointing to the 5 summary cards, Security Status banner, and Spending Analytics chart.

> "Here on the main Security Overview, all figures come live from our Flask API and SQLite database. At the top we see monthly spending, active subscriptions, upcoming renewals, flagged suspicious payments, and potential monthly savings. Below that, the Security Status banner summarizes total analyzed, safe, and attention-required transactions, alongside an interactive Chart.js spending breakdown separating essential bills, subscriptions, and regular spending."

---

## 30–45 seconds — Live CSV Transaction Import

**On Screen:** Click **Import Transactions**, drop or load `data/sample/transactions_clean.csv` (or click **Load demo (clean)**), briefly show the column mapper and row preview, then click **Confirm import**.

> "Because SubGuard never asks for bank passwords, UPI PINs, or OTPs, data enters strictly through CSV uploads. Our importer previews the file, maps the columns, and runs all-or-nothing validation on the backend—converting every rupee amount via `Decimal` into exact integer paise so there is zero floating-point drift, rejecting malformed rows cleanly, and deduplicating repeated uploads automatically."

---

## 45–60 seconds — Subscription Detection & Unexpected Price Increases

**On Screen:** Click **Subscriptions** (`/subscriptions`), briefly show detected mandates and the Renewal Calendar, then click **Price Changes** (`/price-changes`).

> "Once imported, our pure-Python engine normalizes messy bank strings and checks date-gap regularity across weekly, monthly, and yearly cycles. On the Subscriptions page, we see each recurring mandate and its projected renewal calendar—and annual subscriptions stay separated from monthly charges. Switching to **Price Changes**, SubGuard immediately flags Spotify jumping from ₹119 to ₹179—an exact 50.42% increase—with its full payment timeline."

---

## 60–75 seconds — Suspicious Payment Alerts & Essential Payment Protection

**On Screen:** Click **Suspicious Payments** (`/suspicious`), point to `FocusCraft Pro` and `ZyloSync App`, then click **Essential Payments** (`/essentials`).

> "On **Suspicious Payments**, every alert explains *why* it was flagged rather than making black-box fraud claims: FocusCraft Pro charged ₹2 and then ₹499 seven days later as a free-trial trap, while unknown merchant ZyloSync App jumped 202% from ₹99 to ₹299. Meanwhile, on **Essential Payments**, household bills like House Rent, BESCOM Electricity, and Airtel Broadband are protected via keywords and a user-editable SQLite whitelist, tolerating normal utility swings up to 40% without false alarms."

---

## 75–90 seconds — Tech Stack, Limitations & Future Scope

**On Screen:** Briefly return to **Overview** (`/`) or show **Settings** (`/settings`) / test verification summary.

> "Under the hood, SubGuard combines React, Tailwind CSS, and Chart.js with a thin Flask REST API, SQLite integer-paise storage, and a standalone rule engine backed by 220 automated pytest tests. Today it is strictly a local, warn-only CSV analyzer with no direct bank connection or automatic payment blocking. In the future, we plan to add bank PDF/Excel parsers, Account Aggregator read-only feeds, and push renewal reminders. Thank you."
