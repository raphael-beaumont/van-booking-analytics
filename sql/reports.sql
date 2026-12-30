-- 1. Reconciliation across independent invoice and receipt feeds.
CREATE VIEW reconciliation AS
SELECT count(*) AS bookings, sum(status='Completed') AS completed,
  coalesce(sum(charge),0) AS billed, sum(paid) AS receipts, sum(applied) AS applied,
  coalesce(sum(balance),0) AS outstanding, sum(unapplied) AS unapplied,
  sum(state='Unbilled') AS unbilled FROM ledger;

-- 2. Quantify the error caused by a naive join. For demonstration only.
CREATE VIEW join_risk AS
SELECT (SELECT coalesce(sum(charge),0) FROM invoice LEFT JOIN payment USING(booking)) AS naive,
 billed AS actual FROM reconciliation;

-- 3. Compare pickup cohorts. Receipt dates are unavailable.
CREATE VIEW weekly AS
WITH cohorts AS (
 SELECT week,count(*) trips,sum(status='Completed') completed,
        coalesce(sum(charge),0) billed,sum(applied) applied
 FROM ledger GROUP BY week)
SELECT *,billed-lag(billed) OVER (ORDER BY week) AS change_pence FROM cohorts;

-- 4. Find which zones account for the largest amounts outstanding.
CREATE VIEW exposure AS
WITH totals AS (
 SELECT zone,coalesce(sum(balance),0) due FROM ledger GROUP BY zone)
SELECT zone,due,dense_rank() OVER (ORDER BY due DESC) AS priority,
 round(100.0*due/nullif(sum(due) OVER (),0),2) AS share_pct FROM totals;

-- 5. Limit quote comparisons to jobs with known invoices.
CREATE VIEW quote_variance AS
SELECT van,count(*) invoiced, sum(charge-quote) net_change,
 round(100.0*sum(charge>quote)/count(*),2) above_quote_pct
FROM ledger WHERE charge IS NOT NULL GROUP BY van;

-- 6. Bookings requiring investigation, including cash with no invoice.
CREATE VIEW exceptions AS
SELECT id,zone,pickup,state,charge,paid,balance,unapplied FROM ledger
WHERE state IN ('Partial','Unpaid','Unbilled','Overpaid')
   OR (status='Cancelled' AND paid>0);

-- 7. Verify that a split payment has the same effect as one full payment.
CREATE VIEW settlement_mix AS
SELECT CASE WHEN parts>1 THEN 'Split' ELSE 'Single' END payment_type,
count(*) jobs,sum(applied) applied,sum(balance) due
FROM ledger WHERE charge IS NOT NULL AND parts>0 GROUP BY 1;
