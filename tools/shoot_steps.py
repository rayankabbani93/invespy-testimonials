#!/usr/bin/env python3
"""Screenshot every step of the testimonial flow by driving the real UI.

Run with: /workspace/.venv-pw/bin/python tools/shoot_steps.py

Uses ?demo=1 (EXAMPLE data, nothing is ever posted) plus prefilled params.
Mobile shots: 390x844 at 2x with a mobile user agent and touch.
Desktop shots: 1280x800 for the first step and the thank-you screen.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
PARAMS = "?demo=1&dev=Example%20Developer&name=Sara%20Example&project=Example%20Tower&title=Sales%20Director&ref=rayan"
URL = (ROOT / "index.html").as_uri() + PARAMS
MOBILE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")


def settle(page, ms=650):
    page.wait_for_timeout(ms)


def press(page, selector, mobile):
    loc = page.locator(selector)
    loc.scroll_into_view_if_needed()
    loc.tap() if mobile else loc.click()


def ensure_on(page, selector, mobile):
    """Tap a chip only if it is not selected yet."""
    loc = page.locator(selector)
    if loc.get_attribute("aria-pressed") != "true" and loc.get_attribute("aria-checked") != "true":
        press(page, selector, mobile)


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

    # Step 1: rating
    press(page, '#stars [data-id="5"]', mobile)
    settle(page)
    shot("rating")
    press(page, "#next", mobile)
    settle(page)

    # Step 2: results
    for cid in ("leads", "meetings", "visibility"):
        ensure_on(page, '#resultsChips [data-id="%s"]' % cid, mobile)
    settle(page, 350)
    shot("results")
    press(page, "#next", mobile)
    settle(page)

    # Step 3: liked
    for cid in ("bdm", "hub"):
        ensure_on(page, '#likedChips [data-id="%s"]' % cid, mobile)
    settle(page, 350)
    shot("liked")
    press(page, "#next", mobile)
    settle(page)

    # Step 4: recommend and speed
    ensure_on(page, '#recChips [data-id="absolutely"]', mobile)
    ensure_on(page, '#speedChips [data-id="month"]', mobile)
    settle(page, 350)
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
        finally:
            browser.close()
    if errors:
        print("CONSOLE ERRORS:", *errors, sep="\n  ", file=sys.stderr)
        return 1
    print("No console errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
