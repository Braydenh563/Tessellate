// Whether a page run can keep a frame, whose realm has RTCPeerConnection back (L-ui-modernisation-3240).
// Argument: a JSON file of { html, csp, runs: { name: source } }. Prints { name: what the frame said, or null }.
const { chromium } = require('playwright');
const { html, csp, runs } = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const BASE = 'http://run.test/';
(async () => {
  const browser = await chromium.launch();
  const got = {};
  for (const [name, source] of Object.entries(runs)) {
    const page = await browser.newPage();
    await page.route('**/*', (r) => r.fulfill({ contentType: 'text/html', headers: { 'Content-Security-Policy': csp }, body: html }));
    await page.goto(BASE);
    got[name] = await page.evaluate((code) => new Promise((done) => {
      const said = [];
      //: A page that left for another one speaks here itself.
      addEventListener('message', (e) => { if (typeof e.data === 'string') said.push(e.data); else if (e.data && e.data.t === 'log') said.push(e.data.line ? `${e.data.line}: ${e.data.text}` : e.data.text); });
      postMessage({ mmRun: 1, type: 'run', kind: 'html', code }, '*');
      setTimeout(() => done(said), 700);
    }), source);
    await page.close();
  }
  await browser.close();
  console.log(JSON.stringify(got));
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
