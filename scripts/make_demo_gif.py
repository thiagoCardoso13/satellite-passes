"""Record docs/demo.gif from a running instance (needs playwright, pillow and Google Chrome)."""

import io
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8091"
frames, durations = [], []


def shot(page, milliseconds):
    page.wait_for_timeout(1200)
    image = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    frames.append(image.resize((900, 675), Image.LANCZOS))
    durations.append(milliseconds)


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1100, "height": 825}, locale="en-GB")
    page.goto(URL)
    page.wait_for_selector("#passes tr")
    shot(page, 2000)
    for index in (1, 2):
        page.locator("#passes tr").nth(index).click()
        shot(page, 1500)
    page.check("#visible")
    page.click("button[type=submit]")
    shot(page, 2500)
    page.locator("#map").scroll_into_view_if_needed()
    shot(page, 2500)
    page.select_option("#satellite", label="HST")
    page.uncheck("#visible")
    page.click("button[type=submit]")
    shot(page, 2500)
    page.set_viewport_size({"width": 375, "height": 800})
    page.reload()
    page.wait_for_selector("#passes tr")
    print("mobile horizontal overflow:", page.evaluate("document.body.scrollWidth - innerWidth"))
    page.screenshot(path="mobile.png")
    browser.close()

frames[0].save(
    "docs/demo.gif", save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True
)
