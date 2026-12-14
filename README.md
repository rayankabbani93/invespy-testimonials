# Invespy testimonials

A one-minute, mobile-first testimonial form for developers on a paid Invespy subscription. Each client gets a personal link that opens straight on the first question with the answers already ticked, taps through five short steps, and receives a branded card to download. Responses land in a Google Sheet. Approved ones feed the website section and the Instagram cards.

Nothing here is live yet. Nothing was deployed, published or sent. Hosting and publishing are your call.

## What the client sees

A personal link (with both `dev` and `name`) goes straight into the experience. There is no intro screen and no start button: the page lands on the first question, greets the client by first name, and the answers are already ticked. A happy client only taps Continue four times, ticks the consent box and submits.

1. "Hi Sara, thank you for being with Invespy" and a 1 to 5 star rating. 5 stars are pre-selected.
2. "What results did you get?" (chips, optional short text). All chips are pre-ticked.
3. "What did you like most?" (up to 3 chips). The top three are pre-ticked: Dedicated BDM team, Broker Hub briefings, Offline guaranteed leads. Unticking one frees a slot for another.
4. "Would you recommend Invespy?" with two answers: "Absolutely yes" (pre-selected) and "Maybe".
5. A ready-written quote built from their answers. They can edit it, tap "Make it sound different" for two other versions, tick the consent box and submit.
6. A thank-you screen with their branded card: portrait 1080x1350, square 1080x1080, story 1080x1920, and a Share button on phones that support it.

The client can untick or change every pre-ticked answer. The consent box is never pre-ticked. The only identity fields are "Your name" and "Developer". With a personal link they sit collapsed under "Not you? Edit details". If the link has no parameters, or only one of the two, the two fields are shown open so the visitor can fill them in.

The quote names at most four results, in the order shown, so it stays short enough for the card. Text typed under "Other" always makes it into the quote. "Absolutely yes" adds a recommendation sentence. "Maybe" adds none.

Ratings of 1 to 3 stars never produce a public quote. Those clients see "Thank you for being honest" and a private feedback box instead. Their response is stored with `publishable = false` and no card is offered.

## Setup in 5 steps

### 1. Create a Google Sheet
Create a new, empty Google Sheet in the Google account that should own the data. Name it, for example, "Invespy testimonials". You do not need to add any columns.

### 2. Paste the script
In the sheet, open **Extensions > Apps Script**. Delete the sample code, paste the whole content of `apps-script/Code.gs`, and save. Then choose the function **setup** in the toolbar and press **Run** once. Google asks for permission to edit the sheet: accept. This creates the "Testimonials" tab with its header row. The script does not use Google Drive.

The tab has these columns, in this order:

`timestamp`, `ref`, `company`, `contact`, `rating`, `results`, `liked`, `recommend`, `quote`, `consent`, `publishable`, `privateFeedback`, `approved`, `id`, `userAgent`, `pageUrl`

`company` is the developer and `contact` is the client's name. `recommend` is "Absolutely yes" or "Maybe". Rows are written by position, so use a fresh sheet (or a fresh tab) for this version. Do not paste it over a "Testimonials" tab that an earlier version of the script created with more columns.

One optional setting at the top of `Code.gs`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `NOTIFY_EMAIL` | empty (off) | Put an address here to get an email on every new response. |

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
Open `link-builder.html` in a browser. Type the developer and the contact name, pick who is sending (Joseph, Gaelle or Rayan), and copy the link, the WhatsApp message or the email text. The builder sends nothing by itself.

The "Pre-tick answers" switch is on by default. Turn it off to add `preset=none` to the link, for a client who should start from an empty form.

Links are plain URL parameters, so you can also write them by hand:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `dev` | Developer (the company) | `dev=Example%20Developer` |
| `name` | Contact name | `name=Sara%20Example` |
| `ref` | Who sent the link | `ref=joseph`, `ref=gaelle` or `ref=rayan` |
| `preset` | `preset=none` starts with nothing ticked and no stars selected | `preset=none` |
| `demo` | Preview with EXAMPLE data, never posts | `demo=1` |

Example links:

```
https://rayankabbani93.github.io/invespy-testimonials/?dev=Example%20Developer&name=Sara%20Example&ref=joseph
https://rayankabbani93.github.io/invespy-testimonials/?dev=Example%20Developer&name=Sara%20Example&ref=joseph&preset=none
```

Any other parameter is ignored, so an older link that still carries `project=` or `title=` keeps working.

| Sender | Add to the link |
| --- | --- |
| Joseph | `&ref=joseph` |
| Gaelle | `&ref=gaelle` |
| Rayan | `&ref=rayan` |

If `dev` or `name` is missing, the page opens with the "Your name" and "Developer" fields showing, and Continue waits until both are filled. Prefilled details can be corrected under "Not you? Edit details".

### Pre-ticked answers

| Question | Default | With `preset=none` |
| --- | --- | --- |
| Rating | 5 stars | No stars, a tap is needed |
| Results | All chips ticked | Nothing ticked |
| Liked most | Dedicated BDM team, Broker Hub briefings, Offline guaranteed leads | Nothing ticked |
| Recommend | "Absolutely yes" | Nothing selected |
| Consent | Never ticked | Never ticked |

A client who changes the rating to 1, 2 or 3 stars goes to the private feedback path, and none of the pre-ticked answers are sent. A client who comes back to the same link on the same phone finds their own choices again, including the ones they unticked. The consent box is the exception: it always starts unticked.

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

A card shows the developer next to the Invespy logo at the top, the star rating, the quote, and then the client's name with the developer on the line below. There is no photo and no logo upload.

Useful options: `--approved-only` (also require the approved tick, recommended), `--sizes portrait,square,story`, `--only <slug>`, `--out <folder>`. Rows without consent, without a quote or marked not publishable are always skipped. Cards never show prices.

## Privacy and consent

- The consent box is unticked by default and Submit stays disabled until it is ticked. It is never pre-ticked, not by the defaults and not when a saved draft is restored. The wording is: "I agree that Invespy may publish this testimonial, my name and my company name on its website and social media."
- 1 to 3 star feedback is private, needs no consent and is never rendered as a card or returned by the published feed.
- The form collects no photo and no file. The script stores nothing outside the sheet.
- The form stores the answers in the browser (localStorage) so a refresh does not lose them. It sets no cookies and loads no trackers. The only outside request is the Poppins font from Google Fonts.
- The web app records the browser user agent and the page URL with each row, for troubleshooting.
- If a client asks to withdraw, untick `approved` (or delete the row).
- A hidden trap field filters basic spam bots. The script also ignores duplicate submissions.

## Fallback: what happens when sending fails

If `ENDPOINT` is empty, the phone is offline or the request fails, the client still reaches the thank-you screen and sees "One last step" with:

- **Try sending again** (when an endpoint is set),
- **Send by email** (only if `FALLBACK_EMAIL` is set; the answers go in the email body),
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
| `screenshots/` | Each step on a phone, two desktop views and the link builder. |
| `tools/shoot_steps.py` | Recreates the screenshots. |
| `tools/test_edge.py` | Edge-case tests. Results in `tools/test-output/`. |
| `TESTING.md` | What was tested and the results. |

## Good to know

- All sample content is marked EXAMPLE and uses placeholder names. Sample cards carry an EXAMPLE tag and the line "Sample data, not a real testimonial". Real cards carry neither.
- The form posts in a way that needs no special server settings, which also means the browser cannot read the server's reply. The page treats "request left the phone" as sent. Check the sheet after the first real submission.
- The answers are pre-ticked to make the form quick, but the client still has to tick the consent box and press Submit themselves, and can change anything first.
- Because every result is ticked by default and the quote names four at most, unticking the fifth, sixth or seventh result does not change the wording. The sheet still records exactly what was left ticked.
- In some in-app browsers (for example the one inside WhatsApp) the download buttons may do nothing. The Share button works there on most phones, and "Open in browser" always works.
