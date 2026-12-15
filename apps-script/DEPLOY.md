# Deploy the testimonial backend (Google Sheet, Drive card folder and email to Rayan)

Written for a browser agent. Do this signed in to Google as **rayan@invespy.com**.
Use example data only. Do not push the page to GitHub until the /exec URL below is in hand.

What the deployed script does for every submission: saves the card image to the Drive folder
"Invespy Testimonial Cards", adds a row to the "Submissions" tab with the card link, and emails
rayan@invespy.com with the subject "New Invespy testimonial: {name}, {developer}", a table of every
detail, the quote, and the card shown inline and attached.

## Steps

1. **Create the sheet.** Open https://sheets.google.com and create a new blank spreadsheet.
   Rename it to **Invespy Testimonials**. Leave it empty, with no columns typed in.
   Check the account picture at the top right shows rayan@invespy.com.

2. **Open Apps Script.** In the sheet, click **Extensions**, then **Apps Script**. A new tab opens
   with a file `Code.gs` holding a sample `myFunction`.

3. **Paste the code.** In the file `/workspace/testimonials/apps-script/Code.gs` on the box, select all
   and copy. In the Apps Script editor, click inside the code area, select all (Ctrl+A), delete, paste,
   and save (Ctrl+S). Rename the Apps Script project to "Invespy Testimonials" if you like (optional).

4. **Run setup and authorize.** In the toolbar function dropdown, choose **setup** and click **Run**.
   - Google shows "Authorization required". Click **Review permissions** and pick rayan@invespy.com.
   - If Google shows "Google hasn't verified this app", click **Advanced**, then **Go to Invespy Testimonials (unsafe)**.
     This is expected for a private script.
   - The consent screen lists: see, edit, create and delete spreadsheets; see, edit, create and delete
     Google Drive files; and send email as you. Click **Allow**.
   - Open **Execution log**. It should say the tab "Submissions" is ready, show the Drive folder link,
     and show the emails left today with "Notifications go to: rayan@invespy.com".
   - Back in the sheet, a tab **Submissions** now has a header row. In Drive, a folder
     **Invespy Testimonial Cards** now exists.

5. **Send a test email.** In the function dropdown, choose **testEmail** and click **Run**.
   Open the inbox of rayan@invespy.com. There should be an email
   "[Test] New Invespy testimonial: Sara Example, Example Developer" with the details table, the quote,
   the example card inline, and the card attached. Check Spam if it is not in the inbox.
   testEmail writes nothing to the sheet or Drive.

6. **Deploy as a web app.** Click **Deploy**, then **New deployment**. Click the gear next to
   "Select type" and choose **Web app**.
   - Description: "Invespy testimonials".
   - **Execute as: Me (rayan@invespy.com)**.
   - **Who has access: Anyone**.
   - Click **Deploy**. If asked again, authorize the same way as in step 4.
   - Copy the **Web app URL**. It ends in **/exec**.

7. **Check the URL.** Open the /exec URL in a new browser tab. It should show
   `{"ok":true,"message":"Invespy testimonials endpoint is live"}`.
   Then open the same URL with `?action=published` at the end. It should show
   `{"ok":true,"testimonials":[]}`.

8. **Report back** the /exec URL. The next step (done separately, not by this note) is to paste it into
   the `ENDPOINT` constant in `index.html`, run the tests, and push to GitHub Pages.

## If the code changes later

Use **Deploy**, then **Manage deployments**, click the pencil, set **Version** to **New version**, and
click **Deploy**. The /exec URL stays the same. A new deployment would create a different URL.

## Checks after the page is live

Submit one test from the live form with example details. Confirm: one new row in "Submissions" with a
card link, one image in the Drive folder, and one email to rayan@invespy.com with the card. The
"emailStatus" column shows "sent ..." or the reason the email failed.
