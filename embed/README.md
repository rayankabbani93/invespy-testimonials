# Invespy testimonials section (for the website team)

A self-contained section: no libraries, no build step. It shows approved testimonials as a carousel or as a wall, and adds schema.org review markup for search engines.

Files: `testimonials-embed.html` (the section, wrapped in a small preview page) and `testimonials.json` (three EXAMPLE entries).

## How to paste

1. Open `testimonials-embed.html`. Copy everything between the two comment markers `COPY FROM HERE` and `TO HERE`. That is one `<section>`, one `<style>` and one `<script>`.
2. Paste it where the section should appear on the page.
3. Put `testimonials.json` next to the page, or change `DATA_URL` in the `CONFIG` block at the top of the script.
4. The site already loads Poppins. If a page does not, the section falls back to the system font.

To preview locally, serve the folder (for example `python3 -m http.server` inside `embed/`) and open `testimonials-embed.html`. Opening the file directly from disk does not work, because browsers block reading the JSON file that way.

## Data source

`CONFIG.DATA_URL` accepts either of these, in the same format:

- the static file `testimonials.json`, or
- the live feed from the Google Sheet: the Apps Script web app URL with `?action=published`. It returns only rows that have consent, are publishable and were ticked "approved".

```json
{ "testimonials": [
  { "id": "abc", "company": "…", "name": "…", "title": "…", "project": "…",
    "rating": 5, "quote": "…", "photo": "https://…", "date": "2026-01-15" }
] }
```

A plain array of the same objects also works. `photo` is optional: without it the card shows initials. Only `https://` image addresses (or embedded image data) are accepted.

## Layout

- Carousel (default): `<section … data-layout="carousel">`. Scroll-snap, arrows, dots, keyboard arrows, autoplay.
- Wall: `<section … data-layout="wall">`. A column layout that shows every card at once.

Autoplay pauses on hover, on keyboard focus and on touch, stops while the section is off screen, and is off for visitors who ask for reduced motion. Set `AUTOPLAY_MS: 0` to turn it off.

## How to restyle

Everything visual is a CSS variable at the top of the `.ivt` rule: `--ivt-bg`, `--ivt-text`, `--ivt-soft`, `--ivt-card`, `--ivt-line`, `--ivt-grad`, `--ivt-gold`, `--ivt-radius`, `--ivt-card-w`, `--ivt-max`, `--ivt-pad`, `--ivt-font`. All class names start with `ivt-`, so they do not clash with the site's styles. The heading and the line under it are plain HTML inside the section: edit them freely.

## Hide the example entries in production

The three entries in `testimonials.json` are placeholders, flagged `"example": true`, and each card shows an EXAMPLE tag. Before going live, do one of these:

- set `SHOW_EXAMPLES: false` in `CONFIG` (entries flagged as examples are then skipped), or
- replace the file content with real, approved entries, or
- point `DATA_URL` at the live feed, which never contains examples.

If there is nothing to show, the whole section stays hidden, so it can be pasted before the first testimonial is approved.

## SEO markup

The script writes a JSON-LD block (`Organization` with `AggregateRating` and one `Review` per entry) into the page head. It is built from real entries only: examples are never included. Two honest notes: search engines read markup added by script, but less reliably than markup in the page source, and Google does not show review stars in results for reviews a business publishes about itself. The markup still describes the content correctly.

## Safety

All text from the data is inserted as plain text, never as HTML. Photo addresses that are not `https://` or embedded image data are ignored. The data is fetched only when the section is about to scroll into view, and photos load lazily.
