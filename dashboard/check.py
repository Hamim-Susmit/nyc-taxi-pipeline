"""Browser acceptance checks against the live Compose services."""
import csv
import json
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

url = "http://127.0.0.1:8090"
with urlopen(url + "/days") as response:
    days = json.load(response)
expected = json.loads(Path("report.json").read_text())
assert len(days) == 31
assert sum(d["trips"] for d in days) == expected["quality"]["accepted"]
assert sum(d["cents"] for d in days) == 7847889471
assert all(sum(d["hours"].values()) == d["trips"] for d in days)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1360, "height": 1100})
    page.goto(url)
    cards = page.locator("strong")
    expect(cards).to_have_text(["2,869,979", "$78,478,894.71", "$27.34", "18:00"])
    expect(page.locator(".cell")).to_have_count(168)
    page.screenshot(path="demand.png", full_page=True)
    expect(page.locator(".band")).to_have_count(5)
    expect(page.locator("#curve circle")).to_have_count(48)
    print("Distance insight", page.locator("#insight").inner_text())
    page.locator("#patterns").screenshot(path="patterns.png")
    for mode, count in (("Weekdays", 23), ("Weekends", 8)):
        page.get_by_text(mode, exact=True).click()
        expect(page.locator(".bar")).to_have_count(count)
        print(mode, cards.all_inner_texts(), page.locator("#status").inner_text())
    page.locator("#metric").select_option("cents")
    expect(page.locator("#peak")).to_contain_text("$")
    expect(page.locator(".cell")).to_have_count(48)
    with page.expect_download() as pending:
        page.locator("#csv").click()
    with pending.value.path().open() as fp:
        rows = list(csv.DictReader(fp))
    from datetime import date
    assert len(rows) == 8 and all(date.fromisoformat(r["date"]).weekday() >= 5 for r in rows)
    assert sum(int(r["trips"]) for r in rows) == int(cards.first.inner_text().replace(",", ""))
    expect(page.locator("#scope")).to_contain_text("733,981")
    with page.expect_download() as mix_download:
        page.locator("#exportMix").click()
    with mix_download.value.path().open() as fp:
        bands = list(csv.DictReader(fp))
    assert len(bands) == 5 and sum(int(b["trips"]) for b in bands) == 733981
    page.set_viewport_size({"width": 390, "height": 840})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.context.set_offline(True)
    page.goto(Path("taxi-explorer.html").resolve().as_uri())
    expect(page.locator("#scope")).to_contain_text("2,869,979")
    page.locator("#filters button").nth(1).click()
    expect(page.locator("#scope")).to_contain_text("2,135,998")
    browser.close()
