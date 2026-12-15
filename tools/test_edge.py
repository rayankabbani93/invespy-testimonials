#!/usr/bin/env python3
"""Edge-case tests for the Invespy testimonial page, embed and link builder.

Run with: /workspace/.venv-pw/bin/python tools/test_edge.py

Everything runs against a local static server on 127.0.0.1. Requests to the
fake endpoint are intercepted, so nothing ever leaves the machine.
Output: tools/test-output/ (screenshots, phrasings.txt, results.txt).
"""
import functools
import struct
import http.server
import base64
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "test-output"
FAKE_ENDPOINT = "https://endpoint.test/exec"
LIVE_ENDPOINT = re.search(r'const ENDPOINT = "([^"]*)";', (ROOT / "index.html").read_text(encoding="utf-8")).group(1)
LONG_COMPANY = "International Example Real Estate Development and Investment Holding Group LLC"
LONG_NAME = "Alexandria Example-Longsurname of the Example Family"
KEY = "invespy.testimonial.draft.v2"
OLD_KEY = "invespy.testimonial.draft.v1"
PERSONAL = "?dev=Example%20Developer&name=Sara%20Example&ref=rayan"
RES_IDS = ["leads", "meetings", "sales", "intl", "visibility", "network", "cost"]
LIKED_IDS = ["bdm", "hub", "offline", "fast", "reporting", "onboarding", "crm"]
PAYLOAD_KEYS = ["id", "timestamp", "ref", "company", "contact", "rating", "results", "liked", "recommend", "quote",
                "consent", "publishable", "privateFeedback", "userAgent", "pageUrl"]
POST_KEYS = PAYLOAD_KEYS + ["name", "developer", "stars", "cardImage", "cardImageType"]
SHEET_COLUMNS = ["timestamp", "name", "developer", "ref", "stars", "results", "liked", "recommend", "quote", "consent",
                 "privateFeedback", "userAgent", "cardLink", "cardType", "publishable", "approved", "id", "pageUrl", "emailStatus"]
MOBILE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)

results, console_errors, expected_network_errors = [], [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS  " if ok else "FAIL  ") + name + (("  [" + str(detail) + "]") if detail and not ok else ""))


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
        # Tests never use the real endpoint: blank it unless a fake one is given.
        html = re.sub(r'const ENDPOINT = "[^"]*";', 'const ENDPOINT = "%s";' % (endpoint or ""), html, count=1)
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


def pressed(page, host):
    return page.evaluate("h => [...document.querySelectorAll('#' + h + ' [aria-pressed=\"true\"]')].map(b => b.dataset.id)", host)


def set_chips(page, host, ids):
    """Leave exactly these chips ticked, whatever was ticked before (untick first, so the 3-pick limit never blocks)."""
    for cid in pressed(page, host):
        if cid not in ids:
            page.locator('#%s [data-id="%s"]' % (host, cid)).click()
    for cid in ids:
        if cid not in pressed(page, host):
            page.locator('#%s [data-id="%s"]' % (host, cid)).click()


def go_to(page, target):
    """Walk forward or back with the real buttons until the given step is showing."""
    order = ["rating", "results", "liked", "recommend", "quote"]
    for _ in range(8):
        cur = step(page)
        if cur == target:
            return
        if order.index(cur) < order.index(target):
            nxt(page)
        else:
            page.locator("#back").click(); page.wait_for_timeout(120)


def full_flow(page, results_ids=None, liked_ids=None, rec=None, consent=True, overflow=None):
    """Tap through to the quote step. None means: keep whatever is ticked already."""
    def note():
        if overflow is not None:
            overflow.append((step(page), no_overflow(page)))
    if page.locator('#stars [data-id="5"]').get_attribute("aria-checked") != "true":
        page.locator('#stars [data-id="5"]').click()
    note(); nxt(page)
    if results_ids is not None:
        set_chips(page, "resultsChips", results_ids)
    note(); nxt(page)
    if liked_ids is not None:
        set_chips(page, "likedChips", liked_ids)
    note(); nxt(page)
    if rec:
        page.locator('#recChips [data-id="%s"]' % rec).click()
    note(); nxt(page)
    note()
    if consent:
        page.locator("label.consent").click()


LINT_JS = r"""() => {
  const R = InvespyQuote.RESULTS.map(o => o.id), L = InvespyQuote.LIKED.map(o => o.id);
  const subsets = a => { const out = []; for (let m = 0; m < (1 << a.length); m++) out.push(a.filter((_, i) => m & (1 << i))); return out; };
  const likedSets = subsets(L).filter(s => s.length <= 3);
  const rot = (a, n) => a.slice(n).concat(a.slice(0, n));
  const cases = [];
  for (const rs of subsets(R)) for (const ls of likedSets) for (const rec of ['absolutely', 'maybe', ''])
    cases.push({ results: rs, liked: ls, recommend: rec, other: '' });
  /* tick order differs from list order once a client unticks and reticks: rotate both lists */
  for (let n = 1; n < 7; n++) for (const k of [1, 2, 3, 4, 7]) for (const j of [1, 2, 3]) for (const rec of ['absolutely', 'maybe'])
    cases.push({ results: rot(R, n).slice(0, k), liked: rot(L, n).slice(0, j), recommend: rec, other: '' });
  for (const other of ['More site visits.', 'BDM support on launch day', 'a much better launch event turnout than we have ever had'])
    for (const k of [0, 1, 3, 4, 7]) for (const j of [0, 1, 3]) for (const rec of ['absolutely', 'maybe'])
      cases.push({ results: R.slice(0, k), liked: L.slice(0, j), recommend: rec, other });
  /* leftovers from the older page must be ignored */
  cases.push({ results: R, liked: L.slice(0, 3), recommend: 'absolutely', other: '', project: 'Example Tower', speed: 'month', jobTitle: 'Sales Director' });
  const banned = ['  ', ' ,', ' .', '..', ',,', ' and and ', ': .', ',.', 'undefined', 'null', '\u2014', '\u2013', ' a a ', 'the the',
    'within the first', 'first week', 'first month', 'three months', 'early days', 'getting started', 'results showing', 'we listed',
    'Example Tower', 'Sales Director'];
  const bad = []; let longest = 0, quotes = 0, otherMissing = 0;
  for (const c of cases) {
    const v = [0, 1, 2].map(i => InvespyQuote.compose(c, i));
    if (new Set(v).size !== 3) bad.push(['variants not distinct', v[0]]);
    v.forEach(q => {
      quotes++; longest = Math.max(longest, q.length);
      const p = [];
      if (!q || q[0] !== q[0].toUpperCase() || !/[A-Z]/.test(q[0])) p.push('capital');
      if (!q.endsWith('.')) p.push('ending');
      banned.forEach(t => { if (q.includes(t)) p.push('token ' + JSON.stringify(t)); });
      if (c.recommend !== 'absolutely' && /recommend/i.test(q)) p.push('recommendation without Absolutely yes');
      if (c.recommend === 'absolutely' && !/recommend/i.test(q)) p.push('Absolutely yes without recommendation');
      if (q.length > 320) p.push('over 320');
      if ((q.match(/Invespy/g) || []).length < 1) p.push('brand missing');
      if (c.other && !q.toLowerCase().includes(c.other.replace(/[.]+$/, '').toLowerCase())) otherMissing++;
      if (p.length) bad.push([p.join('; '), q]);
    });
  }
  /* an older saved answer of "yes" reads exactly like "Absolutely yes" */
  const base = { results: R.slice(0, 2), liked: L.slice(0, 2), other: '' };
  const legacy = [0, 1, 2].every(i => InvespyQuote.compose(Object.assign({ recommend: 'yes' }, base), i) === InvespyQuote.compose(Object.assign({ recommend: 'absolutely' }, base), i));
  return { cases: cases.length, quotes, longest, bad: bad.slice(0, 5), badCount: bad.length, otherMissing, legacy };
}"""


def test_phrasings(page):
    """Lint every remaining answer combination x 3 phrasings in the page, then dump a readable sample."""
    lint = page.evaluate(LINT_JS)
    check("composer: %d combinations x 3 phrasings (%d quotes) pass the grammar lint" % (lint["cases"], lint["quotes"]),
          lint["badCount"] == 0, lint["bad"])
    check("composer: longest quote in any combination is at most 320 chars", lint["longest"] <= 320, lint["longest"])
    check("composer: the client's own Other text always reaches the quote", lint["otherMissing"] == 0, lint["otherMissing"])
    check("composer: a saved 'yes' answer reads the same as Absolutely yes", lint["legacy"])
    cases = [{"results": RES_IDS, "liked": LIKED_IDS[:3], "recommend": "absolutely", "other": ""}]
    for nr, nl in [(0, 0), (1, 1), (2, 1), (1, 2), (3, 3), (5, 3), (7, 3), (0, 2), (2, 0)]:
        for rec in ("absolutely", "maybe"):
            cases.append({"results": RES_IDS[:nr], "liked": LIKED_IDS[:nl], "recommend": rec, "other": ""})
    for shift in range(1, 7):
        cases.append({"results": (RES_IDS[shift:] + RES_IDS[:shift])[:3], "liked": (LIKED_IDS[shift:] + LIKED_IDS[:shift])[:3],
                      "recommend": "absolutely", "other": ""})
    cases.append({"results": RES_IDS, "liked": LIKED_IDS[:3], "recommend": "absolutely", "other": "More site visits."})
    out = page.evaluate("cases => cases.map(c => [0,1,2].map(v => InvespyQuote.compose(c, v)))", cases)
    lines = ["Lint: %d combinations x 3 phrasings = %d quotes, %d problems, longest %d characters." % (
        lint["cases"], lint["quotes"], lint["badCount"], lint["longest"]), "", "Readable sample (first block: everything ticked, the default):", ""]
    for case, variants in zip(cases, out):
        lines.append("results=%d liked=%d rec=%s other=%s" % (len(case["results"]), len(case["liked"]), case["recommend"] or "none", case["other"] or "none"))
        for i, q in enumerate(variants):
            lines.append("  V%d (%3d) %s" % (i + 1, len(q), q))
    (OUT / "phrasings.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out[0]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for stale in ("quote-with-photo.png",):
        if (OUT / stale).exists():
            (OUT / stale).unlink()
    srv = serve()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        # ---- 1. Composer ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, "?demo=1")
        all_ticked = test_phrasings(page)
        ctx.close()

        # ---- 2. Personal link: straight into the experience, with the defaults ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, PERSONAL)
        check("personal link: lands directly on the rating step", step(page) == "rating"
              and page.locator('.step:not([hidden])').count() == 1 and page.locator("#h-rating").is_visible())
        check("personal link: greeting uses the first name", page.locator("#h-rating").inner_text().strip() == "Hi Sara, thank you for being with Invespy",
              page.locator("#h-rating").inner_text())
        starts = page.evaluate("""() => [...document.querySelectorAll('button, a, [role=button]')].filter(e => e.offsetParent && getComputedStyle(e).visibility !== 'hidden')
            .map(e => (e.textContent || '').trim()).filter(t => /start|begin|let.?s go|get going/i.test(t))""")
        check("personal link: no intro screen and no start button", not starts and page.locator("#next").inner_text() == "Continue"
              and page.locator("#next").is_enabled(), starts)
        check("personal link: details collapsed under 'Not you? Edit details'", not page.evaluate("document.getElementById('who').open")
              and page.locator("#whoSum").inner_text() == "Not you? Edit details" and not page.locator("#f-name").is_visible()
              and page.input_value("#f-name") == "Sara Example" and page.input_value("#f-company") == "Example Developer")
        check("defaults: 5 stars pre-selected", page.locator('#stars [data-id="5"]').get_attribute("aria-checked") == "true"
              and page.locator("#stars .star.on").count() == 5 and page.locator("#starLabel").inner_text() == "Outstanding")
        check("steps: counter reads 1 of 5 on the first question", page.locator("#count").inner_text() == "1 of 5"
              and page.locator("#bar").get_attribute("aria-valuetext") == "Step 1 of 5")
        nxt(page)
        check("personal link: one tap on Continue reaches the results step", step(page) == "results" and page.locator("#count").inner_text() == "2 of 5")
        check("defaults: all results chips ticked", pressed(page, "resultsChips") == RES_IDS, pressed(page, "resultsChips"))
        nxt(page)
        check("defaults: exactly BDM team, Broker Hub briefings and Offline guaranteed leads ticked", pressed(page, "likedChips") == ["bdm", "hub", "offline"]
              and page.locator("#likedHint").inner_text() == "3 of 3 selected" and page.locator("#count").inner_text() == "3 of 5", pressed(page, "likedChips"))
        check("defaults: the other liked chips look disabled but stay tappable", page.locator("#likedChips .chip.off").count() == 4
              and page.locator("#likedChips .chip[disabled]").count() == 0)
        page.locator('#likedChips [data-id="fast"]').click()
        check("liked: a fourth pick is refused with a hint while 3 are ticked", pressed(page, "likedChips") == ["bdm", "hub", "offline"]
              and "up to 3" in page.locator("#likedHint").inner_text())
        page.wait_for_timeout(500)
        page.locator('#likedChips [data-id="hub"]').click()
        check("liked: unticking a chip works", pressed(page, "likedChips") == ["bdm", "offline"] and page.locator("#likedChips .chip.off").count() == 0)
        page.locator('#likedChips [data-id="fast"]').click()
        check("liked: unticking one frees a slot for another", sorted(pressed(page, "likedChips")) == ["bdm", "fast", "offline"])
        nxt(page)
        labels = page.evaluate("[...document.querySelectorAll('#recChips .chip > span > span')].map(e => e.textContent.trim())")
        check("recommend: exactly two options, 'Absolutely yes' and 'Maybe'", labels == ["Absolutely yes", "Maybe"]
              and page.locator("#recChips .chip").count() == 2 and page.locator("#count").inner_text() == "4 of 5", labels)
        check("defaults: Absolutely yes selected", page.locator('#recChips [data-id="absolutely"]').get_attribute("aria-checked") == "true")
        check("recommend step: the speed question is gone", page.locator("#speedChips").count() == 0
              and "how quickly" not in page.locator('.step[data-step="recommend"]').inner_text().lower())
        nxt(page)
        q1 = page.input_value("#f-quote")
        check("defaults: consent is NOT pre-ticked and Submit is disabled", step(page) == "quote" and not page.is_checked("#f-consent")
              and page.locator("#next").is_disabled() and page.locator("#count").inner_text() == "5 of 5"
              and page.locator("#need").inner_text() == "Tick the consent box to submit")
        check("quote: the liked change is reflected", "the fast response times" in q1 and "Broker Hub briefings" not in q1 and "recommend" in q1, q1)
        go_to(page, "results")
        page.locator('#resultsChips [data-id="leads"]').click()
        check("results: unticking a chip works", pressed(page, "resultsChips") == RES_IDS[1:])
        go_to(page, "quote")
        q2 = page.input_value("#f-quote")
        check("results: unticking a chip changes the quote", q2 != q1 and "quality broker leads" not in q2 and "quality broker leads" in q1, q2)
        go_to(page, "recommend"); page.locator('#recChips [data-id="maybe"]').click(); go_to(page, "quote")
        q3 = page.input_value("#f-quote")
        check("maybe: no recommendation sentence in the quote", "recommend" not in q3.lower() and q3 != q2, q3)
        go_to(page, "results"); set_chips(page, "resultsChips", [])
        check("results: everything can be unticked, then Continue asks for one", page.locator("#next").is_disabled()
              and page.locator("#need").inner_text() == "Pick at least one result")
        ctx.close()

        # ---- 3. Default quote with everything ticked, straight through with no changes ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, PERSONAL)
        for _ in range(4):
            nxt(page)
        shown = page.input_value("#f-quote")
        check("default flow: four taps on Continue reach the quote, which matches the composer", step(page) == "quote" and shown == all_ticked[0], shown)
        check("default flow: still cannot submit without consent", page.locator("#next").is_disabled() and not posts)
        page.locator("#next").click(force=True); page.wait_for_timeout(200)
        check("default flow: a forced tap on the disabled Submit sends nothing", step(page) == "quote" and not posts)
        page.locator("label.consent").click(); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(500)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("default flow: payload carries the defaults", len(posts) == 1 and body.get("rating") == 5 and len(body.get("results", [])) == 7
              and body.get("liked") == ["Dedicated BDM team", "Broker Hub briefings", "Offline guaranteed leads"]
              and body.get("recommend") == "Absolutely yes" and body.get("consent") is True and body.get("publishable") is True, body)
        check("payload: exactly the expected keys plus name, developer, stars and the card image, with no project, title, speed or photo",
              sorted(body.keys()) == sorted(POST_KEYS), sorted(k for k in body.keys() if k != "cardImage"))
        ctx.close()

        # ---- 4. preset=none ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, PERSONAL + "&preset=none")
        check("preset=none: no stars selected and Continue needs a star tap", page.locator("#stars .star.on").count() == 0
              and page.locator("#next").is_disabled() and page.locator("#need").inner_text() == "Tap a star to continue"
              and page.locator("#starLabel").inner_text() == "Tap a star")
        check("preset=none: still straight on the first question with the greeting", step(page) == "rating"
              and "Hi Sara" in page.locator("#h-rating").inner_text() and not page.evaluate("document.getElementById('who').open"))
        page.locator('#stars [data-id="4"]').click(); nxt(page)
        check("preset=none: no results ticked", pressed(page, "resultsChips") == [] and page.locator("#next").is_disabled())
        page.locator('#resultsChips [data-id="sales"]').click(); nxt(page)
        check("preset=none: no liked ticked", pressed(page, "likedChips") == [] and page.locator("#likedHint").inner_text() == "0 of 3 selected")
        page.locator('#likedChips [data-id="crm"]').click(); nxt(page)
        check("preset=none: no recommend answer selected", page.locator('#recChips [aria-checked="true"]').count() == 0 and page.locator("#next").is_disabled())
        page.locator('#recChips [data-id="absolutely"]').click(); nxt(page)
        check("preset=none: quote uses only what was tapped, consent unticked", "faster sales" in page.input_value("#f-quote")
              and "quality broker leads" not in page.input_value("#f-quote") and not page.is_checked("#f-consent"), page.input_value("#f-quote"))
        ctx.close()

        # ---- 5. Missing params: details open ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, "")
        check("no params: generic greeting, still no intro", page.locator("#h-rating").inner_text().strip() == "Thank you for being with Invespy" and step(page) == "rating")
        check("no params: details fields open (Your name, Developer)", page.evaluate("document.getElementById('who').open")
              and page.locator("#f-name").is_visible() and page.locator("#f-company").is_visible()
              and page.evaluate("[...document.querySelectorAll('#who .field label')].map(l => l.textContent.trim())") == ["Your name", "Developer"])
        check("no params: Continue disabled until name and developer are typed", page.locator("#next").is_disabled()
              and page.locator("#need").inner_text() == "Please add your name and developer")
        page.fill("#f-name", "Example Client"); page.fill("#f-company", "Example Developer")
        check("no params: Continue enabled once filled", page.locator("#next").is_enabled())
        check("no params: greeting updates live", "Hi Example" in page.locator("#h-rating").inner_text())
        page.screenshot(path=str(OUT / "missing-params.png"))
        nxt(page)
        check("no params: moves to results", step(page) == "results")
        ctx.close()
        for query, label in (("?dev=Example%20Developer", "only dev"), ("?name=Sara%20Example", "only name")):
            ctx, page, _ = new_page(browser, base)
            open_form(page, base, query)
            check("%s: details fields open and Continue waits" % label, page.evaluate("document.getElementById('who').open")
                  and page.locator("#f-name").is_visible() and page.locator("#next").is_disabled())
            ctx.close()

        # ---- 6. Draft restore keeps the visitor's own choices ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, PERSONAL)
        page.locator('#stars [data-id="4"]').click(); nxt(page)
        page.locator('#resultsChips [data-id="cost"]').click(); page.locator('#resultsChips [data-id="leads"]').click(); nxt(page)
        page.locator('#likedChips [data-id="hub"]').click(); nxt(page)
        page.locator('#recChips [data-id="maybe"]').click(); nxt(page)
        page.locator("label.consent").click()
        check("draft: consent ticked by the visitor before the refresh", page.is_checked("#f-consent"))
        page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(250)
        check("draft: refresh keeps the step", step(page) == "quote")
        check("draft: consent is never restored ticked", not page.is_checked("#f-consent") and page.locator("#next").is_disabled())
        go_to(page, "rating")
        ok = page.locator('#stars [data-id="4"]').get_attribute("aria-checked") == "true"
        go_to(page, "results"); r = pressed(page, "resultsChips")
        go_to(page, "liked"); l = pressed(page, "likedChips")
        go_to(page, "recommend"); m = page.locator('#recChips [data-id="maybe"]').get_attribute("aria-checked") == "true"
        check("draft: restore keeps user changes, defaults do not overwrite unticked answers", ok and r == RES_IDS[1:6] and l == ["bdm", "offline"] and m, (ok, r, l, m))
        go_to(page, "results"); set_chips(page, "resultsChips", []); page.fill("#f-other", "More site visits")
        page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(250)
        check("draft: an emptied results step stays empty after a refresh", step(page) == "results" and pressed(page, "resultsChips") == []
              and page.input_value("#f-other") == "More site visits")
        ctx.close()

        # ---- 7. Older drafts and older links ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, PERSONAL)
        old = {"sig": "Example Developer|Sara Example|Example Tower|rayan", "state": {
            "step": "recommend", "company": "Old Co", "contact": "Old Name", "project": "Example Tower", "jobTitle": "Sales Director",
            "rating": 4, "results": ["leads"], "liked": ["crm"], "recommend": "yes", "speed": "month", "photo": "data:image/jpeg;base64,AAAA",
            "consent": True, "quote": "Old quote for Example Tower.", "quoteEdited": True}}
        page.evaluate("([k, k2, v]) => { localStorage.clear(); localStorage.setItem(k, JSON.stringify(v)); localStorage.removeItem(k2); }", [OLD_KEY, KEY, old])
        page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(250)
        check("old v1 draft: ignored and removed, page starts clean with the defaults", step(page) == "rating"
              and page.evaluate("k => localStorage.getItem(k) === null", OLD_KEY) and page.input_value("#f-company") == "Example Developer"
              and page.locator("#stars .star.on").count() == 5 and not page.is_checked("#f-consent"))
        legacy = {"sig": "Example Developer|Sara Example|rayan|", "state": {
            "step": "speed", "rating": 5, "results": ["leads", "bogus", "leads"], "liked": ["crm", "bdm", "hub", "fast", "nope"], "recommend": "yes",
            "speed": "month", "project": "Example Tower", "jobTitle": "Sales Director", "photo": "data:image/jpeg;base64,AAAA", "consent": True}}
        page.evaluate("([k, v]) => localStorage.setItem(k, JSON.stringify(v))", [KEY, legacy])
        page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(250)
        check("draft with leftover fields: unknown step falls back to the first question", step(page) == "rating" and not page.is_checked("#f-consent"))
        go_to(page, "results"); r = pressed(page, "resultsChips")
        go_to(page, "liked"); l = pressed(page, "likedChips")
        go_to(page, "recommend")
        check("draft with leftover fields: bad ids dropped, liked capped at 3, 'yes' treated as Absolutely yes", r == ["leads"] and sorted(l) == ["bdm", "crm", "hub"]
              and page.locator('#recChips [data-id="absolutely"]').get_attribute("aria-checked") == "true", (r, l))
        page.evaluate("localStorage.setItem('%s', '{not json')" % KEY)
        page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(200)
        check("corrupt draft: page still loads with the defaults", step(page) == "rating" and page.locator("#stars .star.on").count() == 5)
        ctx.close()
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Sara%20Example&project=Example%20Tower&title=Sales%20Director&speed=month&ref=joseph")
        check("old link with project= and title=: ignored, lands on the first question", step(page) == "rating"
              and "Example Tower" not in page.locator("body").inner_text() and "Sales Director" not in page.locator("body").inner_text()
              and not page.evaluate("document.getElementById('who').open"))
        full_flow(page)
        stray_quote = page.input_value("#f-quote")
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("old link with project= and title=: clean quote and payload", "Example Tower" not in stray_quote and sorted(body.keys()) == sorted(POST_KEYS)
              and "Example Tower" not in json.dumps({k: v for k, v in body.items() if k != "pageUrl"}) and body.get("ref") == "joseph", body)
        ctx.close()

        # ---- 8. Nothing left of project, title, speed, photo ----
        ctx, page, _ = new_page(browser, base)
        open_form(page, base, PERSONAL)
        gone = page.evaluate("""() => ['f-project', 'f-title', 'f-photo', 'pickPhoto', 'rmPhoto', 'avatar', 'speedChips', 'l-speed', 'mailNote']
            .filter(id => document.getElementById(id))""")
        check("UI: project, title, photo and speed controls are gone", not gone and page.locator("input[type=file]").count() == 0, gone)
        texts = page.evaluate("""() => [...document.querySelectorAll('.step')].map(s => s.textContent.replace(/Higher project visibility/g, '')).join(' ').toLowerCase()""")
        words = [w for w in ("project", "job title", "photo", "logo", "how quickly", "first week", "first month", "still early") if w in texts]
        check("UI: no project, job title, photo, logo or speed wording on any step", not words, words)
        check("UI: consent wording no longer mentions a photo", page.locator("label.consent .t").inner_text()
              == "I agree that Invespy may publish this testimonial, my name and my company name on its website and social media.")
        keys = page.evaluate("Object.keys(InvespyCard.normalize({company:'A', name:'B', title:'T', jobTitle:'T', project:'P', tag:'G', photo:'x', photoDataUrl:'x', logo:'y', rating:5, quote:'Q'})).sort()")
        check("card: engine keeps only company, name, rating, quote, example", keys == ["company", "example", "name", "quote", "rating"], keys)
        same = page.evaluate("""async () => {
            const a = {company: 'Example Developer', name: 'Example Client', rating: 5, quote: 'Example quote about Invespy.', example: true};
            const b = Object.assign({title: 'Sales Director', jobTitle: 'Sales Director', project: 'Example Tower', tag: 'Example Tower',
              photo: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
              logo: 'https://example.com/logo.png'}, a);
            await InvespyCard.ready(a);
            return ['portrait', 'square', 'story'].every(s => InvespyCard.toDataURL(a, s) === InvespyCard.toDataURL(b, s));
        }""")
        check("card: stray title, project, tag, photo and logo change nothing (pixel identical, all 3 sizes)", same)
        check("composer: SPEED is no longer exported", page.evaluate("!('SPEED' in InvespyQuote) && InvespyQuote.RECOMMEND.map(o => o.id).join() === 'absolutely,maybe'"))
        ctx.close()
        gs = (ROOT / "apps-script" / "Code.gs").read_text(encoding="utf-8")
        cols = re.findall(r"'(\w+)'", re.search(r"var COLUMNS = \[(.*?)\];", gs, re.S).group(1))
        check("sheet: columns are exactly the new list", cols == SHEET_COLUMNS, cols)
        feed_keys = re.findall(r"^\s{6}(\w+):", re.search(r"out\.push\(\{(.*?)\}\);", gs, re.S).group(1), re.M)
        check("sheet: published feed has no title, project or photo", feed_keys == ["id", "company", "name", "rating", "quote", "consent", "approved", "date"], feed_keys)
        low = gs.lower()
        low = low.replace("higher project visibility", "")  # a real results label in the testEmail() sample
        left = [w for w in ("photo", "jobtitle", "project", "speed", "logo") if w in low]
        check("sheet: Apps Script has no photo, title, project or speed handling", not left, left)

        # ---- 9. Very long developer and name, ENDPOINT empty fallback, 320px wide ----
        from urllib.parse import quote
        q = "?dev=%s&name=%s&ref=joseph" % (quote(LONG_COMPANY), quote(LONG_NAME))
        for width in (390, 320):
            ctx, page, posts = new_page(browser, base, viewport={"width": width, "height": 740})
            open_form(page, base, q)
            flow = []
            full_flow(page, ("leads", "meetings", "sales", "intl", "visibility"), ("bdm", "hub", "crm"), overflow=flow)
            check("long names at %dpx: no horizontal overflow on any step" % width, len(flow) == 5 and all(ok for _, ok in flow), flow)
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
                check("fallback JSON: exactly the payload fields", sorted(data.keys()) == sorted(PAYLOAD_KEYS), sorted(data.keys()))
                check("fallback JSON: values correct", data["ref"] == "joseph" and data["company"] == LONG_COMPANY[:70].strip() and data["rating"] == 5
                      and data["consent"] is True and data["publishable"] is True and len(data["results"]) == 5 and len(data["liked"]) == 3)
                with page.expect_download() as dl:
                    page.locator('[data-dl="story"]').click()
                check("download: story PNG is produced", dl.value.suggested_filename.endswith("1080x1920.png"), dl.value.suggested_filename)
                page.screenshot(path=str(OUT / "long-names-fallback.png"), full_page=True)
                # after a refresh the thank-you screen and the fallback are still there
                page.reload(wait_until="domcontentloaded"); page.wait_for_function("window.InvespyQuote"); page.wait_for_timeout(300)
                check("unsent response survives a refresh", step(page) == "done" and page.locator("#fallback").is_visible())
                for size in ("portrait", "square", "story"):
                    url = page.evaluate("async s => { const d = {company: %s, name: %s, rating: 5, quote: InvespyQuote.compose({results: InvespyQuote.RESULTS.map(o => o.id), liked:['bdm','hub','crm'], recommend:'absolutely'}, 0), example: true}; await InvespyCard.ready(d); return InvespyCard.toDataURL(d, s); }"
                                        % (json.dumps(LONG_COMPANY), json.dumps(LONG_NAME)), size)
                    (OUT / ("card-long-%s.png" % size)).write_bytes(base64.b64decode(url.split(",", 1)[1]))
                url = page.evaluate("async () => { const d = {company: 'Example Developer', name: '', rating: 5, quote: 'Example quote about Invespy.', example: true}; await InvespyCard.ready(d); return InvespyCard.toDataURL(d, 'square'); }")
                (OUT / "card-no-name-square.png").write_bytes(base64.b64decode(url.split(",", 1)[1]))
            ctx.close()

        # ---- 10. Two-star private path ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client&ref=gaelle")
        check("5 stars pre-selected: Continue goes to the results step", page.locator("#count").inner_text() == "1 of 5" and (nxt(page) or step(page) == "results"))
        page.locator("#back").click(); page.wait_for_timeout(120)
        page.locator('#stars [data-id="2"]').click()
        check("2 stars: progress shows 1 of 2", page.locator("#count").inner_text() == "1 of 2" and page.locator("#starLabel").inner_text() == "Could be better")
        nxt(page)
        check("2 stars: private feedback step, 2 of 2", step(page) == "feedback" and "honest" in page.locator("#h-feedback").inner_text()
              and page.locator("#count").inner_text() == "2 of 2")
        page.screenshot(path=str(OUT / "two-star-feedback.png"))
        page.locator("#back").click(); page.wait_for_timeout(120)
        page.locator('#stars [data-id="5"]').click(); nxt(page)
        check("back to 5 stars: full flow again with the pre-ticked answers intact", step(page) == "results" and pressed(page, "resultsChips") == RES_IDS
              and page.locator("#count").inner_text() == "2 of 5")
        page.locator("#back").click(); page.wait_for_timeout(120)
        page.locator('#stars [data-id="2"]').click(); nxt(page)
        page.fill("#f-feedback", "The reporting could be clearer.")
        check("2 stars: submit needs no consent", page.locator("#next").is_enabled() and page.locator("#next").inner_text() == "Send private feedback")
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("2 stars: one POST as text/plain", len(posts) == 1 and posts[0]["method"] == "POST" and posts[0]["type"].startswith("text/plain"), posts[:1])
        check("2 stars: payload is private and carries none of the pre-ticked answers", body.get("publishable") is False and body.get("consent") is False
              and body.get("quote") == "" and body.get("results") == [] and body.get("liked") == [] and body.get("recommend") == ""
              and body.get("privateFeedback") == "The reporting could be clearer." and body.get("rating") == 2 and body.get("ref") == "gaelle", body)
        check("2 stars: thank-you has no card, download or share", page.locator("#cardZone").is_hidden() and page.locator("#fallback").is_hidden()
              and "honesty" in page.locator("#h-done").inner_text())
        page.screenshot(path=str(OUT / "two-star-thank-you.png"))
        ctx.close()
        for stars in (1, 3):
            ctx, page, _ = new_page(browser, base)
            open_form(page, base, PERSONAL)
            page.locator('#stars [data-id="%d"]' % stars).click(); nxt(page)
            check("%d star(s): private feedback path" % stars, step(page) == "feedback")
            ctx.close()

        # ---- 11. Endpoint success, quote tools ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, PERSONAL)
        full_flow(page, consent=False)
        v1 = page.input_value("#f-quote")
        page.locator("#remix").click(); v2 = page.input_value("#f-quote")
        page.locator("#remix").click(); v3 = page.input_value("#f-quote")
        page.locator("#remix").click(); v4 = page.input_value("#f-quote")
        check("remix: cycles through 3 distinct versions and back, matching the composer", [v1, v2, v3] == all_ticked and v4 == v1, [v1, v2, v3])
        page.fill("#f-quote", "My own words about Invespy, typed by hand for this test.")
        page.locator("#back").click(); page.wait_for_timeout(120); nxt(page)
        check("edited quote is kept when going back and forth", page.input_value("#f-quote").startswith("My own words"))
        page.locator("#resetQ").click()
        check("reset restores the composed quote", page.input_value("#f-quote") == v1)
        check("consent unchecked by default and Submit disabled", not page.is_checked("#f-consent") and page.locator("#next").is_disabled())
        page.locator("label.consent").click()
        page.screenshot(path=str(OUT / "quote-step.png"), full_page=True)
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(600)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("success: exactly one POST, text/plain JSON", len(posts) == 1 and posts[0]["type"].startswith("text/plain"))
        check("success: payload publishable, recommend label is 'Absolutely yes'", body.get("publishable") is True and body.get("consent") is True
              and body.get("recommend") == "Absolutely yes" and body.get("company") == "Example Developer" and body.get("contact") == "Sara Example", body)
        check("success: card shown, fallback hidden", page.locator("#cardZone").is_visible() and page.locator("#fallback").is_hidden()
              and page.locator("#h-done").inner_text() == "Thank you, Sara!")
        page.screenshot(path=str(OUT / "success-thank-you.png"), full_page=True)
        ctx.close()

        # ---- 12. Endpoint failure: fallback with email ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT, mode="fail", email="team@example.com")
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client")
        full_flow(page)
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        href = page.locator("#mailBtn").get_attribute("href") or ""
        check("failed request: fallback shown with retry, email and download", len(posts) == 1 and page.locator("#fallback").is_visible()
              and page.locator("#retry").is_visible() and page.locator("#mailBtn").is_visible() and page.locator("#jsonBtn").is_visible())
        check("failed request: mailto carries the JSON and ends with Best Regards", href.startswith("mailto:team@example.com?subject=")
              and "%22quote%22" in href and "Best%20Regards%2C" in href and "photo" not in href.lower() and len(href) < 6000, len(href))
        check("failed request: card is still offered", page.locator("#cardZone").is_visible())
        ctx.close()

        # ---- 13. Offline ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Example%20Client")
        full_flow(page)
        ctx.set_offline(True)
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        check("offline: fallback shown and data kept", page.locator("#fallback").is_visible() and not posts
              and page.evaluate("k => JSON.parse(localStorage.getItem(k)).state.payload.quote.length > 20", KEY))
        ctx.set_offline(False)
        page.locator("#retry").click(); page.wait_for_timeout(500)
        check("offline then online: Try sending again succeeds", len(posts) == 1 and page.locator("#fallback").is_hidden())
        ctx.close()

        # ---- 14. Demo never posts or stores; honeypot never posts ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?demo=1")
        check("demo: EXAMPLE data prefilled and tagged, straight on the first question", page.input_value("#f-company") == "Example Developer"
              and page.locator("#demoTag").is_visible() and step(page) == "rating" and page.locator("#stars .star.on").count() == 5
              and "Hi Example" in page.locator("#h-rating").inner_text())
        for _ in range(4):
            nxt(page)
        check("demo: consent still unticked", step(page) == "quote" and not page.is_checked("#f-consent") and page.locator("#next").is_disabled())
        page.locator("label.consent").click(); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        check("demo: no request to the endpoint and no draft stored", not posts and page.evaluate("k => localStorage.getItem(k) === null", KEY)
              and "example preview" in page.locator("#doneSub").inner_text())
        ctx.close()
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Spam&name=Bot")
        page.evaluate("document.getElementById('website').value = 'http://spam.test'")
        full_flow(page); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(300)
        check("honeypot: filled trap means nothing is posted", not posts)
        ctx.close()

        # ---- 15. Keyboard, liked limit, reduced motion, markup injection (starting empty with preset=none) ----
        ctx, page, _ = new_page(browser, base, reduced_motion="reduce", viewport={"width": 1280, "height": 800}, is_mobile=False, has_touch=False)
        open_form(page, base, "?dev=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E&name=Example%20Client&preset=none")
        check("markup in params is shown as text, never run", page.locator("img").count() == 0 and "img src=x" in page.input_value("#f-company"))
        page.locator('#stars [data-id="1"]').focus()
        for _ in range(4):
            page.keyboard.press("ArrowRight")
        check("keyboard: arrow keys move the rating to 5", page.locator('#stars [data-id="5"]').get_attribute("aria-checked") == "true")
        page.locator("#next").focus(); page.keyboard.press("Enter"); page.wait_for_timeout(100)
        check("keyboard: Enter on Continue advances and focus lands on the heading", step(page) == "results"
              and page.evaluate("document.activeElement.id") == "h-results")
        page.locator('#resultsChips [data-id="leads"]').focus(); page.keyboard.press("Space")
        check("keyboard: Space ticks a chip", pressed(page, "resultsChips") == ["leads"])
        nxt(page)
        for cid in ("bdm", "hub", "offline", "fast"):
            page.locator('#likedChips [data-id="%s"]' % cid).click()
        check("liked: fourth pick is refused with a hint", page.locator('#likedChips [aria-pressed="true"]').count() == 3
              and "up to 3" in page.locator("#likedHint").inner_text())
        nxt(page); page.locator('#recChips [data-id="absolutely"]').focus(); page.keyboard.press("ArrowDown"); page.wait_for_timeout(80)
        check("keyboard: arrow keys move between the two recommend answers", page.locator('#recChips [data-id="maybe"]').get_attribute("aria-checked") == "true")
        nxt(page)
        check("maybe: quote has no recommendation sentence", "recommend" not in page.input_value("#f-quote").lower(), page.input_value("#f-quote"))
        page.locator("label.consent").click(); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(500)
        blank = page.evaluate("(() => { const c = document.getElementById('confetti'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4) if (d[i]) return false; return true; })()")
        check("reduced motion: no confetti drawn", blank)
        labelled = page.evaluate("""() => [...document.querySelectorAll('input:not(#website), textarea, button')]
            .filter(e => !(e.labels && e.labels.length) && !e.getAttribute('aria-label') && !e.textContent.trim()).map(e => e.id || e.className)""")
        check("accessibility: every control has a label or text", not labelled, labelled)
        ctx.close()

        # ---- 16. Tap targets on mobile ----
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

        # ---- 17. Embed ----
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("embed: " + m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append("embed pageerror: " + str(e)))
        page.goto(base + "/embed/testimonials-embed.html", wait_until="domcontentloaded")
        page.wait_for_selector(".ivt-card"); page.wait_for_timeout(600)
        check("embed: 3 example cards, each with an EXAMPLE tag", page.locator(".ivt-card").count() == 3 and page.locator(".ivt-ex").count() == 3)
        check("embed: name on the first line, developer on the second", page.locator(".ivt-card").first.locator(".ivt-name").inner_text() == "Example Client"
              and page.locator(".ivt-card").first.locator(".ivt-role").inner_text() == "Example Developer")
        check("embed: no avatar, photo or project pill", page.locator(".ivt-av, .ivt-pill, .ivt-card img").count() == 0)
        check("embed: no JSON-LD for example entries", page.locator("#ivt-jsonld").count() == 0)
        page.screenshot(path=str(OUT / "embed-carousel-desktop.png"))
        page.locator(".ivt-next").click(); page.wait_for_timeout(700)
        check("embed: next arrow moves the carousel", page.locator('.ivt-dots [aria-current="true"]').get_attribute("aria-label").startswith("Show testimonial 2"))
        ctx.close()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("embed wall: " + m.text) if m.type == "error" else None)
        wall = (ROOT / "embed" / "testimonials-embed.html").read_text(encoding="utf-8").replace('data-layout="carousel" aria-labelledby', 'data-layout="wall" aria-labelledby')
        page.route("**/testimonials-embed.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=wall))
        page.goto(base + "/embed/testimonials-embed.html", wait_until="domcontentloaded")
        page.wait_for_selector(".ivt-card"); page.wait_for_timeout(500)
        check("embed: wall layout shows all 3 cards and hides arrows and dots", page.locator(".ivt-card").count() == 3
              and all(page.locator(".ivt-card").nth(i).is_visible() for i in range(3)) and page.locator(".ivt-arrow").first.is_hidden()
              and page.locator(".ivt-dots").is_hidden())
        page.screenshot(path=str(OUT / "embed-wall-desktop.png"))
        ctx.close()
        ctx = browser.new_context(**MOBILE)
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("embed: " + m.text) if m.type == "error" else None)
        real = {"ok": True, "testimonials": [
            {"id": "r1", "company": "Example Developer", "name": "Example Client", "title": "Sales Director", "project": "Example Tower",
             "rating": 5, "quote": "<b>Bold</b> quote text for the markup test.", "photo": "https://example.com/p.jpg", "date": "2026-01-15"},
            {"id": "r2", "company": "Sample Properties", "name": "", "rating": 4, "quote": "Second quote.", "date": "2026-01-10"}]}
        page.route("**/testimonials.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(real)))
        page.goto(base + "/embed/testimonials-embed.html", wait_until="domcontentloaded")
        page.wait_for_selector(".ivt-card"); page.wait_for_timeout(500)
        ld = json.loads(page.locator("#ivt-jsonld").inner_text()) if page.locator("#ivt-jsonld").count() else {}
        check("embed: Apps Script envelope is read, JSON-LD has AggregateRating and Reviews",
              ld.get("aggregateRating", {}).get("ratingValue") == "4.5" and len(ld.get("review", [])) == 2 and ld["review"][0]["@type"] == "Review", ld)
        text = page.locator("#invespy-testimonials").inner_text()
        check("embed: stray title, project and photo in the data are ignored", page.locator(".ivt-card img").count() == 0
              and "Sales Director" not in text and "Example Tower" not in text and "jobTitle" not in json.dumps(ld) and "Example Tower" not in json.dumps(ld))
        check("embed: quote markup is text only; a card without a name shows the developer once", page.locator(".ivt-quote b").count() == 0
              and page.locator(".ivt-card").nth(1).locator(".ivt-name").inner_text() == "Sample Properties"
              and page.locator(".ivt-card").nth(1).locator(".ivt-role").count() == 0)
        check("embed: no horizontal page overflow on mobile", no_overflow(page))
        page.screenshot(path=str(OUT / "embed-carousel-mobile.png"))
        ctx.close()

        # ---- 18. Link builder ----
        ctx = browser.new_context(viewport={"width": 1100, "height": 900})
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append("builder: " + m.text) if m.type == "error" else None)
        page.goto(base + "/link-builder.html", wait_until="domcontentloaded")
        check("link builder: only Developer and Contact name fields, no project or title", page.locator("#project, #title").count() == 0
              and page.evaluate("[...document.querySelectorAll('.card label[for]')].map(l => l.textContent.trim())")
              == ["Page address (base URL)", "Developer", "Contact name", "Pre-tick answers"])
        page.fill("#company", "Example Developer & Co"); page.fill("#contact", "Sara Example"); page.locator('[data-ref="joseph"]').click()
        link = page.input_value("#link")
        check("link builder: 'Pre-tick answers' is on by default and the link has no preset param", page.is_checked("#preset")
              and link == "https://rayankabbani93.github.io/invespy-testimonials/?dev=Example%20Developer%20%26%20Co&name=Sara%20Example&ref=joseph", link)
        page.locator('label[for="preset"]').click()
        off = page.input_value("#link")
        check("link builder: turning the toggle off adds preset=none", not page.is_checked("#preset") and off == link + "&preset=none"
              and off in page.input_value("#wa") and off in page.input_value("#mail"), off)
        page.locator("#preset").check()
        check("link builder: turning it back on removes preset=none", page.input_value("#link") == link)
        mail = page.input_value("#mail")
        check("link builder: email ends with Best Regards and the sender", mail.rstrip().endswith("Best Regards,\nJoseph") and link in mail and mail.startswith("Hi Sara,"))
        check("link builder: WhatsApp text has the link and greeting", link in page.input_value("#wa") and page.input_value("#wa").startswith("Hi Sara, it is Joseph from Invespy."))
        check("link builder: warning hidden when developer and contact are filled", page.locator("#warn").is_hidden())
        page.screenshot(path=str(OUT / "link-builder.png"), full_page=True)
        (OUT / "link-builder-texts.txt").write_text("LINK\n%s\n\nLINK WITH PRE-TICK OFF\n%s\n\nWHATSAPP\n%s\n\nSUBJECT\n%s\n\nEMAIL\n%s\n" % (
            link, off, page.input_value("#wa"), page.input_value("#subj"), mail), encoding="utf-8")
        # the generated links open the form as intended
        ctx2, page2, _ = new_page(browser, base)
        open_form(page2, base, link[link.index("?"):])
        check("link builder: generated link goes straight in, prefilled and pre-ticked", page2.input_value("#f-company") == "Example Developer & Co"
              and "Hi Sara" in page2.locator("#h-rating").inner_text() and not page2.evaluate("document.getElementById('who').open")
              and page2.locator("#stars .star.on").count() == 5 and step(page2) == "rating")
        ctx2.close()
        ctx2, page2, _ = new_page(browser, base)
        open_form(page2, base, off[off.index("?"):])
        check("link builder: the preset=none link starts empty", page2.locator("#stars .star.on").count() == 0 and page2.locator("#next").is_disabled()
              and "Hi Sara" in page2.locator("#h-rating").inner_text())
        ctx2.close(); ctx.close()

        # ---- 18b. Card image in the POST (email to Rayan) ----
        def image_info(body):
            url = body.get("cardImage") or ""
            head, _, b64 = url.partition(",")
            raw = base64.b64decode(b64) if b64 else b""
            size = None
            if raw[:8] == b"\x89PNG\r\n\x1a\n":
                size = struct.unpack(">II", raw[16:24])
            elif raw[:2] == b"\xff\xd8":
                i = 2
                while i < len(raw) - 9:
                    if raw[i] != 0xFF:
                        i += 1; continue
                    marker = raw[i + 1]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        h, w = struct.unpack(">HH", raw[i + 5:i + 9]); size = (w, h); break
                    i += 2 + struct.unpack(">H", raw[i + 2:i + 4])[0]
            return head, raw, size

        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, "?dev=Example%20Developer&name=Sara%20Example&ref=gaelle")
        full_flow(page, results_ids=["leads", "meetings", "sales"], liked_ids=["fast", "crm"], rec="maybe")
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(600)
        body = json.loads(posts[0]["body"]) if posts else {}
        head, raw, size = image_info(body)
        check("card email: one POST, text/plain", len(posts) == 1 and posts[0]["method"] == "POST" and posts[0]["type"].startswith("text/plain"))
        check("card email: payload has every detail (name, developer, ref, stars, results, liked, recommend, quote, consent, user agent)",
              body.get("name") == "Sara Example" and body.get("developer") == "Example Developer" and body.get("ref") == "gaelle"
              and body.get("stars") == 5 and body.get("rating") == 5 and body.get("contact") == "Sara Example" and body.get("company") == "Example Developer"
              and body.get("results") == ["Quality broker leads", "Booked broker meetings", "Faster sales"]
              and sorted(body.get("liked", [])) == ["Fast responsiveness", "The developer backend and CRM"] and body.get("recommend") == "Maybe"
              and len(body.get("quote", "")) > 20 and body.get("consent") is True and bool(body.get("userAgent")) and bool(body.get("id"))
              and bool(body.get("timestamp")), {k: v for k, v in body.items() if k != "cardImage"})
        check("card email: card image is a real 1080x1350 PNG or JPEG under the size limit",
              head in ("data:image/png;base64", "data:image/jpeg;base64") and size == (1080, 1350)
              and body.get("cardImageType") == head[5:].split(";")[0] and len(raw) < 3 * 1024 * 1024, (head, size, len(raw), body.get("cardImageType")))
        print("      card image sent: %s, %d KB" % (head, len(raw) // 1024))
        (OUT / "posted-card-image").with_suffix(".jpg" if "jpeg" in head else ".png").write_bytes(raw)
        check("card email: success shown, fallback hidden", page.locator("#fallback").is_hidden() and "with the Invespy team" in page.locator("#doneSub").inner_text())
        stored = page.evaluate("k => localStorage.getItem(k)", KEY) or ""
        check("card email: the stored draft and the JSON download do not hold the image", "cardImage" not in stored and len(stored) < 20000, len(stored))
        ctx.close()

        # ---- 18c. Opaque Apps Script style answer (redirect to another origin) counts as sent ----
        ctx = browser.new_context(accept_downloads=True, **MOBILE)
        posts2 = []
        html = (ROOT / "index.html").read_text(encoding="utf-8").replace('const ENDPOINT = "%s";' % LIVE_ENDPOINT, 'const ENDPOINT = "https://script.example.test/macros/s/abc/exec";')
        ctx.route("**/index.html*", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        def redirect_hit(route):
            posts2.append(route.request.post_data)
            route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        # Playwright cannot route the redirect hop of a no-cors POST, so the mock answers like the final
        # Apps Script page: 200 JSON without CORS headers, which the browser hands to the page as an opaque response.
        ctx.route("https://script.example.test/**", redirect_hit)
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        open_form(page, base, PERSONAL)
        full_flow(page); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(800)
        b2 = json.loads(posts2[0]) if posts2 else {}
        check("opaque response: redirected answer is treated as sent, success shown, no retry panel", len(posts2) == 1
              and page.locator("#fallback").is_hidden() and "with the Invespy team" in page.locator("#doneSub").inner_text() and not errs, (len(posts2), errs))
        check("opaque response: the card image went with the POST", (b2.get("cardImage") or "").startswith("data:image/"))
        ctx.close()

        # ---- 18d. Network error: retry panel, and Try sending again posts the same id with the card ----
        state = {"fail": True}
        ctx = browser.new_context(accept_downloads=True, **MOBILE)
        posts3 = []
        html = (ROOT / "index.html").read_text(encoding="utf-8").replace('const ENDPOINT = "%s";' % LIVE_ENDPOINT, 'const ENDPOINT = "%s";' % FAKE_ENDPOINT)
        ctx.route("**/index.html*", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        def flaky(route):
            posts3.append(route.request.post_data)
            if state["fail"]:
                route.abort("failed")
            else:
                route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        ctx.route("https://endpoint.test/**", flaky)
        page = ctx.new_page()
        page.on("console", lambda m: expected_network_errors.append(m.text) if m.type == "error" and "net::ERR_FAILED" in m.text
                else (console_errors.append(m.text) if m.type == "error" else None))
        page.on("pageerror", lambda e: console_errors.append("pageerror: " + str(e)))
        open_form(page, base, PERSONAL)
        full_flow(page); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(600)
        check("network error: retry panel shown with Try sending again", len(posts3) == 1 and page.locator("#fallback").is_visible()
              and page.locator("#retry").is_visible())
        state["fail"] = False
        page.locator("#retry").click(); page.wait_for_timeout(1500)
        p_a = json.loads(posts3[0]) if posts3 else {}
        p_b = json.loads(posts3[1]) if len(posts3) > 1 else {}
        check("network error: Try sending again posts again with the same id and the card image, then shows success",
              len(posts3) == 2 and p_a.get("id") == p_b.get("id") and (p_b.get("cardImage") or "").startswith("data:image/")
              and page.locator("#fallback").is_hidden(), len(posts3))
        ctx.close()

        # ---- 18e. JPEG fallback when the PNG is over 2 MB, and 1 to 3 stars send no card ----
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, PERSONAL)
        page.evaluate("""() => { const td = HTMLCanvasElement.prototype.toDataURL;
            HTMLCanvasElement.prototype.toDataURL = function (type, q) {
              const r = td.call(this, type, q);
              if ((!type || type === 'image/png') && this.width === 1080 && this.height === 1350) return r + 'A'.repeat(3 * 1024 * 1024);
              return r; }; }""")
        full_flow(page); nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(600)
        body = json.loads(posts[0]["body"]) if posts else {}
        head, raw, size = image_info(body)
        check("JPEG fallback: a PNG over 2 MB is sent as a 1080x1350 JPEG instead", head == "data:image/jpeg;base64"
              and body.get("cardImageType") == "image/jpeg" and size == (1080, 1350) and len(raw) < 2 * 1024 * 1024, (head, size, len(raw)))
        ctx.close()
        ctx, page, posts = new_page(browser, base, endpoint=FAKE_ENDPOINT)
        open_form(page, base, PERSONAL)
        page.locator('#stars [data-id="2"]').click(); nxt(page)
        page.fill("#f-feedback", "Example private feedback.")
        nxt(page)
        page.wait_for_selector('.step[data-step="done"]:not([hidden])'); page.wait_for_timeout(400)
        body = json.loads(posts[0]["body"]) if posts else {}
        check("private feedback: posted with every field, name and developer, and an empty card image", len(posts) == 1
              and sorted(body.keys()) == sorted(POST_KEYS) and body.get("cardImage") == "" and body.get("stars") == 2
              and body.get("name") == "Sara Example" and body.get("privateFeedback") == "Example private feedback.",
              sorted(k for k in body.keys() if k != "cardImage"))
        ctx.close()

        # ---- 18f. Apps Script source checks for the email ----
        gs = (ROOT / "apps-script" / "Code.gs").read_text(encoding="utf-8")
        check("apps script: emails rayan@invespy.com with the subject 'New Invespy testimonial: {name}, {developer}'",
              "var NOTIFY_EMAIL = 'rayan@invespy.com';" in gs and "'New Invespy testimonial: '" in gs and "MailApp.sendEmail(" in gs)
        check("apps script: card attached and shown inline, saved to the Drive folder, Submissions tab, testEmail, published feed",
              "attachments = [blob]" in gs and "inlineImages = { card: blob }" in gs and "cid:card" in gs
              and "var FOLDER_NAME = 'Invespy Testimonial Cards';" in gs and "var SHEET_NAME = 'Submissions';" in gs
              and "function testEmail()" in gs and "function setup()" in gs and "action === 'published'" in gs)
        services = sorted(set(re.findall(r"\b([A-Z][A-Za-z]+App|MailApp|LockService|PropertiesService|UrlFetchApp|CacheService|ScriptApp)\b", gs)))
        check("apps script: uses only the Sheet, Drive and Mail services (plus LockService)",
              set(services) <= {"SpreadsheetApp", "DriveApp", "MailApp", "LockService"}, services)
        gs_copy = OUT / "code-gs-syntax-check.js"
        gs_copy.write_text(gs, encoding="utf-8")
        syntax = subprocess.run(["node", "--check", str(gs_copy)], capture_output=True, text=True)
        check("apps script: syntax check passes", syntax.returncode == 0, syntax.stderr[-300:])

        browser.close()

    # ---- 19. render_cards.py --from-json ----
    export = OUT / "export-test.json"
    export.write_text(json.dumps([
        {"company": "Example Developer", "contact": "Example Client", "jobTitle": "Sales Director", "project": "Example Tower", "rating": 5,
         "quote": "Example quote one about Invespy.", "consent": True, "publishable": True, "approved": True, "example": True},
        {"company": "Sample Properties", "contact": "Sample Person", "rating": 5,
         "quote": "Example quote two.", "consent": "TRUE", "publishable": "TRUE", "approved": "FALSE", "example": "true"},
        {"company": "Demo Developments", "contact": "Demo Contact", "rating": 4, "quote": "No consent here.", "consent": False, "publishable": False},
        {"company": "Demo Developments", "contact": "Demo Contact", "rating": 2, "quote": "", "consent": False, "publishable": False,
         "privateFeedback": "Private."}]), encoding="utf-8")
    cards_out = OUT / "from-json"
    cards_out.mkdir(exist_ok=True)
    for f in cards_out.glob("*.png"):
        f.unlink()
    run = subprocess.run([sys.executable, str(ROOT / "cards" / "render_cards.py"), "--from-json", str(export), "--out", str(cards_out),
                          "--sizes", "square"], capture_output=True, text=True)
    made = sorted(p.name for p in cards_out.glob("*.png"))
    check("render_cards --from-json: only the 2 consented rows are rendered, named by developer",
          run.returncode == 0 and made == ["example-developer-1080x1080.png", "sample-properties-1080x1080.png"], (made, run.stderr[-300:]))
    for f in cards_out.glob("*.png"):
        f.unlink()
    run = subprocess.run([sys.executable, str(ROOT / "cards" / "render_cards.py"), "--from-json", str(export), "--out", str(cards_out),
                          "--sizes", "square", "--approved-only"], capture_output=True, text=True)
    made = sorted(p.name for p in cards_out.glob("*.png"))
    check("render_cards --approved-only: only the approved row is rendered", run.returncode == 0 and len(made) == 1, (made, run.stderr[-300:]))

    feed = OUT / "published-feed-test.json"
    feed.write_text(json.dumps({"ok": True, "testimonials": [
        {"id": "f1", "company": "Example Developer", "name": "Example Client", "rating": 5,
         "quote": "Feed shaped example quote about Invespy.", "date": "2026-01-15", "example": True},
        {"id": "f2", "company": "Sample Properties", "name": "Sample Person", "rating": 4,
         "quote": "Second feed shaped example quote.", "date": "2026-01-10", "example": True}]}), encoding="utf-8")
    for f in cards_out.glob("*.png"):
        f.unlink()
    run = subprocess.run([sys.executable, str(ROOT / "cards" / "render_cards.py"), "--from-json", str(feed), "--out", str(cards_out),
                          "--sizes", "square", "--approved-only"], capture_output=True, text=True)
    made = sorted(p.name for p in cards_out.glob("*.png"))
    check("render_cards --from-json: a saved published feed renders every row", run.returncode == 0 and len(made) == 2, (made, run.stderr[-300:]))
    sys.path.insert(0, str(ROOT / "cards"))
    import render_cards
    card = render_cards.normalize({"company": "A", "contact": "B", "jobTitle": "T", "project": "P", "photoUrl": "x", "logo": "y", "rating": 5, "quote": "Q"})
    check("render_cards: a row keeps only slug, company, name, rating, quote, example",
          sorted(card.keys()) == ["company", "example", "name", "quote", "rating", "slug"] and not hasattr(render_cards, "to_data_url"), sorted(card.keys()))
    examples = json.loads((ROOT / "cards" / "cards.example.json").read_text(encoding="utf-8"))
    embed_data = json.loads((ROOT / "embed" / "testimonials.json").read_text(encoding="utf-8"))["testimonials"]
    check("sample data: every entry is flagged EXAMPLE and has no title, project or photo",
          all(e.get("example") is True and not ({"title", "project", "photo", "logo", "jobTitle"} & set(e)) for e in examples + embed_data))

    check("no JavaScript console errors in any scenario", not console_errors, console_errors[:5])
    check("aborted POSTs log exactly two expected network lines (failure test and retry test) and no script error", len(expected_network_errors) == 2, expected_network_errors)
    srv.shutdown()

    failed = [r for r in results if not r[1]]
    (OUT / "results.txt").write_text("\n".join(("PASS  " if ok else "FAIL  ") + name for name, ok, _ in results)
                                     + "\n\n%d passed, %d failed\n" % (len(results) - len(failed), len(failed)), encoding="utf-8")
    print("\n%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
