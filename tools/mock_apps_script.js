// Runs apps-script/Code.gs against in-memory fakes of the Apps Script services.
// Nothing touches Google. Usage: node tools/mock_apps_script.js <payload.json> [payload2.json ...]
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(__dirname + '/../apps-script/Code.gs', 'utf8');

function makeSheet(name) {
  const s = {
    name, data: [], checks: [],
    getName() { return this.name; },
    getLastRow() { return this.data.length; },
    getLastColumn() { return this.data.reduce((m, r) => Math.max(m, r.length), 0); },
    getMaxRows() { return 1000; },
    setFrozenRows() {}, setRowHeight() {}, setColumnWidth() {},
    appendRow(r) { this.data.push(r.slice()); },
    getRange(r, c, nr = 1, nc = 1) {
      const chain = {
        setValues(v) { for (let i = 0; i < nr; i++) { s.data[r - 1 + i] = s.data[r - 1 + i] || []; for (let j = 0; j < nc; j++) s.data[r - 1 + i][c - 1 + j] = v[i][j]; } return chain; },
        getValues() { const out = []; for (let i = 0; i < nr; i++) { const row = []; for (let j = 0; j < nc; j++) row.push((s.data[r - 1 + i] || [])[c - 1 + j] ?? ''); out.push(row); } return out; },
        setValue(v) { s.data[r - 1] = s.data[r - 1] || []; s.data[r - 1][c - 1] = v; return chain; },
        insertCheckboxes() { s.checks.push([r, c]); return chain; },
        setFontWeight() { return chain; }, setFontColor() { return chain; }, setBackground() { return chain; },
        setVerticalAlignment() { return chain; }, setWrap() { return chain; }, setNote() { return chain; }, setNumberFormat() { return chain; },
      };
      return chain;
    },
    getDataRange() { return s.getRange(1, 1, Math.max(1, s.getLastRow()), Math.max(1, s.getLastColumn())); },
  };
  return s;
}

function makeEnv() {
  const log = { files: [], mails: [], folders: [], logs: [] };
  const sheets = {};
  const ss = { getSheetByName: n => sheets[n] || null, insertSheet: n => (sheets[n] = makeSheet(n)), getUrl: () => 'https://docs.google.com/spreadsheets/d/EXAMPLE/edit' };
  const sandbox = {
    console,
    SpreadsheetApp: { getActiveSpreadsheet: () => ss, flush() {} },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    Utilities: {
      getUuid: () => 'uuid-' + Math.random().toString(36).slice(2),
      base64Decode: s => Array.from(Buffer.from(s, 'base64')),
      newBlob: (bytes, type, name) => ({ bytes: Buffer.from(bytes), getContentType: () => type, getName: () => name }),
      formatDate: (d, tz) => d.toLocaleString('en-GB', { timeZone: tz }),
    },
    DriveApp: {
      getFoldersByName(n) { const f = log.folders.filter(x => x.name === n); let i = 0; return { hasNext: () => i < f.length, next: () => f[i++] }; },
      createFolder(n) {
        const f = { name: n, files: [], isTrashed: () => false, getUrl: () => 'https://drive.google.com/drive/folders/EXAMPLE',
          createFile(b) { const file = { blob: b, getUrl: () => 'https://drive.google.com/file/d/FILE' + (log.files.length + 1) + '/view' }; log.files.push(file); f.files.push(file); return file; } };
        log.folders.push(f); return f;
      },
    },
    MailApp: { sendEmail: o => { if (process.env.MOCK_MAIL_FAIL) throw new Error('Service invoked too many times for one day: email'); log.mails.push(o); }, getRemainingDailyQuota: () => 100 },
    ContentService: { createTextOutput: s => ({ s, setMimeType() { return this; } }), MimeType: { JSON: 'json' } },
    Logger: { log: m => log.logs.push(String(m)) },
  };
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox);
  return { sandbox, log, sheets };
}

const env = makeEnv();
const out = [];
const call = (fn, arg) => { const r = env.sandbox[fn](arg); return r ? JSON.parse(r.s) : undefined; };
env.sandbox.setup();
out.push({ setupLogs: env.log.logs, folders: env.log.folders.map(f => f.name), tabs: Object.keys(env.sheets) });
for (const f of process.argv.slice(2)) {
  out.push({ post: f, result: call('doPost', { postData: { contents: fs.readFileSync(f, 'utf8') } }) });
}
if (process.argv[2]) out.push({ duplicate: call('doPost', { postData: { contents: fs.readFileSync(process.argv[2], 'utf8') } }) });
out.push({ honeypot: call('doPost', { postData: { contents: JSON.stringify({ website: 'spam', rating: 5, company: 'Spam' }) } }) });
out.push({ badJson: call('doPost', { postData: { contents: 'nope' } }) });
try { env.sandbox.testEmail(); } catch (e) { env.log.logs.push("testEmail error: " + e.message); }
const sheet = env.sheets['Submissions'];
const short = v => typeof v === 'string' && v.length > 70 ? v.slice(0, 70) + '...' : v;
out.push({ headers: sheet.data[0], rows: sheet.data.slice(1).map(r => r.map(short)), checkboxes: sheet.checks });
out.push({ folderCount: env.log.folders.length, files: env.log.files.map(f => ({ name: f.blob.getName(), type: f.blob.getContentType(), bytes: f.blob.bytes.length })) });
out.push({ mails: env.log.mails.map(m => ({ to: m.to, subject: m.subject, attachments: (m.attachments || []).map(b => b.getName() + ' ' + b.bytes.length), inline: Object.keys(m.inlineImages || {}), hasCid: m.htmlBody.includes('cid:card') })) });
out.push({ published: call('doGet', { parameter: { action: 'published' } }), plainGet: call('doGet', {}) });
if (env.log.mails[0]) fs.writeFileSync('/tmp/mock-mail.html', env.log.mails[0].htmlBody);
if (env.log.mails.length) fs.writeFileSync('/tmp/mock-mail-test.html', env.log.mails[env.log.mails.length - 1].htmlBody);
console.log(JSON.stringify(out, null, 1));
