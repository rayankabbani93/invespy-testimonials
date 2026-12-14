# Invespy testimonials

A one-minute, mobile-first testimonial form for developers on a paid Invespy subscription. Each client gets a personal link, taps through five short steps, and receives a branded card to download. Responses land in a Google Sheet. Approved ones feed the website section and the Instagram cards.

Nothing here is live yet. Nothing was deployed, published or sent. Hosting and publishing are your call.

## What the client sees

1. A greeting with their name and a 1 to 5 star rating.
2. "What results did you get?" (tap chips, optional short text).
3. "What did you like most?" (up to 3 chips).
4. "Would you recommend Invespy?" and "How quickly did you see results?".
5. A ready-written quote built from their answers. They can edit it, tap "Make it sound different" for two other versions, add a job title and a photo, tick the consent box and submit.
6. A thank-you screen with their branded card: portrait 1080x1350, square 1080x1080, story 1080x1920, and a Share button on phones that support it.

Ratings of 1 to 3 stars never produce a public quote. Those clients see "Thank you for being honest" and a private feedback box instead. Their response is stored with `publishable = false` and no card is offered.

## Setup in 5 steps

### 1. Create a Google Sheet
Create a new, empty Google Sheet in the Google account that should own the data. Name it, for example, "Invespy testimonials". You do not need to add any columns.

### 2. Paste the script
In the sheet, open **Extensions > Apps Script**. Delete the sample code, paste the whole content of `apps-script/Code.gs`, and save. Then choose the function **setup** in the toolbar and press **Run** once. Google asks for permission (Sheets, and Drive for the photo folder): accept. This creates the "Testimonials" tab with its header row.

Optional settings at the top of `Code.gs`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `NOTIFY_EMAIL` | empty (off) | Put an address here to get an email on every new response. |
| `SAVE_PHOTOS` | `true` | Saves uploaded photos to a Drive folder named "Invespy testimonial photos". |
| `SHARE_APPROVED_PHOTOS` | `true` | Makes the photo of an approved row viewable by link, so the website can show it. |

### 3. Deploy as a web app
**Deploy > New deployment > Web app**. Set **Execute as: Me** and **Who has access: Anyone**. Press Deploy and copy the web app URL. It ends with `/exec`. Open that URL in a browser: you should see `Invespy testimonials endpoint is live`.

If you change `Code.gs` later, use **Deploy > Manage deployments > Edit > New version**, otherwise the old code keeps running.

### 4. Paste the URL and host the page
Open `index.html` in a text editor and search for `ENDPOINT`. You will find these two lines. Paste the `/exec` URL between the first pair of quotes. The second line is optional: an address for the "Send by email" fallback.

```js
const ENDPOINT = "";
const FALLBACK_EMAIL = "";
```

Then host the folder on any static host. With GitHub Pages: create a repository named `invespy-testimonials`, upload `index.html` (and `link-builder.html` if you want the builder online), and turn on Pages for the main branch. The page is a single file with no build step.

Send yourself a test first: open the page with `?demo=1` to preview with EXAMPLE data (nothing is sent), then open it without `demo` and submit one real test row. Delete that row from the sheet afterwards.

### 5. Create personal links
Open `link-builder.html` in a browser. Type the company, contact, project and job title, pick who is sending (Joseph, Gaelle or Rayan), and copy the link, the WhatsApp message or the email text. The builder sends nothing by itself.

Links are plain URL parameters, so you can also write them by hand:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `dev` | Company (developer) | `dev=Example%20Developer` |
| `name` | Contact name | `name=Sara%20Example` |
| `project` | Project | `project=Example%20Tower` |
| `title` | Job title (optional) | `title=Sales%20Director` |
| `ref` | Who sent the link | `ref=joseph`, `ref=gaelle` or `ref=rayan` |
| `demo` | Preview with EXAMPLE data, never posts | `demo=1` |

Example link:

```
https://rayankabbani93.github.io/invespy-testimonials/?dev=Example%20Developer&name=Sara%20Example&project=Example%20Tower&title=Sales%20Director&ref=joseph
```

| Sender | Add to the link |
| --- | --- |
| Joseph | `&ref=joseph` |
| Gaelle | `&ref=gaelle` |
| Rayan | `&ref=rayan` |

If a parameter is missing, the client simply sees a small field to type it. Prefilled details can be corrected under "Not you? Edit details".

## Approve and publish a testimonial

Every response is a row in the "Testimonials" tab. Three columns decide what can go public:

- `consent`: the client ticked the consent box.
- `publishable`: 4 or 5 stars with consent. The script recomputes this itself and does not trust the browser.
- `approved`: a checkbox that only you tick, after reading the quote.

Tick **approved** on a row to publish it. The website section reads only rows where all three are true, through the web app URL with `?action=published` added. Untick it to take the testimonial down. You may correct typos in the `quote` cell before approving, but keep the meaning the client wrote.

## Website section

`embed/` holds a ready section for the website team: a carousel or a wall of cards, with schema.org review markup. See `embed/README.md`. Nothing was changed on the live website.

## Render Instagram cards from approved rows

The script uses the same drawing code as the page, so the PNGs match what the client downloaded.

```bash
# The three EXAMPLE cards (writes to samples/)
/workspace/.venv-pw/bin/python cards/render_cards.py

# Real cards, recommended route: the approved feed
# 1. Open the web app URL with ?action=published in a browser and save the page
#    as published.json. It contains only the rows you approved.
# 2. Render them at all three sizes into out/
/workspace/.venv-pw/bin/python cards/render_cards.py --from-json published.json

# Alternative: the whole sheet
# In the sheet: File > Download > Comma separated values (.csv), then
/workspace/.venv-pw/bin/python cards/render_cards.py --from-json submissions.csv --approved-only
```

Photos: the client's photo appears on the card once the row is approved and the published feed has been opened at least once, because that is the moment the photo becomes viewable by link. Before that, the card is rendered with initials instead and the script prints a note.

Useful options: `--approved-only` (also require the approved tick, recommended), `--sizes portrait,square,story`, `--only <slug>`, `--out <folder>`. Rows without consent, without a quote or marked not publishable are always skipped. To put a developer's real logo in the top left instead of the name, add a `logo` column with a path or URL to a white or transparent logo file. Cards never show prices.

## Privacy and consent

- The consent box is unticked by default and Submit stays disabled until it is ticked. The wording is: "I agree that Invespy may publish this testimonial, my name, company and photo on its website and social media."
- 1 to 3 star feedback is private, needs no consent and is never rendered as a card or returned by the published feed.
- The photo is resized in the browser to a 400 pixel square before it is sent. Photos are stored privately in your Drive. Only when you tick **approved** does the photo become viewable by link.
- The form stores the answers in the browser (localStorage) so a refresh does not lose them. It sets no cookies and loads no trackers. The only outside request is the Poppins font from Google Fonts.
- The web app records the browser user agent and the page URL with each row, for troubleshooting.
- If a client asks to withdraw, untick `approved` (or delete the row) and delete the photo file from the Drive folder.
- A hidden trap field filters basic spam bots. The script also ignores duplicate submissions.

## Fallback: what happens when sending fails

If `ENDPOINT` is empty, the phone is offline or the request fails, the client still reaches the thank-you screen and sees "One last step" with:

- **Try sending again** (when an endpoint is set),
- **Send by email** (only if `FALLBACK_EMAIL` is set; the answers go in the email body, without the photo),
- **Download my response (JSON)**.

The response also stays saved in the browser, so a refresh shows the same screen again. A downloaded JSON file can be rendered directly: `render_cards.py --from-json response.json`.

## File map

| Path | What it is |
| --- | --- |
| `index.html` | The form, the thank-you screen and the card engine (`window.InvespyCard`). Single file. |
| `link-builder.html` | Makes personal links plus WhatsApp and email text. |
| `apps-script/Code.gs` | Google Apps Script to paste into the sheet. Not deployed. |
| `cards/render_cards.py` | Renders cards to PNG with the page's own engine. |
| `cards/cards.example.json` | Three EXAMPLE cards. |
| `samples/` | The nine EXAMPLE PNGs (3 cards x 3 sizes). |
| `embed/testimonials-embed.html` | Website section (carousel or wall) with review markup. |
| `embed/testimonials.json` | Three EXAMPLE entries for the section. |
| `embed/README.md` | Notes for the website team. |
| `screenshots/` | Each step on a phone, plus two desktop views. |
| `tools/shoot_steps.py` | Recreates the screenshots. |
| `tools/test_edge.py` | Edge-case tests. Results in `tools/test-output/`. |
| `TESTING.md` | What was tested and the results. |

## Good to know

- All sample content is marked EXAMPLE and uses placeholder names. Sample cards carry an EXAMPLE tag and the line "Sample data, not a real testimonial". Real cards carry neither.
- The form posts in a way that needs no special server settings, which also means the browser cannot read the server's reply. The page treats "request left the phone" as sent. Check the sheet after the first real submission.
- The uploaded image is shown as the round picture next to the name. A wide logo is fitted inside the circle on a white background.
- In some in-app browsers (for example the one inside WhatsApp) the download buttons may do nothing. The Share button works there on most phones, and "Open in browser" always works.
- Drive photo links can be slow or blocked on some networks. For the website, the safest option is to upload the approved photo to the website's own media library and put that address in the `photoUrl` cell.
