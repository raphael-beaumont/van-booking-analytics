"""Optional Chromium checks after python pipeline.py."""

import os, sqlite3, csv
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
db = sqlite3.connect(root / "build/ledger.sqlite")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
    page = b.new_page(viewport=dict(width=1380, height=1080))
    page.set_default_timeout(4000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((root / "build/dashboard.html").as_uri())
    page.wait_for_selector(".cards")
    page.screenshot(path=root / "docs/overview.png")
    assert "£47,612.50" in page.inner_text(".callout")
    assert page.locator(".col").count() == 12

    def exported():
        with page.expect_download() as download:
            page.click("#export")
        with download.value.path().open() as f:
            return list(csv.DictReader(f))

    page.click(".zone[data-zone=East]")
    assert page.input_value("#state") == "Open invoices"
    rows = exported()
    assert (
        len(rows)
        == db.execute(
            "SELECT count(*) FROM ledger WHERE zone='East' AND balance>0"
        ).fetchone()[0]
    )
    assert sum(round(float(r["Outstanding GBP"]) * 100) for r in rows) == 533450
    page.click("#next")
    page.fill("#search", "V00000")
    assert "No matches" in page.inner_text("#grid")
    page.click("#clear")
    page.click("[data-tab=overview]")
    page.select_option("#period", "2026-10")
    page.select_option("#van", "Standard")
    page.select_option("#zone", "North")
    assert (
        len(exported())
        == db.execute(
            "SELECT count(*) FROM ledger WHERE van='Standard' AND zone='North' AND pickup LIKE '2026-10-%'"
        ).fetchone()[0]
    )
    page.click("#split")
    assert all(int(x["Receipt count"]) > 1 for x in exported())
    page.click("[data-tab=quality]")
    assert len(exported()) == 10
    page.screenshot(path=root / "docs/audit.png")
    page.set_viewport_size(dict(width=375, height=810))
    for view in ["quality", "ledger", "overview"]:
        page.click("[data-tab=" + view + "]")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.click("#clear")
    page.screenshot(path=root / "build/mobile.png", full_page=True)
    assert not errors, errors
    b.close()
print("Browser checks passed")
