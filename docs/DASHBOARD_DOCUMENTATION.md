# SubGuard — Dashboard Documentation

SubGuard (**Recurring-Mandate & Subscription-Trap Firewall**) is a financial security dashboard built to help users audit uploaded bank or UPI CSV statements, identify hidden recurring mandates, catch unexpected subscription price hikes and free-trial traps, and protect routine essential household bills.

> **Security boundary:** SubGuard is a read-only analysis and alerting interface backed by local CSV uploads and synthetic demo datasets. It does **not** connect to real bank or UPI accounts, never requests banking credentials (passwords, UPI PINs, OTPs, or CVVs), never automatically classifies a merchant as fraudulent, and never blocks real payment transactions.

---

## Table of Contents

1. [Dashboard Overview](#1-dashboard-overview)
2. [Design Philosophy](#2-design-philosophy)
3. [Navigation Structure](#3-navigation-structure)
4. [Dashboard Components](#4-dashboard-components)
5. [Financial Summary Cards](#5-financial-summary-cards)
6. [Security Monitoring](#6-security-monitoring)
7. [Payment Alerts](#7-payment-alerts)
8. [Subscription Management](#8-subscription-management)
9. [Transaction Management](#9-transaction-management)
10. [Price Change Detection](#10-price-change-detection)
11. [Essential Payment Protection](#11-essential-payment-protection)
12. [Charts and Analytics](#12-charts-and-analytics)
13. [Responsive Design](#13-responsive-design)
14. [Screenshot Gallery](#14-screenshot-gallery)

---

## 1. Dashboard Overview

The **Overview** screen (`/`) acts as the command center for payment security. As soon as a CSV statement is uploaded (or one of the built-in synthetic demo datasets is loaded), the frontend calls the Flask REST API (`/api/transactions`, `/api/subscriptions`, `/api/alerts`, `/api/whitelist`, and `/api/analyze`) and renders live summary metrics, monitoring status, prioritized alerts, interactive spending analytics, recurring mandate summaries, and recent transactions in one cohesive workspace.

![Dashboard Overview](screenshots/dashboard-overview.png)

*Captured at desktop `1440 × 900` viewport using the synthetic `data/sample/transactions_clean.csv` dataset (106 transactions across 16 merchants) with protected essentials configured.*

---

## 2. Design Philosophy

SubGuard is designed as a **financial security instrument** rather than a decorative expense tracker:

- **Restrained fintech palette:** A cool neutral canvas (`#F8FAFC`) and crisp white surfaces (`#FFFFFF`) keep visual noise low, anchored by a deep slate navigation rail (`#101828`) and a single primary action accent (`#635BFF`).
- **Semantic status discipline:** Color is reserved for real state meaning—green (`#16A36A`) for protected essentials and safe counts, amber (`#F59E0B`) for price increases and items needing attention, and red (`#EF4444`) for free-trial traps and suspicious spikes.
- **Exact numeric clarity:** All currency values are stored as exact integer paise in SQLite (`amount_paise`), converted for display in Indian Rupees (`₹`) with `tabular-nums` alignment so digits align cleanly down every column.
- **Explainable alerts over black-box labels:** Every flagged merchant shows the exact mathematical rule and rupee/percentage comparison behind the alert (`+50.42%`, `+202.02%`, `₹2.00 → ₹499.00 in 7 days`) instead of opaque risk scores.
- **Honest boundaries:** UI features that require external infrastructure (such as outbound email/SMS dispatch or multi-user authentication) are explicitly labeled as local/development-state rather than simulated with non-functional controls.

---

## 3. Navigation Structure

SubGuard uses a fixed left sidebar on desktop (`#101828`, 256 px wide) that collapses into an accessible native `<dialog>` slide-over drawer on mobile and tablet screens, paired with a compact sticky top navigation bar.

| Route | Sidebar Item | Primary Purpose |
|---|---|---|
| `/` | **Overview** | Welcome summary, 5 KPI cards, security status, payment alerts, spending analytics chart, subscription overview, and recent transactions |
| `/transactions` | **Transactions** | Full searchable, sortable, filterable, and paginated statement ledger |
| `/subscriptions` | **Subscriptions** | All detected recurring mandates, billing-cycle breakdown, and upcoming renewal calendar |
| `/suspicious` | **Suspicious Payments** | Dedicated triage screen for unknown merchant jumps and suspected free-trial traps (with live badge count) |
| `/price-changes` | **Price Changes** | Exact percentage and rupee deltas for recurring charge increases with payment timelines (with live badge count) |
| `/essentials` | **Essential Payments** | Add, edit, and remove protected essential merchants stored in SQLite `essential_whitelist` |
| `/reports` | **Reports** | Audit-ready summary snapshot with working client-side CSV and JSON report exports |
| `/settings` | **Settings** | Read-only display of active detection thresholds (`config/settings.yaml`), API connection status, and synthetic dataset loaders |

The **top navigation bar** remains compact across all routes and provides:
- Active page title (and mobile menu toggle on smaller viewports).
- Global search input (`Search merchants or methods`) that filters tables or navigates to `/transactions` on `Enter`.
- Global date window selector (`Last 7 days`, `Last 30 days`, `Last 6 months`, `Last 1 year`).
- Unread notifications bell with live badge counter and interactive dropdown menu (`View`, `Mark reviewed`).
- Workspace profile avatar and bottom-sidebar `Account` / `Logout` controls.

---

## 4. Dashboard Components

The frontend separates API transport (`frontend/src/services/api.js`), exact formatting and CSV validation (`frontend/src/services/format.js`), and shared application state (`frontend/src/context/SecurityDataContext.jsx`) from reusable UI components in `frontend/src/components/`:

- **`Layout.jsx`** — Persistent desktop sidebar, mobile `<dialog>` navigation drawer, compact top bar, notification popover, and local session modal.
- **`ModalDialog.jsx`** — Accessible native `<dialog>` wrapper using `showModal()`, backdrop click dismissal, Escape handling, and scroll containment (`overscroll-behavior: contain`).
- **`ImportCsvModal.jsx`** — Drag-and-drop and file-browser CSV importer with client-side preview, interactive column mapping (`transaction_id`, `date`/`txn_date`, `merchant`, `amount`, `payment_method`/`payment_type`, `category`), row-level validation, privacy guarantee notice, and one-click synthetic dataset loaders (`clean` and `messy`).
- **`SubscriptionDetailModal.jsx`** — Drill-down modal opened from any subscription, alert, or transaction merchant row showing complete charge history, baseline vs. latest price delta, explanation text, and live actions (`Protect as Essential`, `Mark Reviewed`, `Mark for Review`).
- **`TransactionsTable.jsx`** — Reusable accessible semantic `<table>` supporting multi-column sorting (`aria-sort`, `Intl.Collator`, numeric paise sorting, ISO date sorting), search, classification filtering, pagination, and screen-reader sort announcements (`role="status"`).
- **`SpendingChart.jsx`** — Interactive Chart.js visualization switching between multi-series Line trend and Stacked Bar category breakdown across four time windows.
- **`StatusBadge.jsx` & `StatePanels.jsx`** — Consistent semantic status pills plus loading skeletons, retryable API error panels, and empty-workspace onboarding prompts.

---

## 5. Financial Summary Cards

Across the top of the **Overview** screen, five KPI cards summarize the active statement month and recurring mandate exposure from live backend data:

1. **Total monthly spending** — Exact integer-paise sum of all transactions in the selected (or latest) statement month (`₹19,533` across 18 charges in December 2026 in the demo dataset).
2. **Active subscriptions** — Count of detected non-essential recurring mandates (`4`), accompanied by the count of protected essential bills (`Plus 3 protected essential bills`).
3. **Upcoming renewals** — Recurring mandates and essential bills whose `next_expected_date` falls within the next 30 days (`7`).
4. **Suspicious payments** — Combined count of `trial_trap` and `suspicious` merchants (`2`) paired with an inline semantic status badge (`Needs review` or `All clear`).
5. **Potential monthly savings** — Estimated recurring savings (`₹858`) derived from flagged trap charges and price-hike deltas above earlier baselines.

---

## 6. Security Monitoring

Directly below the KPI strip sits the **Security Status** banner (`Your payment activity is being monitored.`). Its purpose is to communicate workspace coverage clearly while preserving strict honesty about capabilities:

- Displays total **Analyzed** transactions (`106`), **Safe** transactions (`92`), and transactions requiring **Attention** (`14`).
- Explicitly explains that rule-based analysis inspects uploaded CSV statements for stealth renewals, price increases, and free-trial traps, alerting the user for manual review without automatically blocking bank transactions.
- Links directly to the **Suspicious Payments** page for detailed triage:

![Suspicious Payments Monitor](screenshots/suspicious-payments.png)

On `/suspicious`, every flagged merchant displays:
- **Explainable review policy banner** reinforcing that unusual payment patterns are surfaced for inspection rather than labeled as proven fraud.
- **Triage summary metrics** separating total flagged merchants, trial-trap conversions, and unknown merchant jumps.
- **Per-merchant evidence cards** showing previous amount, current amount with exact percentage increase, last charged date, occurrence count, and the verbatim rule-engine explanation (`Why it was flagged`).
- **Live triage actions:** `Mark as safe` (marks the backing alert read via `PATCH /api/alerts/<id>`), `Mark for review` (re-opens the alert as unread), `Add to trusted merchants` (persists to `essential_whitelist` via `POST /api/whitelist` and re-runs `/api/analyze`), and `Payment history` (opens the drill-down modal).

---

## 7. Payment Alerts

The **Payment Alerts** panel on the Overview screen (and the top-bar notification dropdown) surfaces prioritized warnings and upcoming renewal reminders side-by-side with Spending Analytics:

- **High Priority (`Unexpected Price Increase` / `Free-Trial Trap`):** Highlights confirmed price jumps (such as Spotify rising from `₹119.00` to `₹179.00`, `+50.42%`) and tiny-charge trial conversions (`FocusCraft Pro`, `₹2.00` to `₹499.00` in 7 days).
- **Medium Priority (`Unknown Recurring Payment`):** Surfaces sharp unexplained jumps from unrecognized merchants (such as `ZyloSync App`, `₹99.00` to `₹299.00`, `+202.02%`).
- **Upcoming (`Subscription Renewal`):** Projects upcoming renewals (such as Netflix) from detected billing intervals.

Each alert card exposes the severity badge, merchant name, exact rupee amount, date, detection reason, `View details` (opening the merchant's full payment history), and `Mark as reviewed` (updating `is_read` in SQLite via `PATCH /api/alerts/<id>`).

---

## 8. Subscription Management

The **Subscriptions** page (`/subscriptions`) provides a dedicated view of every recurring mandate detected by `backend/engine/recurrence.py` and persisted to the `subscriptions` table.

![Subscription Management](screenshots/subscriptions.png)

Key capabilities:
- **Four mandate summary cards:** Total detected mandates (`7`, split between discretionary and protected essential bills), monthly discretionary subscription run rate (`₹1,126.00`), annual mandates detected, and projected yearly discretionary spend (`₹13,512`).
- **Cycle filter controls:** Filter detected mandates across `All cycles`, `Monthly`, `Yearly`, and `Other / Trial`.
- **Detected subscriptions table:** Shows merchant name, inferred category, billing cadence (`Monthly (~31d)`, `Weekly (~7d)`), current charge, exact percentage price change, transaction count, semantic status pill, and a `View` button opening the payment-history and price-timeline modal.
- **Renewal Calendar:** Lists upcoming renewals chronologically with projected next charge dates, status badges, and exact expected amounts.

---

## 9. Transaction Management

The **Transactions** page (`/transactions`) exposes the complete imported CSV ledger returned by `GET /api/transactions`, joined with each merchant's live security classification.

![Transactions Ledger](screenshots/transactions.png)

Key capabilities:
- **Ledger summary strip:** Total statement volume (`₹1,41,811.00` across 106 rows), protected essentials volume (`₹86,174.00`), and count of rows linked to flagged merchants (`14`).
- **Interactive data table:** Supports instant text filtering, classification filtering (`All classifications`, `Subscription`, `Essential`, `Regular`, `Suspicious`), ascending/descending sorting on every data column (`Transaction ID`, `Merchant`, `Date`, `Amount`, `Payment type`, `Classification`), and clean pagination.
- **Direct drill-down:** Clicking any merchant name opens the **Subscription & Merchant Detail** modal with that merchant's charge history.
- **Header actions:** Trigger `Re-analyze` (`GET /api/analyze`) or open `Import CSV` directly from the ledger.

---

## 10. Price Change Detection

The **Price Changes** page (`/price-changes`) focuses specifically on recurring merchants whose latest charge differs from their earlier median baseline (computed with exact `Decimal` arithmetic in `backend/engine/price_hike.py`).

![Price Change Monitor](screenshots/price-changes.png)

Key capabilities:
- **Price impact summary:** Count of recurring price increases detected, combined added monthly cost per billing cycle (`+₹757.00`), and total tracked variations (including tolerated utility swings).
- **Per-merchant price cards:** Each card highlights the merchant, status badge, date the price shift was first observed, an unmistakable red/green percentage badge (`+24850.00%`, `+202.02%`, `+50.42%`), three aligned comparison boxes (`Previous price`, `Current price`, `Net difference`), the detection explanation, and a chronological payment-history pill strip marking elevated charges in red.
- **`Full history` button:** Opens the complete transaction ledger and protection controls for that merchant.

---

## 11. Essential Payment Protection

The **Essential Payments** page (`/essentials`) prevents legitimate household bills—such as rent, electricity, Wi-Fi/broadband, water, gas, and EMIs—from generating false subscription-trap alerts.

![Essential Payment Protection](screenshots/essential-payments.png)

Key capabilities:
- **Add / Edit Essential Merchant form:** Enter any merchant name and assign an essential category (`Rent`, `Electricity`, `Wi-Fi & Broadband`, `Water Bills`, `Gas Bills`, `Insurance & EMI`, `Trusted Service`). Submitting calls `POST /api/whitelist`, normalizes the merchant name consistently with the detection engine, persists the entry in SQLite `essential_whitelist`, and automatically triggers `GET /api/analyze` so stale alerts clear immediately.
- **Active protected essential bills table:** Lists every recurring essential bill matched either by built-in keywords (`config/settings.yaml`) or by the user's custom whitelist, showing the exact match reason, latest bill amount, next due date, and `View` history action. Routine utility fluctuations up to 40% are automatically tolerated.
- **Your trusted whitelist panel:** Displays custom user-protected entries with their normalized key plus working **Edit** and **Remove** (`DELETE /api/whitelist/<id>`) controls.

---

## 12. Charts and Analytics

The **Spending Analytics** module (`frontend/src/components/SpendingChart.jsx`), powered by **Chart.js** and `react-chartjs-2`, sits prominently on the Overview screen (visible in the lower-right panel of [`dashboard-overview.png`](screenshots/dashboard-overview.png)):

- **Four distinct spending series:**
  - **Total spending** (`#635BFF`, solid line with subtle fill)
  - **Essential payments** (`#16A36A`, solid line)
  - **Subscriptions & recurring traps** (`#F59E0B`, solid line)
  - **Other spending** (`#64748B`, dashed line)
- **Interactive time-window toggle:** Switch seamlessly between `7 days`, `30 days`, `6 months`, and `1 year` (synchronized with the top navigation bar date filter).
- **Interactive chart mode toggle:** Switch between **Trend** (smooth multi-series line chart) and **Breakdown** (stacked bar chart splitting essential, subscription, and regular spending per period).
- **Exact rupee formatting:** Y-axis ticks and hover tooltips convert integer paise directly to Indian Rupee labels (`₹10,000`, `₹14,294.00`) without floating-point rounding drift.

---

## 13. Responsive Design

The layout adapts cleanly across desktop, tablet, and mobile screens with `overflow-x: clip` and zero horizontal page scroll:

- **Desktop (`>= 1024px`):** Fixed 256 px left sidebar, 5-column KPI strip, side-by-side Payment Alerts + Spending Analytics, and wide multi-column tables.
- **Tablet (`640px – 1023px`):** Collapsible sidebar drawer, 2-column KPI grid, and vertically stacked analytics and calendar cards.
- **Mobile (`390 × 844`):** Compact top bar with menu button, single-column stacked KPI cards, touch-friendly buttons (`min-h-[40px]`), and horizontally scrollable table regions (`overflow-x-auto`) contained inside cards.

![Mobile Dashboard](screenshots/mobile-dashboard.png)

*Captured at mobile `390 × 844` viewport (`scrollWidth: 390px`, zero horizontal overflow).*

---

## 14. Screenshot Gallery

All seven screenshots below were captured directly from the running React + Flask application backed by the synthetic `data/sample/transactions_clean.csv` dataset, with zero console errors, zero failed network requests, and zero horizontal overflow.

| View | Viewport | File |
|---|---|---|
| Main Dashboard Overview | `1440 × 900` | [`docs/screenshots/dashboard-overview.png`](screenshots/dashboard-overview.png) |
| Transactions Ledger | `1440 × 900` | [`docs/screenshots/transactions.png`](screenshots/transactions.png) |
| Subscription Management & Calendar | `1440 × 900` | [`docs/screenshots/subscriptions.png`](screenshots/subscriptions.png) |
| Suspicious Payment Monitor | `1440 × 900` | [`docs/screenshots/suspicious-payments.png`](screenshots/suspicious-payments.png) |
| Price Change Monitor | `1440 × 900` | [`docs/screenshots/price-changes.png`](screenshots/price-changes.png) |
| Essential Payment Protection | `1440 × 900` | [`docs/screenshots/essential-payments.png`](screenshots/essential-payments.png) |
| Mobile Dashboard Overview | `390 × 844` | [`docs/screenshots/mobile-dashboard.png`](screenshots/mobile-dashboard.png) |

### Related Documentation

- [System Architecture](architecture.md)
- [Current Limitations](limitations.md)
- [90-Second Demo Script](demo_script.md)
- [Validation Report](VALIDATION_REPORT.md)
- [Test Report](TEST_REPORT.md)
- [Commands Guide](COMMANDS_GUIDE.md)
