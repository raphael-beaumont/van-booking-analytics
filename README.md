# Dispatch Ledger

**How much is still owed on van bookings?** A customer might pay a deposit and then a balance. Join the invoice directly to those two receipts and the invoice appears twice. On this synthetic dataset that mistake turns £108,235 of invoices into £155,847.50.

[Download the interactive dashboard](https://github.com/raphael-beaumont/van-booking-analytics/raw/refs/heads/main/dashboard.html) · [Explore the SQL](sql/reports.sql) · [Architecture and assumptions](docs/architecture.md)

Save the HTML file and open it in a browser. It runs offline. Filter by zone, inspect individual bookings and export the filtered records as CSV.

![Dispatch Ledger dashboard with weekly billing and outstanding balances](docs/overview.png)

## Follow the money

The sample covers 1,289 fictional bookings over 12 weeks. The [ledger view](sql/schema.sql) sums receipts by booking before joining them to invoices. Each booking appears once, even when it has no invoice or several payments.

| Check | Reconciled amount |
| --- | ---: |
| Invoices | £108,235.00 |
| Payments applied to invoices | £93,585.50 |
| Outstanding balance | £14,649.50 |
| Receipts awaiting allocation | £542.50 |
| Total receipts | £94,128.00 |

Of 1,134 completed jobs, 24 still need an invoice. They have no known balance yet. East accounts for £5,334.50 of outstanding balances, a pattern deliberately built into the [sample generator](sample.py) to test the dashboard.

## Reproduce the results

Use Python 3.11+ with SQLite 3.37+ from the repository root. The pipeline uses the Python standard library.

```sh
python pipeline.py
python -m unittest discover -s tests -v
```

Open `build/dashboard.html` or query `build/ledger.sqlite` in a SQLite client.

```sql
SELECT (naive - actual) / 100.0 AS overstatement_gbp FROM join_risk;
SELECT zone, due / 100.0 AS due_gbp, share_pct FROM exposure ORDER BY priority;
SELECT feed, reason, count(*) AS rows FROM audit GROUP BY feed, reason;
```

To regenerate the fixtures in a new directory and run the optional browser checks against the default build, see [testing and data flow](docs/architecture.md).

## Project background

The starting point was a two-person university database project. I proposed the booking concept, helped define requirements and attributes, reviewed the entity relationships and contributed to the SQL schema. This portfolio extension uses a new reporting schema, fictional data and an AI-assisted implementation of the pipeline, dashboard and tests.
