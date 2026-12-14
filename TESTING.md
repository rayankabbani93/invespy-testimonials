# Testing notes

Tested on 14 December 2026 with Playwright (headless Chromium) on this machine. Nothing was posted to any real endpoint, nothing was published, and no email or message was sent. The fake endpoint used in the tests is intercepted inside the browser.

## How to repeat

```bash
/workspace/.venv-pw/bin/python cards/render_cards.py      # sample cards into samples/
/workspace/.venv-pw/bin/python tools/shoot_steps.py       # step screenshots into screenshots/
/workspace/.venv-pw/bin/python tools/test_edge.py         # edge cases, output in tools/test-output/
```

## Result

`tools/test_edge.py`: **70 checks, 70 passed, 0 failed**. The list is in `tools/test-output/results.txt`.
`tools/shoot_steps.py`: all 10 screenshots written, no console errors.

## What was tested

| Area | What was checked | Result |
| --- | --- | --- |
| Quote wording | 287 answer combinations x 3 phrasings (861 quotes): 0, 1, 2, 3, 5 and 7 results, 0 to 3 liked picks, every speed, every recommend answer, with and without a project, each chip in first, middle and last position, and the "Other" text. Automatic lint for capital letter, final full stop, doubled words, stray punctuation and length. | Pass. I also read the dump (`tools/test-output/phrasings.txt`) by eye: lists join as "A, B and C", one pick and many picks read naturally. |
| Quote length | Longest quote in any combination, including a 74 character project name. | Pass, never over 320 characters. Past four results, only the first four picked go into the sentence. A very long project name is left out of the sentence and stays on the card tag. |
| "Maybe" | A "Maybe" answer must not produce a recommendation sentence. | Pass. |
| Missing parameters | Page opened with no parameters. | Pass: generic greeting, detail fields open, Continue disabled until name and company are typed, greeting updates as you type. |
| Very long names | 78 character company, 74 character project, long name and title, at 390px and 320px wide. | Pass: no sideways scrolling on any step. On the card the company wraps to two lines and the tag and role are shortened with an ellipsis (`tools/test-output/card-long-*.png`). |
| 2 star path | 5 stars, back, 2 stars, back, 5 stars, back, 2 stars, then submit. | Pass: private feedback screen, no consent needed, payload has `publishable: false`, `consent: false`, empty quote, and the thank-you screen has no card, download or share. |
| Sending | Endpoint answering normally. | Pass: exactly one POST, `text/plain` JSON body, all payload fields present and correct. |
| Photo | 900x600 PNG uploaded. | Pass: sent as a 400x400 JPEG data URL under 120 KB, shown in the preview and on the card. |
| Empty ENDPOINT | Shipped state of the page. | Pass: nothing posted, "One last step" panel with the JSON download, email option hidden while `FALLBACK_EMAIL` is empty, downloaded JSON is complete. |
| Failed request | Request aborted. | Pass: fallback with Try again, Send by email (mailto with the JSON, ends with "Best Regards,") and Download. The card is still offered. |
| Offline | Phone offline at submit, then online again. | Pass: response kept on the device, "Try sending again" then succeeds. |
| Refresh | Refresh mid-flow and after an unsent submission. | Pass: step, picks and the unsent response are restored. |
| Demo mode | `?demo=1` with an endpoint configured. | Pass: zero requests to the endpoint, nothing stored, EXAMPLE tag on the page and on the card. |
| Spam trap | Hidden field filled. | Pass: nothing posted. |
| Quote tools | "Make it sound different" three times, manual edit, back and forward, Reset. | Pass: three distinct versions then back to the first, manual edits kept, Reset restores. |
| Consent | Default state. | Pass: unticked, Submit disabled until ticked. |
| Keyboard and screen readers | Arrow keys on the stars, Enter and Space, focus after each step, labels on every control. | Pass: focus lands on each step heading, every control has a label or text. |
| Tap targets | Chips, stars, inputs and buttons on a phone. | Pass: all at least 56px tall. |
| Reduced motion | `prefers-reduced-motion: reduce`. | Pass: no confetti is drawn, flow works. |
| Unsafe text | HTML markup in a URL parameter and in embed data, `javascript:` photo address. | Pass: shown as plain text or dropped, never run. |
| Liked limit | Fourth pick. | Pass: refused with a hint. |
| Cards | 3 EXAMPLE cards x 3 sizes, plus long-name cards. Each PNG opened and checked by eye. | Pass: correct pixel sizes, quote fits, nothing clipped, EXAMPLE tag and "Sample data, not a real testimonial" visible. Story keeps content between 270px from the top and 356px from the bottom. |
| Card renderer | `--from-json` with mixed sheet rows, with and without `--approved-only`, `TRUE` text and true values, a saved copy of the published feed, and a Drive photo link. | Pass: only consented (and approved) rows are rendered, every row of the published feed is rendered, and a Drive viewer link is turned into an image link. Fetching a real Drive photo was not tested. |
| Website section | Carousel and wall, desktop and phone, example data and data in the Apps Script format. | Pass: EXAMPLE tags shown, no review markup for examples, markup with AggregateRating and Reviews for real entries, arrows and dots work. |
| Link builder | Link, WhatsApp text, email text, then opening the generated link. | Pass: parameters encoded correctly, email ends with "Best Regards," and the sender name, the link prefills the form. |
| Console errors | Collected in every scenario. | Pass: none. One browser network line ("Failed to load resource") appears only in the failed-request test, where the request is aborted on purpose. The test counts it separately and expects exactly one. |
| Apps Script | Syntax check with `node --check`. | Pass. See "Not tested" below. |
| Copy | Search of every file for em dashes and en dashes, and for misspellings of Invespy. | Pass: none found. |
| Size | `index.html`. | About 81 KB, under the 150 KB target. |

## Not tested

- `apps-script/Code.gs` was not run, because nothing was to be created in a Google account. It passed a syntax check only. Please submit one test row after deploying and check the sheet, the photo folder and `?action=published`.
- Real phones. The tests emulate a phone in Chromium. Safari on iPhone and the browser inside WhatsApp were not available here. Two things to check on a real device: the download buttons inside WhatsApp's browser, and the Share button.
- The page offline from a cold start. The page works without the Google font (it falls back to the system font), but the cards look best with Poppins loaded.
