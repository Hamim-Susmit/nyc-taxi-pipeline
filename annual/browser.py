"""Check the static dashboard from a fresh local server in CI."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright, expect

server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory="public"))
Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width":1440, "height":1100})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{server.server_port}")
    expect(page.locator("#geo path")).to_have_count(263)
    expect(page.locator("strong").first).to_have_text("39,712,988")
    page.locator("summary").click()
    expect(page.get_by_text("Power BI project",exact=True)).to_be_visible()
    page.locator("summary").click()
    page.screenshot(path="zones.png",full_page=True)
    page.select_option("#month","1")
    expect(page.locator("strong").first).to_have_text("2,869,979")
    page.select_option("#metric","dropoffs")
    page.select_option("#search","132")
    expect(page.locator("#detail")).to_contain_text("JFK")
    page.click("#zoom")
    page.click("#reset")
    page.click("#predict")
    expect(page.locator("#chart circle")).to_have_count(31)
    expect(page.locator("#kpis")).to_contain_text("12,740")
    page.screenshot(path="forecast.png",full_page=True)
    page.set_viewport_size({"width":390,"height":850})
    page.click("#explore")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors
    browser.close()
server.shutdown()
