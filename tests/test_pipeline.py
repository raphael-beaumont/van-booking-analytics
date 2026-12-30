import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline import ROOT, build, load, pence, snapshot, validate
from sample import generate


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        load(self.db, ROOT / "data")

    def test_money(self):
        self.assertEqual(pence("14.9"), 1490)
        for bad in ["0", "1.005", "-1", "1e3", "£1", "", "NaN"]:
            with self.assertRaises(ValueError):
                pence(bad)

    def test_one_row_per_job(self):
        s = snapshot(self.db)
        self.assertEqual(len(set(j["id"] for j in s["jobs"])), 1289)
        self.assertEqual(len(s["jobs"]), 1289)
        self.assertEqual(s["risk"], dict(naive=15584750, actual=10823500))
        self.assertEqual(
            s["summary"],
            dict(
                bookings=1289,
                completed=1134,
                billed=10823500,
                receipts=9412800,
                applied=9358550,
                outstanding=1464950,
                unapplied=54250,
                unbilled=24,
            ),
        )

    def test_quality(self):
        s = snapshot(self.db)
        self.assertEqual(sum(x["normalised"] for x in s["feeds"]), 164)
        self.assertEqual(sum(x["outcome"] == "Duplicate" for x in s["audit"]), 3)
        self.assertEqual(sum(x["outcome"] == "Rejected" for x in s["audit"]), 7)
        self.assertIn("Unknown booking", [x["reason"] for x in s["audit"]])

    def test_extra_receipt(self):
        job = self.db.execute(
            "SELECT id FROM ledger WHERE state='Settled' LIMIT 1"
        ).fetchone()[0]
        self.db.execute("INSERT INTO payment VALUES ('P99999',?,1500)", (job,))
        r = self.db.execute("SELECT * FROM ledger WHERE id=?", (job,)).fetchone()
        self.assertEqual(
            (r["state"], r["balance"], r["unapplied"], r["applied"]),
            ("Overpaid", 0, 1500, r["charge"]),
        )
        validate(self.db)

    def test_deposit(self):
        deposits = self.db.execute(
            "SELECT * FROM ledger WHERE charge IS NULL AND paid>0"
        ).fetchall()
        self.assertTrue(deposits)
        for r in deposits:
            self.assertEqual(
                (r["balance"], r["applied"], r["unapplied"]), (None, 0, r["paid"])
            )

    def test_reports(self):
        for view in [
            "weekly",
            "exposure",
            "quote_variance",
            "exceptions",
            "settlement_mix",
        ]:
            self.assertTrue(self.db.execute("SELECT * FROM " + view).fetchall())
        self.assertEqual(
            self.db.execute("SELECT due FROM exposure WHERE zone='East'").fetchone()[0],
            533450,
        )

    def test_rebuild_and_bad_header(self):
        with TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "data", Path(tmp) / "out"
            generate(src)
            for f in src.glob("*.csv"):
                self.assertEqual(f.read_bytes(), (ROOT / "data" / f.name).read_bytes())
            build(src, out)
            before = {f: f.read_bytes() for f in out.iterdir()}
            build(src, out)
            self.assertEqual(
                (out / "dashboard.html").read_bytes(), before[out / "dashboard.html"]
            )
            (src / "payments.csv").write_text("wrong\n")
            with self.assertRaisesRegex(ValueError, "Bad columns"):
                build(src, out)
            self.assertEqual(before, {f: f.read_bytes() for f in out.iterdir()})
