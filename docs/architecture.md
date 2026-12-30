# Data flow and checks

```mermaid
flowchart TD
  B[Bookings CSV] --> P[Python validation]
  I[Invoices CSV] --> P
  R[Payments CSV] --> P
  P --> A[Import manifest and audit]
  P --> S[SQLite tables]
  S --> L[One row per booking]
  L --> V[SQL reports and reconciliation]
  A --> D[Offline dashboard]
  V --> D
  L --> D
```

## Import contract

[The loader](../pipeline.py) reads UTF-8 files in dependency order. The header and column order must match the [sample files](../data). Each manifest entry records the source SHA-256 digest, rows received, rows accepted and how many accepted rows needed normalisation.

Whitespace and category casing are normalised. Money must be positive with at most two decimal places. The parser converts decimal strings directly to integer pence. The first valid ID wins. Identical repeats are duplicates and conflicting repeats are rejected. Audit entries identify the feed, CSV line and reason.

The fixture contains 3,998 input records. Of the 3,988 accepted records, 164 required normalisation. Three duplicates and seven rejected records account for the remainder.

![Import audit showing source counts and exception reasons](audit.png)

## Reporting rules

- One booking can have zero or one invoice and any number of receipts. Only completed jobs can be invoiced.
- Applied payments are capped at the invoice amount. Excess payments and deposits without an invoice remain unapplied.
- The loader checks that invoices equal applied payments plus outstanding balances, and receipts equal applied payments plus unapplied cash. It also checks row counts and foreign keys.
- Weeks start on Monday and group bookings by pickup date. There are no payment timestamps, so the weekly chart cannot measure cash flow by receipt date.
- The simulation excludes refunds, credit notes and multiple invoices per job. All amounts are GBP. East has a deliberately higher risk of unpaid balances.

## Rebuild and test

Run from the repository root. Choose a new directory for the sample files.

```sh
python sample.py new-data
python pipeline.py --inputs new-data --out new-build
```

Each run builds a fresh database and HTML snapshot in a temporary directory. Bad headers, feeds with no valid records or failed reconciliation stop publication. Each output file is replaced separately. A crash between replacements can leave mismatched files, so rerun the build after an interruption.

The optional [browser test](../tests/browser.py) checks the default build against SQLite and refreshes the screenshots.

```sh
python pipeline.py
python -m pip install playwright
python -m playwright install chromium
python tests/browser.py
```

The HTML embeds the full ledger. Filters affect display and export only. Keep the public demo limited to synthetic records.
