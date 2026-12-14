/**
 * Invespy testimonials: Google Apps Script web app.
 *
 * HOW TO USE (details in ../README.md)
 *   1. Open the Google Sheet, then Extensions > Apps Script, and paste this whole file.
 *   2. Run the function "setup" once from the editor and accept the permissions.
 *   3. Deploy > New deployment > Web app. Execute as: Me. Who has access: Anyone.
 *   4. Copy the web app URL (it ends with /exec) into ENDPOINT in index.html.
 *
 * What it does
 *   doPost  receives one submission as a text/plain JSON body and appends a row
 *           to the "Testimonials" tab (created on first run).
 *   doGet   returns a small "endpoint is live" JSON. With ?action=published it
 *           returns the approved testimonials in the format the website embed reads.
 */

/* ------------------------------ Settings ------------------------------ */

/** Tab that stores the submissions. Created automatically. */
var SHEET_NAME = 'Testimonials';

/** Drive folder (in the script owner's Drive) where uploaded photos are saved. */
var PHOTO_FOLDER_NAME = 'Invespy testimonial photos';

/** Set to false to store only a hasPhoto flag and skip saving photos to Drive. */
var SAVE_PHOTOS = true;

/**
 * Optional email alert on every new submission.
 * Leave empty to keep it off. Example: 'team@example.com' (several addresses: comma separated).
 */
var NOTIFY_EMAIL = '';

/**
 * When an approved testimonial has a photo, the published feed needs a link
 * the website can load. If true, the photo of an APPROVED row is switched to
 * "anyone with the link can view" the first time the feed is requested.
 * Photos of rows that are not approved always stay private.
 */
var SHARE_APPROVED_PHOTOS = true;

/** Column order of the sheet. Do not rename the headers once rows exist. */
var COLUMNS = [
  'timestamp', 'ref', 'company', 'contact', 'jobTitle', 'project', 'rating',
  'results', 'liked', 'recommend', 'speed', 'quote', 'consent', 'publishable',
  'privateFeedback', 'hasPhoto', 'photoUrl', 'approved', 'id', 'userAgent', 'pageUrl'
];

var MAX = { short: 120, quote: 600, feedback: 3000, list: 600, url: 500, photo: 400000 };

/* ------------------------------ Web app ------------------------------- */

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    var body = (e && e.postData && e.postData.contents) || '';
    if (!body) return json_({ ok: false, error: 'Empty body' });
    var data;
    try { data = JSON.parse(body); } catch (err) { return json_({ ok: false, error: 'Body is not valid JSON' }); }
    if (!data || typeof data !== 'object') return json_({ ok: false, error: 'Body is not an object' });

    // Honeypot: real visitors never fill the hidden "website" field. Answer OK, store nothing.
    if (clean_(data.website, 50)) return json_({ ok: true });

    var rating = Math.round(Number(data.rating));
    if (!(rating >= 1 && rating <= 5)) return json_({ ok: false, error: 'Rating must be 1 to 5' });

    var consent = data.consent === true || data.consent === 'true';
    // Never trust the browser for this flag: only 4 and 5 stars with consent can be published.
    var publishable = rating >= 4 && consent;
    var quote = rating >= 4 ? clean_(data.quote, MAX.quote) : '';
    var feedback = clean_(data.privateFeedback, MAX.feedback);
    var company = clean_(data.company, MAX.short);
    var contact = clean_(data.contact, MAX.short);
    if (!company && !contact && !quote && !feedback) return json_({ ok: false, error: 'Nothing to save' });

    lock.waitLock(20000);
    var sheet = getSheet_();
    var id = clean_(data.id, 40) || Utilities.getUuid();
    if (isDuplicate_(sheet, id)) return json_({ ok: true, duplicate: true });

    var photoUrl = '';
    var hasPhoto = typeof data.photoDataUrl === 'string' && data.photoDataUrl.indexOf('data:image/') === 0;
    if (hasPhoto && SAVE_PHOTOS && consent) {
      try { photoUrl = savePhoto_(data.photoDataUrl, id, company); }
      catch (err) { photoUrl = 'Photo could not be saved: ' + err.message; }
    }

    var record = {
      timestamp: toDate_(data.timestamp),
      ref: clean_(data.ref, 30).toLowerCase(),
      company: company,
      contact: contact,
      jobTitle: clean_(data.jobTitle, MAX.short),
      project: clean_(data.project, MAX.short),
      rating: rating,
      results: list_(data.results),
      liked: list_(data.liked),
      recommend: clean_(data.recommend, 30),
      speed: clean_(data.speed, 30),
      quote: quote,
      consent: consent,
      publishable: publishable,
      privateFeedback: feedback,
      hasPhoto: hasPhoto,
      photoUrl: photoUrl,
      approved: false,
      id: id,
      userAgent: clean_(data.userAgent, MAX.url),
      pageUrl: clean_(data.pageUrl, MAX.url)
    };
    var row = COLUMNS.map(function (key) { return safeCell_(record[key]); });
    sheet.appendRow(row);
    var last = sheet.getLastRow();
    sheet.getRange(last, COLUMNS.indexOf('approved') + 1).insertCheckboxes();
    SpreadsheetApp.flush();
    lock.releaseLock();

    notify_(record);
    return json_({ ok: true, id: id });
  } catch (err) {
    return json_({ ok: false, error: String(err && err.message || err) });
  } finally {
    try { lock.releaseLock(); } catch (ignore) {}
  }
}

function doGet(e) {
  try {
    var action = e && e.parameter && e.parameter.action;
    if (action === 'published') return json_({ ok: true, testimonials: published_() });
    return json_({ ok: true, message: 'Invespy testimonials endpoint is live' });
  } catch (err) {
    return json_({ ok: false, error: String(err && err.message || err), testimonials: [] });
  }
}

/**
 * Run this once from the editor (Run > setup). It creates the tab and the
 * photo folder and triggers the Google permission prompt.
 */
function setup() {
  var sheet = getSheet_();
  if (SAVE_PHOTOS) getPhotoFolder_();
  if (NOTIFY_EMAIL) MailApp.getRemainingDailyQuota();
  Logger.log('Ready. Tab "' + sheet.getName() + '" has ' + Math.max(0, sheet.getLastRow() - 1) + ' row(s).');
}

/* ------------------------------ Published feed ------------------------ */

/**
 * Rows that are consented, publishable and ticked "approved", newest first,
 * in the exact shape the website embed reads:
 * { id, company, name, title, project, rating, quote, photo, date }
 * consent and approved are always true here. They are included so that a saved
 * copy of this feed can go straight into cards/render_cards.py --from-json.
 */
function published_() {
  var sheet = getSheet_();
  var values = sheet.getDataRange().getValues();
  if (values.length < 2) return [];
  var head = values[0].map(function (h) { return String(h).trim(); });
  var col = {};
  COLUMNS.forEach(function (key) { col[key] = head.indexOf(key); });
  var out = [];
  for (var r = 1; r < values.length; r++) {
    var row = values[r];
    var get = function (key) { return col[key] >= 0 ? row[col[key]] : ''; };
    if (!isTrue_(get('approved')) || !isTrue_(get('consent')) || !isTrue_(get('publishable'))) continue;
    var quote = unsafe_(get('quote'));
    if (!quote) continue;
    var date = get('timestamp');
    out.push({
      id: String(get('id') || 'row-' + (r + 1)),
      company: unsafe_(get('company')),
      name: unsafe_(get('contact')),
      title: unsafe_(get('jobTitle')),
      project: unsafe_(get('project')),
      rating: Number(get('rating')) || 5,
      quote: quote,
      photo: publicPhoto_(String(get('photoUrl') || '')),
      consent: true,
      approved: true,
      date: date instanceof Date ? Utilities.formatDate(date, 'Etc/UTC', 'yyyy-MM-dd') : String(date).slice(0, 10)
    });
  }
  out.reverse();
  return out;
}

/** Turns the stored Drive link into an image link the website can show. */
function publicPhoto_(url) {
  var m = /\/d\/([\w-]{20,})/.exec(url) || /[?&]id=([\w-]{20,})/.exec(url);
  if (!m) return /^https:\/\//.test(url) ? url : '';
  if (SHARE_APPROVED_PHOTOS) {
    try {
      var file = DriveApp.getFileById(m[1]);
      if (file.getSharingAccess() !== DriveApp.Access.ANYONE_WITH_LINK) {
        file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
      }
    } catch (err) { return ''; }
  } else {
    return '';
  }
  return 'https://drive.google.com/thumbnail?id=' + m[1] + '&sz=w400';
}

/* ------------------------------ Helpers ------------------------------- */

function getSheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEET_NAME);
  if (!sheet) sheet = ss.insertSheet(SHEET_NAME);
  if (sheet.getLastRow() === 0) {
    sheet.getRange(1, 1, 1, COLUMNS.length).setValues([COLUMNS])
      .setFontWeight('bold').setFontColor('#FFFFFF').setBackground('#0D0220')
      .setVerticalAlignment('middle').setWrap(false);
    sheet.setFrozenRows(1);
    sheet.setRowHeight(1, 34);
    sheet.getRange(1, COLUMNS.indexOf('approved') + 1).setBackground('#E112DB')
      .setNote('Tick this box to publish the testimonial on the website feed.');
    sheet.setColumnWidth(COLUMNS.indexOf('quote') + 1, 420);
    sheet.setColumnWidth(COLUMNS.indexOf('privateFeedback') + 1, 320);
    sheet.setColumnWidth(COLUMNS.indexOf('results') + 1, 240);
    sheet.setColumnWidth(COLUMNS.indexOf('liked') + 1, 240);
    sheet.setColumnWidth(COLUMNS.indexOf('timestamp') + 1, 150);
    sheet.getRange(2, COLUMNS.indexOf('timestamp') + 1, sheet.getMaxRows() - 1, 1).setNumberFormat('yyyy-mm-dd hh:mm');
    sheet.getRange(2, COLUMNS.indexOf('quote') + 1, sheet.getMaxRows() - 1, 1).setWrap(true);
    sheet.getRange(2, COLUMNS.indexOf('privateFeedback') + 1, sheet.getMaxRows() - 1, 1).setWrap(true);
  }
  return sheet;
}

function getPhotoFolder_() {
  var it = DriveApp.getFoldersByName(PHOTO_FOLDER_NAME);
  return it.hasNext() ? it.next() : DriveApp.createFolder(PHOTO_FOLDER_NAME);
}

/** Saves a data URL (JPEG or PNG) as a private Drive file and returns its link. */
function savePhoto_(dataUrl, id, company) {
  if (dataUrl.length > MAX.photo) throw new Error('photo too large');
  var m = /^data:(image\/(?:jpeg|png|webp));base64,([A-Za-z0-9+\/=]+)$/.exec(dataUrl);
  if (!m) throw new Error('unsupported image');
  var ext = m[1] === 'image/png' ? 'png' : m[1] === 'image/webp' ? 'webp' : 'jpg';
  var name = (clean_(company, 40).replace(/[^\w ]+/g, '').trim() || 'photo') + ' ' + id + '.' + ext;
  var blob = Utilities.newBlob(Utilities.base64Decode(m[2]), m[1], name);
  var file = getPhotoFolder_().createFile(blob);
  return file.getUrl();
}

function isDuplicate_(sheet, id) {
  var last = sheet.getLastRow();
  if (last < 2) return false;
  var n = Math.min(60, last - 1);
  var ids = sheet.getRange(last - n + 1, COLUMNS.indexOf('id') + 1, n, 1).getValues();
  for (var i = 0; i < ids.length; i++) if (String(ids[i][0]) === id) return true;
  return false;
}

/** Optional email alert. Does nothing while NOTIFY_EMAIL is empty. */
function notify_(record) {
  if (!NOTIFY_EMAIL) return;
  try {
    var kind = record.publishable ? 'New testimonial' : record.rating <= 3 ? 'Private feedback' : 'New response (no consent)';
    var lines = [
      kind + ' from ' + (record.contact || 'someone') + (record.company ? ' at ' + record.company : ''),
      '',
      'Rating: ' + record.rating + ' of 5',
      'Project: ' + (record.project || 'not given'),
      'Sent by link of: ' + (record.ref || 'not given'),
      '',
      record.publishable || record.quote ? 'Quote: ' + record.quote : 'Feedback: ' + (record.privateFeedback || 'none'),
      '',
      'Open the sheet: ' + SpreadsheetApp.getActiveSpreadsheet().getUrl()
    ];
    MailApp.sendEmail(NOTIFY_EMAIL, 'Invespy: ' + kind.toLowerCase() + (record.company ? ' from ' + record.company : ''), lines.join('\n'));
  } catch (err) {
    Logger.log('Notify failed: ' + err);
  }
}

function clean_(value, max) {
  if (value === null || value === undefined) return '';
  return String(value).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, '').replace(/\s+/g, ' ').trim().slice(0, max);
}

function list_(value) {
  if (!Array.isArray(value)) return clean_(value, MAX.list);
  return value.map(function (v) { return clean_(v, 80); }).filter(String).slice(0, 12).join('; ').slice(0, MAX.list);
}

/** Stops a text cell from being read as a formula by Sheets. */
function safeCell_(value) {
  if (typeof value === 'string' && /^[=+\-@\t\r]/.test(value)) return "'" + value;
  return value;
}

/** Removes the leading apostrophe added by safeCell_ if it was stored literally. */
function unsafe_(value) {
  var s = String(value === null || value === undefined ? '' : value).trim();
  return s.charAt(0) === "'" && /^'[=+\-@]/.test(s) ? s.slice(1) : s;
}

function isTrue_(value) {
  return value === true || String(value).trim().toLowerCase() === 'true';
}

function toDate_(value) {
  var d = value ? new Date(value) : new Date();
  return isNaN(d.getTime()) ? new Date() : d;
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
