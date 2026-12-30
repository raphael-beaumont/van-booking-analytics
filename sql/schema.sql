PRAGMA foreign_keys = ON;
CREATE TABLE booking (
  id TEXT PRIMARY KEY, pickup TEXT NOT NULL,
  zone TEXT NOT NULL CHECK(zone IN ('North','South','East','West','Central')),
  van TEXT NOT NULL CHECK(van IN ('Compact','Standard','Luton')),
  status TEXT NOT NULL CHECK(status IN ('Completed','Cancelled','Scheduled')),
  quote INTEGER NOT NULL CHECK(quote > 0)
) STRICT;
CREATE TABLE invoice (
  id TEXT PRIMARY KEY, booking TEXT NOT NULL UNIQUE REFERENCES booking(id),
  charge INTEGER NOT NULL CHECK(charge > 0)
) STRICT;
CREATE TABLE payment (
  id TEXT PRIMARY KEY, booking TEXT NOT NULL REFERENCES booking(id),
  paid INTEGER NOT NULL CHECK(paid > 0)
) STRICT;
CREATE INDEX payment_booking ON payment(booking);
CREATE INDEX booking_pickup ON booking(pickup,zone);
CREATE TABLE audit (
  feed TEXT, line INTEGER, outcome TEXT, reason TEXT,
  PRIMARY KEY(feed,line)
) STRICT;
CREATE TABLE manifest (
  feed TEXT PRIMARY KEY, digest TEXT NOT NULL, received INTEGER, accepted INTEGER, normalised INTEGER
) STRICT;

-- Reduce the many-side to one row per booking before combining monetary facts.
CREATE VIEW ledger AS
WITH receipts AS (
  SELECT booking, sum(paid) paid, count(*) parts FROM payment GROUP BY booking
)
SELECT b.*,date(b.pickup,'-6 days','weekday 1') AS week,
  i.charge,coalesce(r.paid,0) paid,coalesce(r.parts,0) parts,
  CASE WHEN i.charge IS NOT NULL THEN max(i.charge-coalesce(r.paid,0),0) END AS balance,
  CASE WHEN i.charge IS NOT NULL THEN min(i.charge,coalesce(r.paid,0)) ELSE 0 END AS applied,
  CASE WHEN i.charge IS NOT NULL THEN max(coalesce(r.paid,0)-i.charge,0)
       ELSE coalesce(r.paid,0) END AS unapplied,
  CASE WHEN b.status!='Completed' THEN b.status
       WHEN i.id IS NULL THEN 'Unbilled'
       WHEN r.paid>i.charge THEN 'Overpaid'
       WHEN r.paid=i.charge THEN 'Settled'
       WHEN r.paid IS NULL THEN 'Unpaid'
       ELSE 'Partial' END AS state
FROM booking b LEFT JOIN invoice i ON i.booking=b.id
LEFT JOIN receipts r ON r.booking=b.id;
