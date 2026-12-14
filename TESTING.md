# Testing notes

Tested on 14 December 2026 with Playwright (headless Chromium) on this machine, after the second revision (no project, job title, photo or speed question; pre-ticked answers; straight into the first question). Nothing was posted to any real endpoint, nothing was published, and no email or message was sent. The fake endpoint used in the tests is intercepted inside the browser.

## How to repeat

```bash
/workspace/.venv-pw/bin/python cards/render_cards.py      # sample cards into samples/
/workspace/.venv-pw/bin/python tools/shoot_steps.py       # step screenshots into screenshots/
/workspace/.venv-pw/bin/python tools/test_edge.py         # edge cases, output in tools/test-output/
```

## Result

`tools/test_edge.py`: **140 checks, 140 passed, 0 failed**. The list is in `tools/test-output/results.txt`.
`tools/shoot_steps.py`: all 11 screenshots written (8 phone, 2 desktop, 1 link builder), no console errors.
`cards/render_cards.py`: 9 sample PNGs written (3 EXAMPLE cards x 3 sizes).

## What was tested

| Area | What was checked | Result |
| --- | --- | --- |
| Straight into the experience | A personal link with `dev` and `name`. | Pass: the page lands on the rating step with "Hi Sara, thank you for being with Invespy", no intro screen, no start button, details collapsed under "Not you? Edit details", Continue enabled at once. One tap reaches the results step. |
| Defaults | The state a client sees without touching anything. | Pass: 5 stars selected, all 7 results ticked, exactly Dedicated BDM team, Broker Hub briefings and Offline guaranteed leads ticked, "Absolutely yes" selected, consent NOT ticked and Submit disabled. Four taps on Continue reach the quote. A forced tap on the disabled Submit sends nothing. |
| Changing the defaults | Unticking a results chip, unticking a liked chip, swapping a liked chip, emptying the results. | Pass: each change shows in the quote, a fourth liked pick is refused while three are ticked, unticking one frees a slot, and an emptied results step asks for at least one result. |
| `preset=none` | Personal link with `preset=none`. | Pass: no stars, nothing ticked, no recommend answer, Continue waits for a star tap. The greeting and the direct landing are unchanged. |
| Missing parameters | No parameters, only `dev`, only `name`. | Pass: the "Your name" and "Developer" fields are open, Continue is disabled until both are filled, the greeting updates as you type. |
| Recommend question | Options and their effect. | Pass: exactly two options, "Absolutely yes" and "Maybe". "Absolutely yes" adds the recommendation sentence, "Maybe" adds none. The speed question is gone. |
| Step counter | Counter and progress bar on both paths. | Pass: "1 of 5" to "5 of 5" on the testimonial path, "1 of 2" and "2 of 2" on the private feedback path. |
| Quote wording | 24,847 answer combinations x 3 phrasings (74,541 quotes): every subset of the 7 results, every set of 0 to 3 liked picks, each recommend answer, rotated tick orders, and the "Other" text. Automatic lint for capital letter, final full stop, doubled words, stray punctuation, length, leftovers of the removed speed and project phrases, and a recommendation sentence only with "Absolutely yes". | Pass, 0 problems. The three phrasings are distinct in every combination. I also read the sample dump (`tools/test-output/phrasings.txt`) by eye. |
| Quote length | Longest quote in any combination. | Pass: 317 characters, under the 320 limit. Past four results, only the first four go into the sentence. Text typed under "Other" always goes in. |
| Removed fields | Project, job title, photo and speed. | Pass: no such control, wording, payload key, card element, embed element or sheet column remains. A card rendered with stray `title`, `project`, `tag`, `photo` and `logo` values is pixel identical to one without, at all three sizes. An old link with `project=` and `title=` is ignored and gives a clean quote and payload. |
| Saved drafts | Refresh mid-flow after changing answers; a draft from the older page (v1 key, with project, title, speed and photo); a draft with unknown ids and the old "yes" answer; a corrupt draft. | Pass: the visitor's own choices come back, including unticked and emptied ones, and the defaults do not overwrite them. The old v1 draft is ignored and removed. Unknown ids are dropped and "yes" is treated as "Absolutely yes". Consent is never restored ticked. |
| 1 to 3 star path | 5 stars pre-selected, then 2 stars, back to 5, back to 2, then submit. Also 1 and 3 stars. | Pass: private feedback screen, no consent needed, payload has `publishable: false`, `consent: false`, empty quote and none of the pre-ticked answers, and the thank-you screen has no card, download or share. Going back to 5 stars restores the full flow with the ticks intact. |
| Sending | Endpoint answering normally. | Pass: exactly one POST, `text/plain` JSON body, exactly the 15 expected payload fields. |
| Very long names | 78 character developer name and a long contact name, at 390px and 320px wide. | Pass: no sideways scrolling on any step. On the card the developer wraps to two lines at the top and the name and developer lines shrink to fit (`tools/test-output/card-long-*.png`). |
| Empty ENDPOINT | Shipped state of the page. | Pass: nothing posted, "One last step" panel with the JSON download, email option hidden while `FALLBACK_EMAIL` is empty, downloaded JSON is complete. |
| Failed request | Request aborted. | Pass: fallback with Try again, Send by email (mailto with the JSON, ends with "Best Regards,") and Download. The card is still offered. |
| Offline | Phone offline at submit, then online again. | Pass: response kept on the device, "Try sending again" then succeeds. |
| Demo mode | `?demo=1` with an endpoint configured. | Pass: straight on the first question with the defaults, zero requests to the endpoint, nothing stored, consent still unticked, EXAMPLE tag on the page and on the card. |
| Spam trap | Hidden field filled. | Pass: nothing posted. |
| Quote tools | "Make it sound different" three times, manual edit, back and forward, Reset. | Pass: three distinct versions then back to the first, manual edits kept, Reset restores. |
| Keyboard and screen readers | Arrow keys on the stars and on the two recommend answers, Enter and Space, focus after each step, labels on every control. | Pass: focus lands on each step heading, every control has a label or text. |
| Tap targets | Chips, stars, inputs and buttons on a phone. | Pass: all at least 56px tall. |
| Reduced motion | `prefers-reduced-motion: reduce`. | Pass: no confetti is drawn, flow works. |
| Unsafe text | HTML markup in a URL parameter and in embed data. | Pass: shown as plain text, never run. |
| Cards | 3 EXAMPLE cards x 3 sizes (1080x1350, 1080x1080, 1080x1920), plus long-name cards and a card without a name. Each PNG opened and checked by eye. | Pass: correct pixel sizes, no avatar and no project tag, stars beside the quote mark, name then developer under a short gradient rule, quote fits, nothing clipped, EXAMPLE tag and "Sample data, not a real testimonial" visible. Story keeps content between 270px from the top and 356px from the bottom. |
| Card renderer | `--from-json` with mixed sheet rows (including leftover title and project columns), with and without `--approved-only`, `TRUE` text and true values, and a saved copy of the published feed. | Pass: only consented (and approved) rows are rendered, every row of the published feed is rendered, leftover columns are ignored. |
| Website section | Carousel and wall on desktop, carousel on a phone, example data and data in the Apps Script format with leftover title, project and photo fields. | Pass: name on the first line and developer on the second, no avatar, photo or pill, EXAMPLE tags shown, no review markup for examples, markup with AggregateRating and Reviews for real entries, arrows and dots work, the wall shows every card. |
| Link builder | Fields, link, "Pre-tick answers" switch, WhatsApp text, email text, then opening both generated links. | Pass: only Developer and Contact name, the switch is on by default, turning it off adds `preset=none` and turning it on removes it, the email ends with "Best Regards," and the sender name, the default link opens pre-ticked and the `preset=none` link opens empty. |
| Console errors | Collected in every scenario. | Pass: none. One browser network line ("Failed to load resource") appears only in the failed-request test, where the request is aborted on purpose. The test counts it separately and expects exactly one. |
| Apps Script | Syntax check with `node --check`, column list and published feed fields read from the file. | Pass: 16 columns, no photo, Drive, title, project or speed handling. See "Not tested" below. |
| Copy | Search of every text file for em dashes and en dashes, and for misspellings of Invespy. | Pass: none found. |
| Size | `index.html`. | About 73 KB, under the 150 KB target. |

## Not tested

- `apps-script/Code.gs` was not run, because nothing was to be created in a Google account. It passed a syntax check only. Please submit one test row after deploying and check the sheet and `?action=published`. Use a fresh tab: the column list changed in this revision.
- Real phones. The tests emulate a phone in Chromium. Safari on iPhone and the browser inside WhatsApp were not available here. Two things to check on a real device: the download buttons inside WhatsApp's browser, and the Share button.
- The page offline from a cold start. The page works without the Google font (it falls back to the system font), but the cards look best with Poppins loaded.
