#!/usr/bin/env python3
"""Render Invespy testimonial cards to PNG with the same engine the page uses.

The script opens index.html in headless Chromium and calls
window.InvespyCard.render(data, size), so the PNGs are identical to what a
client downloads from the thank-you screen.

Examples (run with /workspace/.venv-pw/bin/python):

  # 1. The three EXAMPLE cards, written to samples/
  python cards/render_cards.py

  # 2. Real cards from the Google Sheet export (JSON or CSV), written to out/
  python cards/render_cards.py --from-json submissions.json
  python cards/render_cards.py --from-json submissions.csv --approved-only

Only rows with consent true (and publishable not false) are rendered from an
export. Use --approved-only to also require the "approved" tick.
"""
import argparse
import base64
import csv
import json
import mimetypes
import re
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "index.html"
SIZES = {"portrait": (1080, 1350), "square": (1080, 1080), "story": (1080, 1920)}
TRUE_WORDS = {"true", "yes", "y", "1", "x", "checked"}


def truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or "").strip().lower() in TRUE_WORDS


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:60] or "card"


def pick(row: dict, *names):
    """First non-empty value among several possible column names (case-insensitive)."""
    lower = {str(k).strip().lower(): v for k, v in row.items()}
    for name in names:
        value = lower.get(name.lower())
        if value not in (None, ""):
            return value
    return ""


def to_data_url(src: str, base: Path) -> str:
    """Turn a local path or a URL into a data URL so the canvas is never tainted."""
    src = str(src or "").strip()
    if not src:
        return ""
    if src.startswith("data:"):
        return src
    # A Google Drive viewer link is a web page, not an image. Ask Drive for the image instead.
    # This only works once the file is shared by link, which happens when the row is approved.
    drive = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:export=\w+&)?id=)([\w-]{20,})", src)
    if drive:
        src = "https://drive.google.com/thumbnail?id=%s&sz=w400" % drive.group(1)
    try:
        if re.match(r"^https?://", src):
            req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read()
                mime = resp.headers.get_content_type() or "image/jpeg"
        else:
            path = Path(src)
            if not path.is_absolute():
                path = base / path
            raw = path.read_bytes()
            mime = mimetypes.guess_type(str(path))[0] or "image/png"
        if not mime.startswith("image/"):
            raise ValueError("not an image (%s)" % mime)
        return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))
    except Exception as exc:  # the card still renders, just without the image
        print("  note: image skipped (%s): %s" % (exc, src[:80]), file=sys.stderr)
        return ""


def normalize(row: dict, base: Path) -> dict:
    """Accepts the sheet columns, the payload shape or the embed shape."""
    return {
        "slug": pick(row, "slug"),
        "company": pick(row, "company", "developer", "dev"),
        "name": pick(row, "name", "contact"),
        "title": pick(row, "title", "jobTitle"),
        "project": pick(row, "project"),
        "rating": pick(row, "rating") or 5,
        "quote": pick(row, "quote"),
        "tag": pick(row, "tag"),
        "photo": to_data_url(pick(row, "photo", "photoDataUrl", "photoUrl"), base),
        "logo": to_data_url(pick(row, "logo"), base),
        "example": truthy(pick(row, "example")),
    }


def load_rows(path: Path):
    if path.suffix.lower() == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        if isinstance(data.get("testimonials"), list):
            # The published feed (?action=published) and the embed file: these rows are
            # already consented and approved, so mark them as such if the flags are absent.
            rows = []
            for row in data["testimonials"]:
                row = dict(row)
                row.setdefault("consent", True)
                row.setdefault("approved", True)
                rows.append(row)
            return rows
        for key in ("rows", "data", "items"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description="Render Invespy testimonial cards to PNG.")
    ap.add_argument("--cards", default=str(ROOT / "cards" / "cards.example.json"),
                    help="Card list to render as is (default: the EXAMPLE cards)")
    ap.add_argument("--from-json", dest="from_json",
                    help="Google Sheet export (JSON or CSV). Renders rows with consent true.")
    ap.add_argument("--approved-only", action="store_true",
                    help="With --from-json: also require the approved column to be ticked")
    ap.add_argument("--only", help="Render only the card with this slug")
    ap.add_argument("--sizes", default="portrait,square,story", help="Comma list: portrait,square,story")
    ap.add_argument("--out", help="Output folder (default: samples/ for examples, out/ for --from-json)")
    args = ap.parse_args()

    sizes = [s.strip() for s in args.sizes.split(",") if s.strip()]
    for s in sizes:
        if s not in SIZES:
            print("Unknown size: %s (use portrait, square or story)" % s, file=sys.stderr)
            return 2

    source = Path(args.from_json or args.cards).resolve()
    try:
        rows = load_rows(source)
    except Exception as exc:
        print("ERROR: could not read %s: %s" % (source, exc), file=sys.stderr)
        return 2

    skipped = 0
    if args.from_json:
        kept = []
        for row in rows:
            ok = truthy(pick(row, "consent"))
            if pick(row, "publishable") != "" and not truthy(pick(row, "publishable")):
                ok = False
            if args.approved_only and not truthy(pick(row, "approved")):
                ok = False
            if not str(pick(row, "quote")).strip():
                ok = False
            if ok:
                kept.append(row)
            else:
                skipped += 1
        rows = kept

    out_dir = Path(args.out).resolve() if args.out else ROOT / ("out" if args.from_json else "samples")
    out_dir.mkdir(parents=True, exist_ok=True)

    cards, seen = [], {}
    for row in rows:
        card = normalize(row, source.parent)
        slug = slugify(card["slug"] or "%s %s" % (card["company"], card["project"]))
        seen[slug] = seen.get(slug, 0) + 1
        if seen[slug] > 1:
            slug = "%s-%d" % (slug, seen[slug])
        card["slug"] = slug
        cards.append(card)
    if args.only:
        cards = [c for c in cards if c["slug"] == args.only]

    if not cards:
        print("Nothing to render (%d row(s) skipped: no consent, not publishable, not approved or no quote)." % skipped)
        return 0

    failures = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1200, "height": 900})
            page.goto(PAGE.as_uri(), wait_until="domcontentloaded")
            page.wait_for_function("window.InvespyCard && typeof window.InvespyCard.render === 'function'")
            for card in cards:
                for size in sizes:
                    w, h = SIZES[size]
                    target = out_dir / ("%s-%dx%d.png" % (card["slug"], w, h))
                    try:
                        url = page.evaluate(
                            "async ([d, s]) => { await InvespyCard.ready(d); return InvespyCard.toDataURL(d, s); }",
                            [card, size],
                        )
                        target.write_bytes(base64.b64decode(url.split(",", 1)[1]))
                        print(target)
                    except Exception as exc:
                        failures += 1
                        print("FAIL %s (%s): %s" % (card["slug"], size, exc), file=sys.stderr)
        finally:
            browser.close()
    if skipped:
        print("%d row(s) skipped: no consent, not publishable, not approved or no quote." % skipped)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
