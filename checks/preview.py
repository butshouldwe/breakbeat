"""Writes docs/preview.png, the picture for link previews and the README: 1200 by 630 pixels.

It is a capture of docs/last_seat.html as the page opens, at the step that breaks the rule.
Needs Playwright for Python. Run it from the repository, after build.sh, when that page changes:
    python3 checks/preview.py
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

PAGE, PICTURE = Path("docs/last_seat.html"), Path("docs/preview.png")
# 1.2 makes the text larger, so that it can be read in a small preview.
WIDTH, HEIGHT, SCALE = 1000, 525, 1.2

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    tab = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=SCALE, color_scheme="light", reduced_motion="reduce")
    tab.goto(PAGE.resolve().as_uri())
    # The verdict is at the top of the picture, and the failing run ends inside it.
    end = tab.evaluate("scrollTo(0, document.getElementById('verdict').getBoundingClientRect().top - 28); document.querySelector('.track').getBoundingClientRect().bottom")
    assert end <= HEIGHT, f"the run ends at {end}, below the picture"
    tab.screenshot(path=PICTURE)
    browser.close()
size = PICTURE.stat().st_size
assert size < 300_000, f"{PICTURE} has {size} bytes"
print(f"{PICTURE}: {size} bytes")
