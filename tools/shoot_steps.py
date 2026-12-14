#!/usr/bin/env python3
"""Screenshot every step of the testimonial flow by driving the real UI.

Run with: /workspace/.venv-pw/bin/python tools/shoot_steps.py

Uses ?demo=1 (EXAMPLE data, nothing is ever posted) plus a personal link (dev and name).
Nothing is tapped except Continue and the consent box, so every shot shows the
pre-ticked defaults exactly as a client sees them.
Mobile shots: 390x844 at 2x with a mobile user agent and touch.
Desktop shots: 1280x800 for the first step and the thank-you screen.
The link builder is captured too (desktop, EXAMPLE names).
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
PARAMS = "?demo=1&dev=Example%20Developer&name=Sara%20Example&ref=rayan"
URL = (ROOT / "index.html").as_uri() + PARAMS
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def settle(page, ms=650):
    page.wait_for_timeout(ms)


def press(page, selector, mobile):
    loc = page.locator(selector)
    loc.scroll_into_view_if_needed()
    loc.tap() if mobile else loc.click()


def run(page, mobile, shots, errors):
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL, wait_until="domcontentloaded")
    page.wait_for_function("window.InvespyCard && document.fonts.status === 'loaded'")
    settle(page, 900)

    def shot(name):
        if name in shots:
            page.evaluate("window.scrollTo(0, 0)")
            settle(page, 250)
            page.screenshot(path=str(OUT / shots[name]))
            print(OUT / shots[name])

    # Step 1: rating. This is the landing screen: 5 stars are already selected.
    shot("rating")
    press(page, "#next", mobile)
    settle(page)

    # Step 2: results
    shot("results")
    press(page, "#next", mobile)
    settle(page)

    # Step 3: liked
    shot("liked")
    press(page, "#next", mobile)
    settle(page)

    # Step 4: recommend
    shot("recommend")
    press(page, "#next", mobile)
    settle(page)

    # Step 5: quote and consent
    shot("quote")
    press(page, "label.consent", mobile)
    settle(page, 300)
    if "quote-consent" in shots:
        page.locator("#next").scroll_into_view_if_needed()
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        settle(page, 250)
        page.screenshot(path=str(OUT / shots["quote-consent"]))
        print(OUT / shots["quote-consent"])
    press(page, "#next", mobile)
    page.wait_for_selector('.step[data-step="done"]:not([hidden])')
    settle(page, 3600)  # let the confetti finish so the card is clean
    shot("done")
    if "done-buttons" in shots:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        settle(page, 250)
        page.screenshot(path=str(OUT / shots["done-buttons"]))
        print(OUT / shots["done-buttons"])


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                      user_agent=MOBILE_UA, is_mobile=True, has_touch=True)
            run(ctx.new_page(), True, {
                "rating": "01-welcome-rating.png",
                "results": "02-results.png",
                "liked": "03-liked.png",
                "recommend": "04-recommend.png",
                "quote": "05-quote.png",
                "quote-consent": "05b-quote-consent.png",
                "done": "06-thank-you.png",
                "done-buttons": "06b-thank-you-buttons.png",
            }, errors)
            ctx.close()

            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
            run(ctx.new_page(), False, {
                "rating": "07-desktop-welcome-rating.png",
                "done": "08-desktop-thank-you.png",
            }, errors)
            ctx.close()

            # Link builder (EXAMPLE names, nothing is sent from that page)
            ctx = browser.new_context(viewport={"width": 1180, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.goto((ROOT / "link-builder.html").as_uri(), wait_until="domcontentloaded")
            page.wait_for_function("document.fonts.status === 'loaded'")
            page.fill("#company", "Example Developer")
            page.fill("#contact", "Sara Example")
            settle(page, 400)
            page.screenshot(path=str(OUT / "09-link-builder.png"), full_page=True)
            print(OUT / "09-link-builder.png")
            ctx.close()
        finally:
            browser.close()
    if errors:
        print("CONSOLE ERRORS:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    print("No console errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
