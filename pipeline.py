"""Offline full refresh for the synthetic van booking portfolio."""

import argparse, csv, hashlib, io, json, re, sqlite3, tempfile
from datetime import date
from pathlib import Path
from contextlib import closing

ROOT = Path(__file__).resolve().parent
FEEDS = {
    "bookings": ("booking", "booking,pickup,zone,van,status,quote_gbp"),
    "invoices": ("invoice", "invoice,booking,charge_gbp"),
    "payments": ("payment", "receipt,booking,paid_gbp"),
}


def pence(value):
    if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,2})?", value):
        raise ValueError("Invalid GBP amount")
    pounds, _, fraction = value.partition(".")
    result = int(pounds) * 100 + int(fraction.ljust(2, "0"))
    if result == 0:
        raise ValueError("Zero amount")
    return result


def normalise(table, raw, db):
    key, *fields, amount = [v.strip() for v in raw]
    prefix = {"booking": "V", "invoice": "I", "payment": "P"}[table]
    if not re.fullmatch(prefix + "[0-9]{5}", key):
        raise ValueError("Invalid ID")
    cost = pence(amount)
    if table == "booking":
        dt, zone, van, status = fields
        try:
            dt = date.fromisoformat(dt).isoformat()
        except ValueError:
            raise ValueError("Invalid pickup date") from None
        zone, van, status = map(str.title, (zone, van, status))
        if zone not in ("Central", "East", "West", "North", "South"):
            raise ValueError("Unknown zone")
        if van not in ("Compact", "Standard", "Luton"):
            raise ValueError("Unknown van class")
        if status not in ("Completed", "Scheduled", "Cancelled"):
            raise ValueError("Unknown status")
        fields = [dt, zone, van, status]
    else:
        parent = db.execute("SELECT status FROM booking WHERE id=?", fields).fetchone()
        if parent is None:
            raise ValueError("Unknown booking")
        if table == "invoice" and parent[0] != "Completed":
            raise ValueError("Job incomplete")
    return (key, *fields, cost), raw[:-1] != [key, *fields] or amount != raw[-1]


def load(db, folder):
    db.row_factory = sqlite3.Row
    db.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf8"))
    with db:
        for name, (table, header) in FEEDS.items():
            source = (folder / (name + ".csv")).read_bytes()
            rows = csv.reader(io.StringIO(source.decode("utf-8-sig")), strict=True)
            if next(rows, None) != header.split(","):
                raise ValueError("Bad columns in " + name)
            total = accepted = changed = 0
            for raw in rows:
                total += 1
                try:
                    if len(raw) != len(header.split(",")):
                        raise ValueError("Column count")
                    values, edited = normalise(table, raw, db)
                    prev = db.execute(
                        f"SELECT * FROM {table} WHERE id=?", (values[0],)
                    ).fetchone()
                    if prev:
                        if tuple(prev) == values:
                            db.execute(
                                "INSERT INTO audit VALUES (?,?,'Duplicate','Repeated ID and values')",
                                (name, rows.line_num),
                            )
                            continue
                        raise ValueError("Conflicting ID")
                    if (
                        table == "invoice"
                        and db.execute(
                            "SELECT 1 FROM invoice WHERE booking=?", (values[1],)
                        ).fetchone()
                    ):
                        raise ValueError("Second invoice")
                    placeholders = ",".join("?" for _ in values)
                    db.execute(f"INSERT INTO {table} VALUES ({placeholders})", values)
                    accepted += 1
                    changed += edited
                except ValueError as e:
                    db.execute(
                        "INSERT INTO audit VALUES (?,?,'Rejected',?)",
                        (name, rows.line_num, str(e)),
                    )
            if not accepted:
                raise ValueError("Empty or invalid feed: " + name)
            db.execute(
                "INSERT INTO manifest VALUES (?,?,?,?,?)",
                (name, hashlib.sha256(source).hexdigest(), total, accepted, changed),
            )
    db.executescript((ROOT / "sql/reports.sql").read_text(encoding="utf8"))
    validate(db)


def validate(db):
    row = db.execute("SELECT * FROM reconciliation").fetchone()

    def value(query):
        return db.execute(query).fetchone()[0]

    checks = [
        row["bookings"] == value("SELECT count(*) FROM booking"),
        row["billed"]
        == value("SELECT sum(charge) FROM invoice")
        == row["applied"] + row["outstanding"],
        row["receipts"]
        == value("SELECT sum(paid) FROM payment")
        == row["applied"] + row["unapplied"],
        value("SELECT sum(received-accepted) FROM manifest")
        == value("SELECT count(*) FROM audit"),
        db.execute("PRAGMA foreign_key_check").fetchone() is None,
    ]
    if not all(checks):
        raise RuntimeError("Reconciliation failed")


def snapshot(db):
    def rows(query):
        return [dict(r) for r in db.execute(query)]

    return dict(
        jobs=rows("SELECT * FROM ledger ORDER BY pickup DESC,id"),
        audit=rows("SELECT * FROM audit ORDER BY feed,line"),
        feeds=rows("SELECT * FROM manifest ORDER BY feed"),
        risk=rows("SELECT * FROM join_risk")[0],
        summary=rows("SELECT * FROM reconciliation")[0],
    )


def build(folder, output):
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        work = Path(tmp)
        with closing(sqlite3.connect(work / "ledger.sqlite")) as db:
            load(db, folder)
            data = snapshot(db)
        html = (ROOT / "web/dashboard.html").read_text(encoding="utf8")
        html = html.replace("/*STYLE*/", (ROOT / "web/style.css").read_text()).replace(
            "/*APP*/", (ROOT / "web/app.js").read_text(encoding="utf8")
        )
        html = html.replace(
            "/*SNAPSHOT*/",
            json.dumps(data, separators=(",", ":")).replace("<", r"\u003c"),
        )
        (work / "dashboard.html").write_text(html, encoding="utf8")
        for f in ("ledger.sqlite", "dashboard.html"):
            (work / f).replace(output / f)
    return data["summary"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--inputs", type=Path, default=ROOT / "data")
    cli.add_argument("--out", type=Path, default=ROOT / "build")
    opt = cli.parse_args()
    print(json.dumps(build(opt.inputs, opt.out), indent=2))
