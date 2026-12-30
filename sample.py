"""Generate the three fictional input feeds. Refuse to replace existing data."""

import csv
from datetime import date, timedelta
from pathlib import Path
from random import Random
import argparse


def generate(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rng = Random(824)
    jobs = [["booking", "pickup", "zone", "van", "status", "quote_gbp"]]
    bills = [["invoice", "booking", "charge_gbp"]]
    cash = [["receipt", "booking", "paid_gbp"]]

    def gbp(n):
        return f"{n // 100}.{n % 100:02}"

    def pay(job, n):
        cash.append([f"P{len(cash):05}", job, gbp(n)])

    for day in range(84):
        dt = date(2026, 9, 7) + timedelta(days=day)
        for _ in range(rng.randint(7, 15) + int(day % 7 >= 4) * 6 + day // 25):
            key = f"V{len(jobs):05}"
            zone = rng.choices(
                ["North", "South", "East", "West", "Central"], [18, 25, 22, 14, 21]
            )[0]
            van = rng.choices(["Compact", "Standard", "Luton"], [4, 5, 2])[0]
            state = (
                rng.choices(["Completed", "Cancelled", "Scheduled"], [85, 9, 6])[0]
                if day >= 77
                else rng.choices(["Completed", "Cancelled"], [92, 8])[0]
            )
            if day >= 82:
                state = "Scheduled"
            quote = {"Compact": 4500, "Standard": 7000, "Luton": 10500}[
                van
            ] + rng.randint(0, 22) * 250
            jobs.append(
                [
                    key,
                    dt.isoformat(),
                    zone if day % 9 else " " + zone.lower() + " ",
                    van,
                    state,
                    gbp(quote),
                ]
            )
            if state == "Cancelled":
                continue
            if state == "Scheduled":
                if rng.random() < 0.7:
                    pay(key, quote // 5)
                continue
            amount = quote + rng.choice([0, 0, 0, 0, 1250, 2000, -500])
            if rng.random() < 0.015:
                continue
            bills.append([f"I{len(bills):05}", key, gbp(amount)])
            chance = rng.random()
            if chance < 0.035:
                continue
            if chance < (0.27 if zone == "East" else 0.13):
                pay(key, quote // 5)
            elif chance < 0.6:
                pay(key, quote // 5)
                pay(key, amount - quote // 5)
            else:
                pay(key, amount)
    # Deliberate data quality fixtures, kept separate from operational exceptions.
    jobs.extend(
        [
            jobs[1],
            ["V99001", "2026-11-31", "East", "Luton", "Completed", "80.00"],
            ["V99002", "2026-10-14", "Mars", "Luton", "Completed", "80.00"],
        ]
    )
    bills.extend(
        [bills[1], ["I99001", "V99999", "50.00"], ["I99002", bills[1][1], "19.99"]]
    )
    cash.extend(
        [
            cash[1],
            ["P99001", "V99999", "25.00"],
            ["P99002", cash[1][1], "-1.50"],
            ["P99003", cash[1][1], "20.555"],
        ]
    )
    files = {"bookings": jobs, "invoices": bills, "payments": cash}
    if any((folder / (k + ".csv")).exists() for k in files):
        raise FileExistsError("Choose an empty input directory")
    for name, rows in files.items():
        with (folder / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    generate(cli.parse_args().folder)
