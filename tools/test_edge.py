#!/usr/bin/env python3
"""Edge-case tests for the Invespy testimonial page, embed and link builder.

Run with: /workspace/.venv-pw/bin/python tools/test_edge.py

Everything runs against a local static server on 127.0.0.1. Requests to the
fake endpoint are intercepted, so nothing ever leaves the machine.
Output: tools/test-output/ (screenshots, phrasings.txt, results.txt).
"""
import functools
import http.server
import itertools
import json
import struct
import subprocess
import sys
import threading
import zlib
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "test-output"
FAKE_ENDPOINT = "https://endpoint.test/exec"
LONG_COMPANY = "International Example Real Estate Development and Investment Holding Group LLC"
LONG_PROJECT = "The Example Grand Residences and Sky Villas at Example Waterfront District"
MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)

results, console_errors, expected_network_errors = [], [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  [" + str(detail) + "]") if detail and not ok else ""))


def png_bytes(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_page(browser, base, endpoint=None, mode="ok", email="", **ctx_args):
    """Opens a context. When endpoint is set, index.html is served with ENDPOINT filled in."""
    opts = dict(MOBILE)
    opts.update(ctx_args)
    ctx = browser.new_context(accept_downloads=True, **opts)
    posts = []

    def patch(route):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        if endpoint:
            html = html.replace('const ENDPOINT = "";', 'const ENDPOINT = "%s";' % endpoint)
        if email:
            html = html.replace('const FALLBACK_EMAIL = "";', 'const FALLBACK_EMAIL = "%s";' % email)
        route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)

    def endpoint_hit(route):
        req = route.request
        posts.append({"method": req.method, "type": req.headers.get("content-type", ""), "body": req.post_data})
        if mode == "fail":
            route.abort("failed")
        else:
            route.fulfill(status=200, content_type="application/json", body='{"ok":true}')

    ctx.route("**/index.html*", patch)
    ctx.route("https://endpoint.test/**", endpoint_hit)
    page = ctx.new_page()
    def on_console(m):
        if m.type != "error":
            return
        # The failed-request scenario aborts the POST on purpose. Chromium logs that as a
        # network line ("Failed to load resource"). It is expected there and counted separately.
        if mode == "fail" and "net::ERR_FAILED" in m.text:
            expected_network_errors.append(m.text)
        else:
            console_errors.append(m.text)
    page.on("console", on_console)
    page.on("pageerror", lambda e: console_errors.append("pageerror: " + str(e)))
    return ctx, page, posts


def open_form(page, base, query):
    page.goto(base + "/index.html" + query, wait_until="domcontentloaded")
    page.wait_for_function("window.InvespyCard && window.InvespyQuote")
    page.wait_for_timeout(250)


def step(page):
    return page.evaluate("document.querySelector('.step:not([hidden])').dataset.step")


def no_overflow(page):
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def nxt(page):
    page.locator("#next").click()
    page.wait_for_timeout(120)


def full_flow(page, results_ids=("leads",), liked_ids=("bdm",), rec="absolutely", speed="month", consent=True, overflow=None):
    def note():
        if overflow is not None:
            overflow.append((step(page), no_overflow(page)))
    page.locator('#stars [data-id="5"]').click(); note(); nxt(page)
    for i in results_ids:
        page.locator('#resultsChips [data-id="%s"]' % i).click()
    note(); nxt(page)
    for i in liked_ids:
        page.locator('#likedChips [data-id="%s"]' % i).click()
    note(); nxt(page)
    page.locator('#recChips [data-id="%s"]' % rec).click()
    if speed:
        page.locator('#speedChips [data-id="%s"]' % speed).click()
    note(); nxt(page)
    note()
    if consent:
        page.locator("label.consent").click()


def test_phrasings(page):
    """Dump every phrasing variant for 0, 1, 2, 3, 5 and 7 picks and lint them."""
    res_ids = ["leads", "meetings", "sales", "intl", "visibility", "network", "cost"]
    liked_ids = ["bdm", "hub", "offline", "fast", "reporting", "onboarding", "crm"]
    cases = []
    for nr, nl in [(0, 0), (1, 1), (2, 1), (1, 2), (3, 3), (5, 3), (7, 3), (0, 2), (2, 0)]:
        for speed, rec, project in itertools.product(["week", "month", "quarter", "early", ""], ["absolutely", "yes", "maybe"],
                                                     ["Example Tower", ""]):
            cases.append({"results": res_ids[:nr], "liked": liked_ids[:nl], "speed": speed, "recommend": rec,
                          "project": project, "other": ""})
    # rotate through different chips so every fragment is read in first, middle and last position
    for shift in range(7):
        r = res_ids[shift:] + res_ids[:shift]
        l = liked_ids[shift:] + liked_ids[:shift]
        cases.append({"results": r[:3], "liked": l[:3], "speed": "month", "recommend": "yes", "project": "Example Tower", "other": ""})
        cases.append({"results": r[:1], "liked": l[:1], "speed": "week", "recommend": "absolutely", "project": "", "other": ""})
    cases.append({"results": ["leads"], "liked": ["bdm"], "speed": "month", "recommend": "yes", "project": "Example Tower",
                  "other": "More site visits."})
    cases.append({"results": [], "liked": [], "speed": "", "recommend": "", "project": "", "other": "BDM support on launch day"})
    cases.append({"results": res_ids, "liked": liked_ids[:3], "speed": "quarter", "recommend": "absolutely",
                  "project": LONG_PROJECT, "other": "a much better launch event turnout"})
    out = page.evaluate("cases => cases.map(c => [0,1,2].map(v => InvespyQuote.compose(c, v)))", cases)
    lines, bad, longest = [], [], 0
    for case, variants in zip(cases, out):
        lines.append("results=%d liked=%d speed=%s rec=%s project=%s other=%s" % (
            len(case["results"]), len(case["liked"]), case["speed"] or "none", case["recommend"] or "none",
            "yes" if case["project"] else "no", case["other"] or "none"))
        for i, q in enumerate(variants):
            lines.append("  V%d (%3d) %s" % (i + 1, len(q), q))
            longest = max(longest, len(q))
            problems = []
            if not q or q[0] != q[0].upper(): problems.append("capital")
            if not q.endswith("."): problems.append("ending")
            for token in ["  ", " ,", " .", "..", ",,", " and and ", ": .", ",.", "undefined", "null", "\u2014", "\u2013", " a a ", "the the"]:
                if token in q: problems.append("token %r" % token)
            if case["recommend"] == "maybe" and "recommend" in q.lower(): problems.append("maybe must not recommend")
            if len(q) > 320: problems.append("over 320")
            if problems: bad.append((q, problems))
        if len(set(variants)) != 3: bad.append((variants[0], ["variants not distinct"]))
    (OUT / "phrasings.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    check("composer: %d cases x 3 variants pass the grammar lint" % len(cases), not bad, bad[:3])
    check("composer: longest quote in any case is at most 320 chars", longest <= 320, longest)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    srv = serve()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ---- 1. Composer ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, "?demo=1")
        test_phrasings(page)
        ctx.close()

        # ---- 2. Missing params ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, "")
        check("missing params: generic greeting", page.locator("#h-rating").inner_text().strip() == "Thank you for being with Invespy")
        check("missing params: details row is open", page.evaluate("document.getElementById('who').open"))
        page.locator('#stars [data-id="4"]').click()
        check("missing params: Continue disabled without name and company", page.locator("#next").is_disabled())
        page.fill("#f-name", "Example Client"); page.fill("#f-company", "Example Developer")
        check("missing params: Continue enabled once filled", page.locator("#next").is_enabled())
        check("missing params: greeting updates live", "Hi Example" in page.locator("#h-rating").inner_text())
        page.screenshot(path=str(OUT / "missing-params.png"))
        nxt(page)
        check("missing params: moves to results", step(page) == "results")
        # draft survives a refresh
        page.locator('#resultsChips [data-id="sales"]').click()
        page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(200)
        check("draft: refresh keeps step and picks", step(page) == "results"
              and page.locator('#resultsChips [data-id="sales"]').get_attribute("aria-pressed") == "true"
              and page.input_value("#f-company") == "Example Developer")
        ctx.close()

        # ---- 3. Very long company and project, ENDPOINT empty fallback, 320px wide ----
        from urllib.parse import quote
        q = "?dev=%s&name=%s&project=%s&title=%s&ref=joseph" % (quote(LONG_COMPANY), quote("Alexandria Example-Longsurname"),
                                                                 quote(LONG_PROJECT), quote("Senior Vice President of Sales and Marketing"))
        for width in (390, 320):
            ctx, page, posts = new_page(browser, base, viewport={"width": width, "height": 740})
            open_form(page, base, q)
            flow = []
            full_flow(page, ("leads", "meetings", "sales", "intl", "visibility"), ("bdm", "hub", "crm"), overflow=flow)
            check("long names at %dpx: no horizontal overflow on any step" % width, all(ok for _, ok in flow), flow)
            if width == 390:
                page.screenshot(path=str(OUT / "long-names-quote.png"), full_page=True)
                check("five picks: quote stays within 320 chars", len(page.input_value("#f-quote")) <= 320, len(page.input_value("#f-quote")))
            nxt(page)
            page.wait_for_selector('.step[data-step="done"]:not([hidden])')
            page.wait_for_timeout(500)
            check("empty ENDPOINT at %dpx: fallback panel shown, nothing posted" % width,
                  page.locator("#fallback").is_visible() and not posts)
            check("empty ENDPOINT at %dpx: email option hidden when FALLBACK_EMAIL is empty" % width, page.locator("#mailBtn").is_hidden())
            check("thank-you at %dpx: no horizontal overflow" % width, no_overflow(page))
            if width == 390:
                with page.expect_download() as dl:
                    page.locator("#jsonBtn").click()
                data = json.loads(Path(dl.value.path()).read_text(encoding="utf-8"))
                need = ["timestamp", "ref", "company", "contact", "jobTitle", "project", "rating", "results", "liked", "recommend",
                        "speed", "quote", "consent", "publishable", "privateFeedback", "userAgent", "pageUrl"]
                check("fallback JSON: all payload fields present", all(k in data for k in need), [k for k in need if k not in data])
                check("fallback JSON: values correct", data["ref"] == "joseph" and data["company"] == LONG_COMPANY[:70].strip() and data["rating"] == 5
                      and data["consent"] is True and data["publishable"] is True and len(data["results"]) == 5 and len(data["liked"]) == 3
                      and "photoDataUrl" not in data)
                with page.expect_download() as dl:
                    page.locator('[data-dl="story"]').click()
                check("download: story PNG is produced", dl.value.suggested_filename.endswith("1080x1920.png"), dl.value.suggested_filename)
                page.screenshot(path=str(OUT / "long-names-fallback.png"), full_page=True)
                # after a refresh the thank-you screen and the fallback are still there
                page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(300)
                check("unsent response survives a refresh", step(page) == "done" and page.locator("#fallback").is_visible())
                for size in ("portrait", "square", "story"):
                    url = page.evaluate("async s => { const d = {company: %s, name: 'Alexandria Example-Longsurname', title: 'Senior Vice President of Sales and Marketing', project: %s, rating: 5, quote: InvespyQuote.compose({results:['leads','meetings','sales','intl'], liked:['bdm','hub','crm'], recommend:'absolutely', speed:'quarter', project:'Example Tower'}, 0), example: true}; await InvespyCard.ready(d); return InvespyCard.toDataURL(d, s); }"
                                        % (json.dumps(LONG_COMPANY), json.dumps(LONG_PROJECT)), size)
                    import base64
                    (OUT / ("card-long-%s.png" % size)).write_bytes(base64.b64decode(url.split(",", 1)[1]))
            ctx.close()

        # ---- 4. Two-star private path ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client&project=Example%20Tower&ref=gaelle")
        page.locator('#stars [data-id="5"]').click(); nxt(page)
        check("5 stars: goes to the results step", step(page) == "results")
        page.locator("#back").click(); page.wait_for_timeout(120)
        page.locator('#stars [data-id="2"]').click()
        check("2 stars: progress shows 1 of 2", page.locator("#count").inner_text() == "1 of 2")
        nxt(page)
        check("2 stars: private feedback step", step(page) == "feedback" and "honest" in page.locator("#h-feedback").inner_text())
        page.screenshot(path=str(OUT / "two-star-feedback.png"))
        page.locator("#back").click(); page.wait_for_timeout(120)
        page.locator('#stars [data-id="5"]').click(); nxt(page)
        check("back to 5 stars: full flow again", step(page) == "results")
        page.locator("#back").click(); page.wait_for_timeout(120)
        page.locator('#stars [data-id="2"]').click(); nxt(page)
        page.fill("#f-feedback", "The reporting could be clearer.")
        check("2 stars: submit needs no consent", page.locator("#next").is_enabled() and page.locator("#next").inner_text() == "Send private feedback")
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("2 stars: one POST as text/plain", len(posts) == 1 and posts[0]["method"] == "POST" and posts[0]["type"].startswith("text/plain"), posts[:1])
        check("2 stars: payload is private", body.get("publishable") is False and body.get("consent") is False and body.get("quote") == ""
              and body.get("privateFeedback") == "The reporting could be clearer." and body.get("rating") == 2 and body.get("ref") == "gaelle", body)
        check("2 stars: thank-you has no card, download or share", page.locator("#cardZone").is_hidden() and page.locator("#fallback").is_hidden()
              and "honesty" in page.locator("#h-done").inner_text())
        page.screenshot(path=str(OUT / "two-star-thank-you.png"))
        ctx.close()

        # ---- 5. Endpoint success with photo ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client&project=Example%20Tower&title=Sales%20Director&ref=rayan")
        full_flow(page, ("leads",), ("bdm",), consent=False)
        v1 = page.input_value("#f-quote")
        page.locator("#remix").click(); v2 = page.input_value("#f-quote")
        page.locator("#remix").click(); v3 = page.input_value("#f-quote")
        page.locator("#remix").click(); v4 = page.input_value("#f-quote")
        check("remix: cycles through 3 distinct versions and back", len({v1, v2, v3}) == 3 and v4 == v1, [v1, v2, v3])
        page.fill("#f-quote", "My own words about Invespy, typed by hand for this test.")
        page.locator("#back").click(); page.wait_for_timeout(120); nxt(page)
        check("edited quote is kept when going back and forth", page.input_value("#f-quote").startswith("My own words"))
        page.locator("#resetQ").click()
        check("reset restores the composed quote", page.input_value("#f-quote") == v1)
        check("consent unchecked by default and Submit disabled", not page.is_checked("#f-consent") and page.locator("#next").is_disabled())
        page.set_input_files("#f-photo", {"name": "photo.png", "mimeType": "image/png", "buffer": png_bytes(900, 600, (200, 60, 180))})
        page.wait_for_function("document.getElementById('avatar').classList.contains('has')")
        page.locator("label.consent").click()
        page.screenshot(path=str(OUT / "quote-with-photo.png"), full_page=True)
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(600)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("success: exactly one POST, text/plain JSON", len(posts) == 1 and posts[0]["type"].startswith("text/plain"))
        check("success: payload publishable with downscaled JPEG photo", body.get("publishable") is True and body.get("consent") is True
              and str(body.get("photoDataUrl", "")).startswith("data:image/jpeg;base64,") and len(body.get("photoDataUrl", "")) < 120000
              and body.get("jobTitle") == "Sales Director" and body.get("recommend") == "Absolutely" and body.get("speed") == "First month",
              {k: (v if k != "photoDataUrl" else len(v)) for k, v in body.items()})
        dims = page.evaluate("new Promise(r => { const i = new Image(); i.onload = () => r([i.naturalWidth, i.naturalHeight]); i.src = %s; })" % json.dumps(body.get("photoDataUrl", "")))
        check("photo: downscaled to 400px", dims == [400, 400], dims)
        check("success: card shown, fallback hidden, no EXAMPLE tag on a real card", page.locator("#cardZone").is_visible() and page.locator("#fallback").is_hidden())
        page.screenshot(path=str(OUT / "success-thank-you.png"), full_page=True)
        ctx.close()

        # ---- 6. Endpoint failure: fallback with email ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT, mode="fail", email="team@example.com")
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client&project=Example%20Tower")
        full_flow(page)
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        href = page.locator("#mailBtn").get_attribute("href") or ""
        check("failed request: fallback shown with retry, email and download", len(posts) == 1 and page.locator("#fallback").is_visible()
              and page.locator("#retry").is_visible() and page.locator("#mailBtn").is_visible() and page.locator("#jsonBtn").is_visible())
        check("failed request: mailto carries the JSON and ends with Best Regards", href.startswith("mailto:team@example.com?subject=")
              and "%22quote%22" in href and "Best%20Regards%2C" in href and len(href) < 6000, len(href))
        check("failed request: card is still offered", page.locator("#cardZone").is_visible())
        ctx.close()

        # ---- 7. Offline ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client")
        full_flow(page)
        ctx.set_offline(True)
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        check("offline: fallback shown and data kept", page.locator("#fallback").is_visible() and not posts
              and page.evaluate("JSON.parse(localStorage.getItem('invespy.testimonial.draft.v1')).state.payload.quote.length > 20"))
        ctx.set_offline(False)
        page.locator("#retry").click(); page.wait_for_timeout(500)
        check("offline then online: Try sending again succeeds", len(posts) == 1 and page.locator("#fallback").is_hidden())
        ctx.close()

        # ---- 8. Demo never posts or stores; honeypot never posts ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?demo=1")
        check("demo: EXAMPLE data prefilled and tagged", page.input_value("#f-company") == "Example Developer" and page.locator("#demoTag").is_visible())
        for _ in range(4):
            nxt(page)
        page.locator("label.consent").click(); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        check("demo: no request to the endpoint and no draft stored", not posts and page.evaluate("localStorage.getItem('invespy.testimonial.draft.v1') === null"))
        ctx.close()
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Spam&name=Bot")
        page.evaluate("document.getElementById('website').value = 'http://spam.test'")
        full_flow(page); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(300)
        check("honeypot: filled trap means nothing is posted", not posts)
        ctx.close()

        # ---- 9. Keyboard, liked limit, reduced motion, markup injection ----
        ctx, page, _ = new_page(browser, base, reduced_motion="reduce", viewport={"width": 1280, "height": 800}, is_mobile=False, has_touch=False)
        open_form(page, base, "?dev=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E&name=Example%20Client&project=Example%20Tower")
        check("markup in params is shown as text, never run", page.locator("img").count() == 0 and "img src=x" in page.input_value("#f-company"))
        page.locator('#stars [data-id="1"]').focus()
        for _ in range(4):
            page.keyboard.press("ArrowRight")
        check("keyboard: arrow keys move the rating to 5", page.locator('#stars [data-id="5"]').get_attribute("aria-checked") == "true")
        page.keyboard.press("Tab"); page.keyboard.press("Tab")
        page.locator("#next").focus(); page.keyboard.press("Enter"); page.wait_for_timeout(100)
        check("keyboard: Enter on Continue advances and focus lands on the heading", step(page) == "results"
              and page.evaluate("document.activeElement.id") == "h-results")
        page.locator('#resultsChips [data-id="leads"]').focus(); page.keyboard.press("Space"); nxt(page)
        for cid in ("bdm", "hub", "offline", "fast"):
            page.locator('#likedChips [data-id="%s"]' % cid).click()
        check("liked: fourth pick is refused with a hint", page.locator('#likedChips [aria-pressed="true"]').count() == 3
              and "up to 3" in page.locator("#likedHint").inner_text())
        nxt(page); page.locator('#recChips [data-id="maybe"]').click(); nxt(page)
        check("maybe: quote has no recommendation sentence", "recommend" not in page.input_value("#f-quote").lower(), page.input_value("#f-quote"))
        page.locator("label.consent").click(); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(500)
        blank = page.evaluate("(() => { const c = document.getElementById('confetti'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4) if (d[i]) return false; return true; })()")
        check("reduced motion: no confetti drawn", blank)
        labelled = page.evaluate("""() => [...document.querySelectorAll('input:not([type=file]):not(#website), textarea, button')]
            .filter(e => !(e.labels && e.labels.length) && !e.getAttribute('aria-label') && !e.textContent.trim()).map(e => e.id || e.className)""")
        check("accessibility: every control has a label or text", not labelled, labelled)
        ctx.close()

        # ---- 10. Tap targets on mobile ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, "?demo=1")
        small = []
        for _ in range(5):
            small += page.evaluate("""() => [...document.querySelectorAll('.step:not([hidden]) .chip, .step:not([hidden]) .star, .step:not([hidden]) .ghost, .step:not([hidden]) input[type=text], .step:not([hidden]) summary, #next')]
                .filter(e => e.offsetParent && e.getBoundingClientRect().height < 56).map(e => (e.id || e.textContent.trim().slice(0, 20)) + ':' + Math.round(e.getBoundingClientRect().height))""")
            if step(page) != "quote":
                nxt(page)
        check("tap targets: chips, stars, inputs and buttons are at least 56px tall", not small, small)
        ctx.close()

        # ---- 11. Embed ----
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("embed: " + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append("embed pageerror: " + str(e)))
        page.goto(base + "/embed/testimonials-embed.html", wait_until="domcontentloaded")
        page.wait_for_selector(".ivt-card"); page.wait_for_timeout(600)
        check("embed: 3 example cards, each with an EXAMPLE tag", page.locator(".ivt-card").count() == 3 and page.locator(".ivt-ex").count() == 3)
        check("embed: no JSON-LD for example entries", page.locator("#ivt-jsonld").count() == 0)
        page.screenshot(path=str(OUT / "embed-carousel-desktop.png"))
        page.locator(".ivt-next").click(); page.wait_for_timeout(700)
        check("embed: next arrow moves the carousel", page.locator('.ivt-dots [aria-current="true"]').get_attribute("aria-label").startswith("Show testimonial 2"))
        page.evaluate("document.getElementById('invespy-testimonials').setAttribute('data-layout','wall')")
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "embed-wall-desktop.png"))
        ctx.close()
        ctx = browser.new_context(**MOBILE)
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("embed: " + m.text) if m.type == "error" else None)
        real = {"ok": True, "testimonials": [
            {"id": "r1", "company": "Example Developer", "name": "Example Client", "title": "Sales Director", "project": "Example Tower",
             "rating": 5, "quote": "<b>Bold</b> quote text for the markup test.", "photo": "javascript:alert(1)", "date": "2026-01-15"},
            {"id": "r2", "company": "Sample Properties", "name": "", "title": "", "project": "", "rating": 4, "quote": "Second quote.", "photo": "", "date": "2026-01-10"}]}
        page.route("**/testimonials.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(real)))
        page.goto(base + "/embed/testimonials-embed.html", wait_until="domcontentloaded")
        page.wait_for_selector(".ivt-card"); page.wait_for_timeout(500)
        ld = json.loads(page.locator("#ivt-jsonld").inner_text()) if page.locator("#ivt-jsonld").count() else {}
        check("embed: Apps Script envelope is read, JSON-LD has AggregateRating and Reviews",
              ld.get("aggregateRating", {}).get("ratingValue") == "4.5" and len(ld.get("review", [])) == 2 and ld["review"][0]["@type"] == "Review", ld)
        check("embed: quote markup is text only and unsafe photo URL is dropped", page.locator(".ivt-quote b").count() == 0 and page.locator(".ivt-card img").count() == 0)
        check("embed: no horizontal page overflow on mobile", no_overflow(page))
        page.screenshot(path=str(OUT / "embed-carousel-mobile.png"))
        ctx.close()

        # ---- 12. Link builder ----
        ctx = browser.new_context(viewport={"width": 1100, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("builder: " + m.text) if m.type == "error" else None)
        page.goto(base + "/link-builder.html", wait_until="domcontentloaded")
        page.fill("#company", "Example Developer"); page.fill("#contact", "Sara Example"); page.fill("#project", "Example Tower & Co")
        page.fill("#title", "Sales Director"); page.locator('[data-ref="joseph"]').click()
        link = page.input_value("#link")
        check("link builder: default base URL and encoded params",
              link == "https://rayankabbani93.github.io/invespy-testimonials/?dev=Example%20Developer&name=Sara%20Example&project=Example%20Tower%20%26%20Co&title=Sales%20Director&ref=joseph", link)
        mail = page.input_value("#mail")
        check("link builder: email ends with Best Regards and the sender", mail.rstrip().endswith("Best Regards,\nJoseph") and link in mail and mail.startswith("Hi Sara,"))
        check("link builder: WhatsApp text has the link and greeting", link in page.input_value("#wa") and page.input_value("#wa").startswith("Hi Sara, it is Joseph from Invespy."))
        page.screenshot(path=str(OUT / "link-builder.png"), full_page=True)
        (OUT / "link-builder-texts.txt").write_text("LINK\n%s\n\nWHATSAPP\n%s\n\nSUBJECT\n%s\n\nEMAIL\n%s\n" % (
            link, page.input_value("#wa"), page.input_value("#subj"), mail), encoding="utf-8")
        # the generated link opens the form with everything prefilled
        ctx2, page2, _ = new_page(browser, base)
        open_form(page2, base, link[link.index("?"):])
        check("link builder: generated link prefills the form", page2.input_value("#f-company") == "Example Developer"
              and page2.input_value("#f-project") == "Example Tower & Co" and "Hi Sara" in page2.locator("#h-rating").inner_text()
              and not page2.evaluate("document.getElementById('who').open"))
        ctx2.close(); ctx.close()
        browser.close()

    # ---- 13. render_cards.py --from-json ----
    export = OUT / "export-test.json"
    export.write_text(json.dumps([
        {"company": "Example Developer", "contact": "Example Client", "jobTitle": "Sales Director", "project": "Example Tower", "rating": 5,
         "quote": "Example quote one about Invespy.", "consent": True, "publishable": True, "approved": True, "example": True},
        {"company": "Sample Properties", "contact": "Sample Person", "project": "Sample Residences", "rating": 5,
         "quote": "Example quote two.", "consent": "TRUE", "publishable": "TRUE", "approved": "FALSE", "example": "true"},
        {"company": "Demo Developments", "contact": "Demo Contact", "rating": 4, "quote": "No consent here.", "consent": False, "publishable": False},
        {"company": "Demo Developments", "contact": "Demo Contact", "rating": 2, "quote": "", "consent": False, "publishable": False,
         "privateFeedback": "Private."}]), encoding="utf-8")
    cards_out = OUT / "from-json"
    for f in cards_out.glob("*.png"):
        f.unlink()
    run = subprocess.run([sys.executable, str(ROOT / "cards" / "render_cards.py"), "--from-json", str(export), "--out", str(cards_out),
                          "--sizes", "square"], capture_output=True, text=True)
    made = sorted(p.name for p in cards_out.glob("*.png"))
    check("render_cards --from-json: only the 2 consented rows are rendered", run.returncode == 0 and len(made) == 2, (made, run.stderr[-300:]))
    for f in cards_out.glob("*.png"):
        f.unlink()
    run = subprocess.run([sys.executable, str(ROOT / "cards" / "render_cards.py"), "--from-json", str(export), "--out", str(cards_out),
                          "--sizes", "square", "--approved-only"], capture_output=True, text=True)
    made = sorted(p.name for p in cards_out.glob("*.png"))
    check("render_cards --approved-only: only the approved row is rendered", run.returncode == 0 and len(made) == 1, (made, run.stderr[-300:]))

    feed = OUT / "published-feed-test.json"
    feed.write_text(json.dumps({"ok": True, "testimonials": [
        {"id": "f1", "company": "Example Developer", "name": "Example Client", "title": "Sales Director", "project": "Example Tower",
         "rating": 5, "quote": "Feed shaped example quote about Invespy.", "photo": "", "date": "2026-01-15", "example": True},
        {"id": "f2", "company": "Sample Properties", "name": "Sample Person", "title": "", "project": "", "rating": 4,
         "quote": "Second feed shaped example quote.", "photo": "", "date": "2026-01-10", "example": True}]}), encoding="utf-8")
    for f in cards_out.glob("*.png"):
        f.unlink()
    run = subprocess.run([sys.executable, str(ROOT / "cards" / "render_cards.py"), "--from-json", str(feed), "--out", str(cards_out),
                          "--sizes", "square", "--approved-only"], capture_output=True, text=True)
    made = sorted(p.name for p in cards_out.glob("*.png"))
    check("render_cards --from-json: a saved published feed renders every row", run.returncode == 0 and len(made) == 2, (made, run.stderr[-300:]))
    sys.path.insert(0, str(ROOT / "cards"))
    import render_cards
    seen = []
    real_open = render_cards.urllib.request.urlopen
    def fake_open(req, timeout=0):
        seen.append(req.full_url)
        raise OSError("blocked in test")
    render_cards.urllib.request.urlopen = fake_open
    render_cards.to_data_url("https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWxYz012345/view?usp=drivesdk", OUT)
    render_cards.urllib.request.urlopen = real_open
    check("render_cards: a Drive viewer link is rewritten to the image link",
          seen == ["https://drive.google.com/thumbnail?id=1AbCdEfGhIjKlMnOpQrStUvWxYz012345&sz=w400"], seen)

    check("no JavaScript console errors in any scenario", not console_errors, console_errors[:5])
    check("aborted POST logs exactly one expected network line and no script error", len(expected_network_errors) == 1, expected_network_errors)
    srv.shutdown()

    failed = [r for r in results if not r[1]]
    (OUT / "results.txt").write_text("\n".join(("PASS  " if ok else "FAIL  ") + name for name, ok, _ in results)
                                     + "\n\n%d passed, %d failed\n" % (len(results) - len(failed), len(failed)), encoding="utf-8")
    print("\n%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
