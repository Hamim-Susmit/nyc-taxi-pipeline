"""No login, cookies or CI credentials needed."""
import csv
import json
import os
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect

url = "https://nyc-taxi-intelligence-2024.ishan-ahmed.chatgpt.site/"
def read(path):
    with urlopen(url + path, timeout=45) as res:
        assert res.status == 200 and not res.headers.get("x-snapshot")
        return res.read().decode()

health = json.loads(read("health.json"))
assert health["store"] == "D1" and health["status"] == "ok"
data = json.loads(read("data.json"))
assert len(data["daily"]) == 366 and len(data["areas"]) == 263
assert data["stats"]["trips"] == 39712988
for path, n in [("daily.csv",366), ("sources.csv",12), ("zones.csv",3137)]:
    assert len(list(csv.DictReader(read(path).splitlines()))) == n
print("Anonymous read passed", health)
if os.getenv("GITHUB_EVENT_NAME") == "schedule":
    run = json.load(urlopen("https://api.github.com/repos/Hamim-Susmit/nyc-taxi-pipeline/actions/runs/" + str(health["run"]),timeout=30))
    from datetime import datetime
    age = time.time() - datetime.fromisoformat(run["created_at"]).timestamp()
    assert health["synced"] and run["conclusion"] == "success" and age < 9*86400
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (1440,390):
        page = browser.new_page(viewport={"width":width,"height":900})
        page.goto(url, timeout=60000)
        expect(page.locator("#geo path")).to_have_count(263,timeout=30000)
        page.locator("summary").click()
        expect(page.get_by_text("Power BI project",exact=True)).to_be_visible()
        page.locator("#predict").click()
        expect(page.locator("#chart circle")).to_have_count(31)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.close()
    browser.close()
