// The README's screenshots, every one, from one notebook in one theme.
//
// INBOX 431 (g), the owner: "remake and retake the screenshots for the readme
// file ... take the screenshots in dark mode but maybe have a dark/light
// comparison image ... make sure all main features are properly shown."
//
// Against the notebook `seed-showcase.py` writes on a fresh data dir:
//
//   bash scratchpad/ui-sweeps/serve.sh 8861 /tmp/mm-a861
//   .venv/bin/python scratchpad/ui-sweeps/seed-showcase.py 8861 /tmp/mm-a861
//   BASE=http://127.0.0.1:8861 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers \
//     node scratchpad/ui-sweeps/readmeshots.js
//
// Dark at 1440x900, one device pixel a CSS pixel: the README shows them at
// 850px, and two device pixels doubled every file past the 400 KB a README
// image should stay under. ONLY=graph,map retakes some; SKIP=phone leaves
// some, and DESIGN=blend takes them in the new design. Three files are not a tab: `theme-split.png` (one view, both
// themes, joined down the middle), `atlas.png` (Atlas with a mood, from the
// app's own renderer) and `phone.png` (390 wide, its own context).
//
// Ask and Chat need a model. A stand-in answers them
// (`scratchpad/fake_answer_server.py`, the same one readme-ask.js used): it
// replies with a written answer, and the app grounds that answer against the
// notes it retrieved like any other, so the citation marks on screen are the
// app's own. It runs only for those two shots, so nothing else on screen
// (the dashboard's greeting, a digest) is ever written by it.
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
// The README presentation frame: every capture sits in one window on one
// backdrop built from the app's own dark tokens (L-general-172). Rendered by
// Playwright from a small HTML page, then quantised by shotquant.py (was shotframe.js).
//
// Output page is 850 CSS px wide at deviceScaleFactor 2 = 1700 px, the README
// shows it at 850. The window is 770 wide (padding 40 each side), 1440x900
// captures scale to 770x481, so every framed shot has the same size.

const PAGE_W = 850;
const PAD = 40;
const WIN_W = PAGE_W - 2 * PAD;
const WIN_H = Math.round(WIN_W * 900 / 1440);
const PAGE_H = WIN_H + 2 * PAD;

//: The tokens, read from :root in the dark theme (never invented).
async function readTokens(page) {
  return page.evaluate(() => {
    const cs = getComputedStyle(document.documentElement);
    const g = (n) => cs.getPropertyValue(n).trim();
    return { page: g('--page'), accent: g('--accent'), soft: g('--accent-soft'), s2: g('--surface-2'), s3: g('--surface-3') };
  });
}

function backdrop(t) {
  //: The app's page gradient, with the accent glowing from two corners, and
  //: a faint hexagon tile (the app's name) at low opacity.
  const hex = encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="56" height="97"><path d="M28 2 54 17v30L28 62 2 47V17zM28 62v30M2 47 28 62M54 47 28 62" fill="none" stroke="white" stroke-width="1"/></svg>`);
  return `
  background:
    radial-gradient(60% 70% at 0% 0%, ${t.soft}, transparent 70%),
    radial-gradient(60% 70% at 100% 100%, ${t.soft}, transparent 70%),
    ${t.page};`
    + `--tile:url("data:image/svg+xml,${hex}");`;
}

function html(t, img, kind) {
  const win = {
    shot: `width:${WIN_W}px;height:${WIN_H}px;border-radius:12px;`,
    phone: `height:${WIN_H}px;width:${Math.round(WIN_H * 390 / 844)}px;border-radius:30px;`,
    square: `height:${WIN_H}px;width:${WIN_H}px;border-radius:12px;`,
  }[kind];
  const phoneBezel = kind === 'phone' ? 'border:5px solid #05060a;' : '';
  return `<!doctype html><meta charset="utf-8"><style>
html,body{margin:0}
body{width:${PAGE_W}px;height:${PAGE_H}px;position:relative;overflow:hidden;${backdrop(t)}}
body::before{content:"";position:absolute;inset:0;background-image:var(--tile);opacity:.05}
.win{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);overflow:hidden;box-sizing:border-box;${win}${phoneBezel}
 border:1px solid rgba(255,255,255,.14);
 box-shadow:0 1px 2px rgba(0,0,0,.35),0 8px 16px rgba(0,0,0,.30),0 24px 48px rgba(0,0,0,.35);background:#000}
.win img{display:block;width:100%;height:100%;object-fit:cover;object-position:top}
</style><div class="win"><img src="data:image/png;base64,${img.toString('base64')}"></div>`;
}

//: capture: Buffer of a 2x PNG. Writes the raw framed PNG to `out`.
async function frame(browser, tokens, capture, out, kind = 'shot') {
  const ctx = await browser.newContext({ viewport: { width: PAGE_W, height: PAGE_H }, deviceScaleFactor: 2 });
  const p = await ctx.newPage();
  await p.setContent(html(tokens, capture, kind));
  await p.waitForTimeout(250);
  await p.screenshot({ path: out });
  await ctx.close();
}

let TOKENS = null;

const PW = 'testpassword123';
const BASE = process.env.BASE || 'http://127.0.0.1:8861';
const OUT = process.env.OUT || 'docs/screenshots';
const ROOT = path.resolve(__dirname, '..', '..');
const PY = process.env.SWEEP_PY || require('./lib.js').venvPython();
const FAKE_PORT = Number(process.env.FAKE_PORT || 8872);
const MODEL = 'local-model';
const only = new Set((process.env.ONLY || '').split(',').filter(Boolean));
const skip = new Set((process.env.SKIP || '').split(',').filter(Boolean));
const wanted = (file) => (!only.size || only.has(file)) && !skip.has(file);

//: The page the OCR shot reads: a stand-up's whiteboard, typed so the read
//: is checkable against the words written here.
const OCR_PAGE = `<!doctype html><meta charset="utf-8"><body style="margin:0;width:900px;height:560px;background:#fbfaf6;font-family:Arial,sans-serif;color:#1b1b1b"><div style="padding:44px 56px;font-size:30px;line-height:1.55"><b style="font-size:38px">Harbor stand-up, Tuesday</b><br>Ship the offline banner by Friday.<br>Priya reviews the import report.<br>Book the demo room for 3 pm.<br>Next: price the beta and email the pilot users.</div></body>`;

const SHOTS = [
  { file: 'dashboard', tab: 'dashboard' },
  { file: 'notes', tab: 'notes', sub: 'notes' },
  { file: 'graph', tab: 'graph', sub: 'graph' },
  { file: 'library', tab: 'library' },
  { file: 'activity', tab: 'library', sub: 'activity' },
  { file: 'timeline', tab: 'timeline', sub: 'timeline' },
  { file: 'reminders', tab: 'reminders' },
  { file: 'documents', tab: 'library', sub: 'documents' },
  { file: 'focus', tab: 'library', sub: 'focus' },
  { file: 'whiteboard', tab: 'library', sub: 'board', board: 'Harbor launch board' },
  { file: 'map', tab: 'library', sub: 'board', board: 'Portugal trip' },
  { file: 'chat-empty', tab: 'chat', sub: 'chat-empty' },
  { file: 'ocr', tab: 'library', sub: 'ocr' },
  { file: 'reader', tab: 'library', sub: 'reader' },
  { file: 'palette', tab: 'notes', sub: 'palette' },
  { file: 'features', tab: 'dashboard', sub: 'features' },
  { file: 'settings', tab: 'dashboard', sub: 'appearance' },
  { file: 'your-look', tab: 'dashboard', sub: 'your-look' },
  { file: 'statistics', tab: 'dashboard', sub: 'statistics' },
  { file: 'code', tab: 'library', sub: 'code' },
  { file: 'contacts-web', tab: 'graph', sub: 'contacts-web' },
  { file: 'screensaver', tab: 'dashboard', sub: 'screensaver' },
];

//: The code editor's document: the notebook's own runner, working out a pace.
const CODE = {
  title: 'half-marathon-pace',
  file_type: 'js',
  content: [
    '// What each long run has to be, for a half marathon in 1:55.',
    'const goalMinutes = 115;',
    'const distance = 21.1;',
    'const longRuns = [10, 12, 14, 16, 18];',
    '',
    'const clock = (minutes) => {',
    '  const whole = Math.floor(minutes);',
    '  return `${whole}:${String(Math.round((minutes - whole) * 60)).padStart(2, "0")}`;',
    '};',
    '',
    'const racePace = goalMinutes / distance;',
    'console.log(`Race pace: ${clock(racePace)} a kilometre`);',
    '',
    'for (const km of longRuns) {',
    '  const easy = racePace * 1.18;',
    '  console.log(`${km} km easy at ${clock(easy)}, about ${Math.round(easy * km)} minutes`);',
    '}',
  ].join('\n'),
};

//: Seven people a person could know, joined by a company, a tag or an address.
const PEOPLE = [
  ['Priya Nair', 'Reviews the import report.', 'Harbor', 'priya@harbor.example', 'launch'],
  ['Tom Okafor', 'Designer on the onboarding.', 'Harbor', 'tom@harbor.example', 'launch, running'],
  ['Lena Fischer', 'Writes the store listing.', 'Harbor', 'lena@harbor.example', 'launch'],
  ['Marco Reis', 'The quinta near Pinhao.', 'Quinta do Vale', 'marco@quintadovale.example', 'portugal'],
  ['Ines Reis', 'Meets us at the station.', 'Quinta do Vale', 'ines@quintadovale.example', 'portugal'],
  ['Sam Whitlock', 'Sunday long runs.', 'Riverside Runners', 'sam@riverside.example', 'running'],
  ['Jo Adeyemi', 'Paces the half marathon.', 'Riverside Runners', 'jo@riverside.example', 'running, portugal'],
];

//: Written in the notes' own words, because the citations have to be earned:
//: grounding scores each sentence against the notes the app retrieved.
const ASK = {
  question: 'What do I still need to book for Portugal?',
  answer: [
    'Most of the trip is booked: the flights are done (out to Lisbon, back from Porto) and so is the night at a quinta near Pinhão.',
    '',
    'Two things are still open:',
    '',
    '- **The Alfa Pendular tickets.** Lisbon to Porto takes 2h50, and tickets open 60 days ahead at half price if booked early.',
    '- **The hire car in Porto.** It is only for the Douro valley, for the river road from Régua to Pinhão.',
    '',
    'For Sintra no booking is needed beyond a timed ticket for Pena Palace.',
  ].join('\n'),
  followups: ['When do the train tickets open?', 'What is the budget for the trip?'],
};
const CHAT = {
  question: 'What should I pack for the Portugal trip?',
  answer: [
    'Four things are on your packing list:',
    '',
    '1. **Walking shoes with grip.** The pavements in Lisbon and Porto are polished stone.',
    '2. **A light jacket.** It is for the evenings.',
    '3. **A plug adapter.**',
    '4. **The rail pass printout.** You need it for the train from Lisbon to Porto.',
    '',
    'The hire car in Porto is still to book, and it is only for the Douro valley.',
  ].join('\n'),
  followups: ['What else is left to book?', 'How long is the train to Porto?'],
};

function waitForFake() {
  return new Promise((resolve) => {
    let tries = 0;
    const poke = () => {
      const req = http.get(`http://127.0.0.1:${FAKE_PORT}/v1/models`, (res) => { res.resume(); resolve(true); });
      req.on('error', () => (++tries > 40 ? resolve(false) : setTimeout(poke, 250)));
    };
    poke();
  });
}

async function signIn(page) {
  await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#lock-password', { state: 'visible', timeout: 20000 });
  await page.fill('#lock-password', PW);
  await page.click('#lock-submit');
  await page.waitForTimeout(3500);
  await page.evaluate(() => document.getElementById('onboarding-overlay')?.classList.add('hidden'));
  //: The first-start "Check for updates automatically?" question (ask once,
  //: update-dialogs.js) answered the way a person answers it, "Don't check",
  //: which saves the answer so it never comes back on this data dir. Left
  //: open it sat over the dashboard shot.
  const dont = page.getByRole('button', { name: "Don't check" });
  //: It can arrive after the 3.5 s settle (it sat over the palette shot on
  //: 2026-11-21), so wait for it rather than glance once.
  if (await dont.waitFor({ state: 'visible', timeout: 12000 }).then(() => true, () => false)) {
    await dont.click();
    await page.waitForTimeout(800);
  }
}

//: What is on screen at capture, counted: a toast, a skeleton placeholder, or
//: an open confirm/modal dialog the shot is not of. Printed per file, and a
//: non-zero count is a retake, not a caption.
const audit = (page) => page.evaluate(() => {
  const shown = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
  return {
    toasts: document.querySelectorAll('#toast-box > *').length,
    skeletons: [...document.querySelectorAll('.skeleton, [class*="skeleton"]')].filter(shown).length,
    dialogs: [...document.querySelectorAll('dialog[open], .confirm-overlay, #confirm-dialog')].filter(shown).length,
  };
});

//: **What is hidden, and why.** `#ai-status` reads "Search AI didn't load"
//: here because this sandbox never installs `sentence-transformers`
//: (CLAUDE.md section 7): an artefact of the machine, not a state a person
//: who installed the app sees. The agent monitor and a toast are closed the
//: way a person closes them. Nothing else is altered. `el.style`, because the
//: CSP refuses an injected stylesheet.
const tidy = (page) => page.evaluate(() => {
  for (const el of document.querySelectorAll('.ai-status-wrap')) el.style.visibility = 'hidden';
  document.getElementById('agent-monitor')?.classList.add('hidden');
  //: Count bubbles are news, not the feature a shot is of: the Tidy "37"
  //: and the bell's unread count read as noise in a picture.
  for (const el of document.querySelectorAll('.tab-badge, #notif-btn > :not(.ph-bell)')) el.style.display = 'none';
  //: The bell's count is a ::after on `.has-unread`; a count in a picture is noise.
  document.getElementById('notif-btn')?.classList.remove('has-unread');
  document.getElementById('toast-box')?.replaceChildren();
  //: A headless browser refuses notifications, and the app says so: put away as a person puts it away.
  const strip = document.getElementById('notif-x');
  if (strip?.getBoundingClientRect().width) strip.click();
});

async function context(browser, opts = {}) {
  //: TZ_ID (default Asia/Singapore): the clock and every date on screen are
  //: the browser's local time, and this sandbox's is UTC, which put the
  //: dashboard's greeting at 5 in the morning. A person in another time
  //: zone, not a faked clock.
  const ctx = await browser.newContext({
    viewport: { width: 1440, height: 900 }, deviceScaleFactor: Number(process.env.SCALE || 2),
    timezoneId: process.env.TZ_ID || 'Asia/Singapore', permissions: ['notifications'], ...opts,
  });
  await ctx.addInitScript((graph) => {
    try {
      if (graph.design) localStorage.setItem('design', graph.design);
      localStorage.setItem('onboardingDone', '1');
      localStorage.setItem('tourDone', '1');
      localStorage.setItem('nm-buddy-hint', 'done');
      //: The graph's own View settings, as a person sets them. Group by
      //: category off: on, each category is pulled into a tight knot of its
      //: own and the links between subjects (the webs the owner asked to
      //: see) are stretched across empty space; off, the layout follows the
      //: links, so the dense clusters, the sparse web and the loose notes
      //: each take the shape their links give them.
      localStorage.setItem('graph-spread', graph.spread);
      localStorage.setItem('graph-gravity', graph.gravity);
      localStorage.setItem('graph-group', graph.group);
    } catch (e) {}
  }, { spread: process.env.GRAPH_SPREAD || '50', gravity: process.env.GRAPH_GRAVITY || '50', group: process.env.GRAPH_GROUP || '0', design: process.env.DESIGN || '' });
  return ctx;
}

//: Leaves an open document or board for the Library's own gallery: opening
//: the tab reopens whatever was open last, and its sub-tabs are not there.
async function libraryHome(page) {
  await page.evaluate(() => {
    for (const id of ['ocr-close', 'wb-back-to-boards', 'doc-back']) {
      const b = document.getElementById(id);
      if (b && b.getBoundingClientRect().width > 0) b.click();
    }
  });
  await page.waitForTimeout(800);
}

async function openBoard(page, name) {
  //: The way a person opens one: Boards & maps, then the card.
  await libraryHome(page);
  await page.click('#library-subtabs button[data-target="library-view-whiteboard"]').catch(() => {});
  await page.waitForTimeout(1200);
  await page.locator('.library-board-card', { hasText: name }).first().click({ timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(3500);
}

async function setBuddy(page, value) {
  await page.evaluate(() => openSettingsModal('appearance'));
  //: The panel's parts load when it opens, and a change before then is heard by nobody.
  await page.waitForTimeout(3000);
  await page.evaluate((v) => {
    const select = $('avatar-buddy');
    select.value = v;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    if (v !== 'off') {
      const size = $('avatar-buddy-size');
      size.value = '1.3';
      size.dispatchEvent(new Event('change', { bubbles: true }));
    }
  }, value);
  await page.waitForTimeout(800);
}

async function stage(page, shot) {
  await page.click(`[data-tab="${shot.tab}"]`).catch(() => {});
  await page.waitForTimeout(2500);
  switch (shot.sub) {
    case 'timeline':
      //: Today, the dock's own button: the feed opens on the furthest-out
      //: date, which in a notebook with reminders is a week from now.
      await page.click('#timeline-jump-today').catch(() => {});
      await page.waitForTimeout(1500);
      //: The month calendar, the view's own toggle (it sits in Options):
      //: one week of the feed read as a bare list (owner, 2026-10-12).
      await page.evaluate(() => document.getElementById('timeline-view-calendar')?.click());
      await page.waitForTimeout(1500);
      break;
    case 'notes':
      await page.evaluate(() => window.showNotesSection && showNotesSection('browse'));
      await page.waitForTimeout(1500);
      break;
    case 'graph':
      //: Labels on, the graph's own View setting: with them the clusters
      //: say what they are (Harbor, Portugal, sourdough) at a glance.
      await page.evaluate(() => {
        //: The Web layout, whatever this notebook was last left on (the choice is kept with the notebook).
        apiJson('/graph/unpin-all', { method: 'POST' }); // an earlier run's pins stretch the map
        const layout = document.getElementById('graph-layout');
        if (layout.value !== 'force') { layout.value = 'force'; layout.dispatchEvent(new Event('change', { bubbles: true })); }
        const box = document.getElementById('graph-labels');
        if (box && !box.checked) { box.checked = true; box.dispatchEvent(new Event('change', { bubbles: true })); }
      });
      //: The layout settles over a few seconds; the shot is of it at rest.
      await page.waitForTimeout(7000);
      //: A hub whose links reach into other categories rests far out, past
      //: the leash (graph-arrange-worker); a person drags it home, which pins
      //: it. The same here: each dot more than 2.5x the median nearest-dot
      //: distance from its neighbours is pinned beside its own category's
      //: median point, then the map is reloaded and left to settle.
      const pins = await page.evaluate(async () => {
        const ns = graphNodesRef || [];
        const near = (a) => Math.min(...ns.filter((b) => b !== a).map((b) => Math.hypot(a.x - b.x, a.y - b.y)));
        const d = ns.map(near).sort((x, y) => x - y);
        const limit = 2.0 * d[Math.floor(d.length / 2)];
        const put = [];
        for (const a of ns.filter((n) => near(n) > limit)) {
          const mates = ns.filter((b) => b !== a && b.category === a.category && near(b) <= limit);
          if (!mates.length) continue;
          const xs = mates.map((b) => b.x).sort((p, q) => p - q);
          const ys = mates.map((b) => b.y).sort((p, q) => p - q);
          const x = xs[Math.floor(xs.length / 2)] + 30;
          const y = ys[Math.floor(ys.length / 2)] + 30;
          await graphPinSave(a.id, x, y);
          put.push([a.id, Math.round(x), Math.round(y)]);
        }
        return put;
      });
      console.log('GRAPHPINS', JSON.stringify(pins));
      await page.click('#graph-refresh').catch(() => {});
      await page.waitForTimeout(9000);
      await page.click('#graph-zoom-fit').catch(() => {});
      await page.waitForTimeout(1500);
      //: Compactness, from the graph's own node data: each dot's distance to
      //: the nearest other dot; the largest must stay under 2.5x the median.
      console.log('GRAPH', JSON.stringify(await page.evaluate(() => {
        window.__gk = Object.keys((graphNodesRef || [])[0] || {}).join();
        const ns = (typeof graphNodesRef !== 'undefined' && graphNodesRef) || [];
        const d = ns.map((a) => Math.min(...ns.filter((b) => b !== a).map((b) => Math.hypot(a.x - b.x, a.y - b.y)))).sort((x, y) => x - y);
        const med = d[Math.floor(d.length / 2)];
        const worst = ns.map((a, i) => [a, Math.min(...ns.filter((b) => b !== a).map((b) => Math.hypot(a.x - b.x, a.y - b.y)))]).sort((p, q) => q[1] - p[1]).slice(0, 4).map(([a, v]) => `${a.title || a.label || a.id}:${Math.round(v)}`);
        return { keys: window.__gk, worst, n: ns.length, median: Math.round(med), max: Math.round(d[d.length - 1]), ratio: +(d[d.length - 1] / med).toFixed(2) };
      })));
      break;
    case 'activity':
      await libraryHome(page);
      await page.click('#library-subtabs button[data-target="library-view-documents"]').catch(() => {});
      await page.waitForTimeout(1200);
      await page.click('.library-chip[data-kind="activity"]').catch(() => {});
      await page.waitForTimeout(2000);
      break;
    case 'documents':
    case 'focus': {
      //: The app's own route in (`openDocument`), on the long brief.
      //: The tab first, settled: opening Documents reopens the last document
      //: by itself, and when that landed after `openDocument` the shot was of
      //: the recipe rather than the brief.
      await page.evaluate(() => switchTab('documents'));
      await page.waitForTimeout(2500);
      await page.evaluate(async () => {
        const list = await (await api('/documents')).json();
        const doc = list.find((d) => /launch brief/i.test(d.title || '')) || list[0];
        await openDocument(doc.id);
      });
      await page.waitForSelector('#doc-editor .cm-content', { state: 'visible', timeout: 15000 }).catch(() => {});
      await page.waitForTimeout(2000);
      const title = await page.evaluate(() => document.getElementById('doc-title')?.value || '');
      if (!/launch brief/i.test(title)) console.log('NOTE: documents shot opened', JSON.stringify(title));
      if (shot.sub === 'focus') {
        await page.evaluate(() => toggleDocFocus(true));
        await page.waitForTimeout(800);
        await page.evaluate(() => document.getElementById('doc-focus-prose')?.click());
        await page.waitForTimeout(2500);
      }
      break;
    }
    case 'board':
      await openBoard(page, shot.board);
      if (shot.file === 'map') {
        //: Tidy (the map's own command) lays the tree out both ways from
        //: the root, as `layout: tree-both` asks; a seeded map has the
        //: server's first-guess positions until something arranges it.
        await page.evaluate(async () => { if (window.wbMapTidy) await wbMapTidy({ quiet: true }); });
        await page.waitForTimeout(1500);
      }
      //: Fit to screen, the board's View action, as on any first look.
      await page.evaluate(() => wbZoomToFit({ animate: false }));
      await page.waitForTimeout(1500);
      break;
    case 'ocr': {
      //: A real read (L917): a page drawn here, uploaded the way the
      //: Library's Upload does, and read by the Tesseract program, which this
      //: shot needs on PATH with pytesseract (`apt-get install tesseract-ocr`).
      const scan = await (await page.context().browser().newContext()).newPage();
      await scan.setViewportSize({ width: 900, height: 560 });
      await scan.setContent(OCR_PAGE);
      const png = (await scan.screenshot({ type: 'png' })).toString('base64');
      await scan.context().close();
      const media = await page.evaluate(async (b64) => {
        const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
        const fd = new FormData();
        fd.append('file', new File([bytes], 'harbor-standup-whiteboard.png', { type: 'image/png' }));
        fd.append('direct', 'true');
        const r = await fetch('/media/upload', { method: 'POST', body: fd, headers: { 'X-Auth-Token': authToken(), 'X-Workspace-ID': activeSpaceId() } });
        return r.json();
      }, png);
      await page.evaluate(async (m) => {
        const row = await apiJson(`/media/meta/${encodeURIComponent(m.url.split('/').pop())}`);
        openOcrWorkspace({ ...row, _isImage: true }, [{ ...row, _isImage: true }]);
      }, media);
      await page.waitForTimeout(2500);
      await page.evaluate(() => document.getElementById('ocr-read-page').click());
      await page.waitForFunction(() => !document.getElementById('ocr-read-page').disabled
        && document.querySelectorAll('#ocr-region-list > li').length >= 1, null, { timeout: 30000 });
      //: Checked, not assumed: the shot is only of a read that matches the page.
      const read = await page.evaluate(() => document.getElementById('ocr-region-list').textContent.replace(/\s+/g, ' '));
      if (!/Harbor stand-up, Tuesday Ship the offline banner by Friday\. Priya reviews the import report\./.test(read)) throw new Error(`ocr read: ${read}`);
      console.log('ocr read:', read.trim());
      //: On a fresh data dir the update question can land after sign-in's
      //: answer (it did, over this shot); answered here as signIn answers it.
      await page.getByRole('button', { name: "Don't check" }).click({ timeout: 3000 }).catch(() => {});
      await page.waitForTimeout(1500);
      break;
    }
    case 'chat-empty':
      //: No model connected (the seed's default backend is not running): a new
      //: chat, empty, with the starters and the saved chats beside it.
      await page.click('#chat-new').catch(() => {});
      await page.waitForTimeout(1500);
      break;
    case 'reader': {
      //: A three-page PDF drawn here and read the way the OCR shot reads its
      //: image: the page images in the rail, page one's regions outlined.
      await libraryHome(page);
      const scan = await (await page.context().browser().newContext()).newPage();
      await scan.setContent(`<!doctype html><meta charset="utf-8"><style>div{page-break-after:always;font:44px Georgia;line-height:1.7;padding:90px;color:#1b1b1b}b{font-size:56px}</style>
        <div><b>Harbor launch, kickoff notes</b><br>Ship the offline banner by Friday.<br>Priya reviews the import report.<br>Book the demo room for 3 pm.</div>
        <div><b>Decisions</b><br>Price the beta at nine dollars.<br>Email the pilot users on Monday.<br>Keep the sign-up to four fields.</div>
        <div><b>Actions</b><br>Rewrite the store listing first line.<br>Cut the onboarding to two screens.<br>Send the launch email at nine.</div>`);
      const pdf = (await scan.pdf({ format: 'A4' })).toString('base64');
      await scan.context().close();
      const media = await page.evaluate(async (b64) => {
        const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
        const fd = new FormData();
        fd.append('file', new File([bytes], 'harbor-kickoff-scan.pdf', { type: 'application/pdf' }));
        fd.append('direct', 'true');
        const r = await fetch('/media/upload', { method: 'POST', body: fd, headers: { 'X-Auth-Token': authToken(), 'X-Workspace-ID': activeSpaceId() } });
        return r.json();
      }, pdf);
      await page.evaluate(async (m) => {
        const row = await apiJson(`/media/meta/${encodeURIComponent(m.url.split('/').pop())}`);
        openOcrWorkspace({ ...row, _isImage: true }, [{ ...row, _isImage: true }]);
      }, media);
      await page.waitForTimeout(3000);
      await page.evaluate(() => document.getElementById('ocr-read-page').click());
      await page.waitForFunction(() => !document.getElementById('ocr-read-page').disabled
        && document.querySelectorAll('#ocr-region-list > li').length >= 1, null, { timeout: 40000 });
      await page.getByRole('button', { name: "Don't check" }).click({ timeout: 2000 }).catch(() => {});
      await page.waitForTimeout(1500);
      break;
    }
    case 'palette':
      //: The Notes sidebar fills after the tab opens; shot before it did, the
      //: palette sat over an empty Categories column (2026-11-21).
      await page.waitForSelector('#category-list > li', { timeout: 15000 }).catch(() => {});
      await page.evaluate(() => openPalette());
      await page.waitForTimeout(700);
      //: Typed: the palette is commands and places (INBOX 666), so a word
      //: that reaches several commands, and the hand-off to Find anything.
      await page.fill('#finder-input', 'new').catch(() => {});
      await page.waitForTimeout(1500);
      break;
    case 'features':
      await page.evaluate(() => openFeatures());
      await page.waitForTimeout(2500);
      break;
    case 'appearance':
      await page.evaluate(() => openSettingsModal('appearance'));
      await page.waitForTimeout(2500);
      break;
    case 'your-look':
      await page.evaluate(() => openSettingsModal('preferences'));
      await page.waitForTimeout(1000);
      await page.evaluate(() => {
        const fold = document.querySelector('#profile-look details');
        if (fold) fold.open = true;
        const name = document.getElementById('pref-display-name');
        name.value = 'Maya';
        name.dispatchEvent(new Event('input', { bubbles: true }));
        name.dispatchEvent(new Event('change', { bubbles: true }));
      });
      await page.waitForTimeout(1200);
      break;
    case 'statistics':
      await page.evaluate(() => openStatistics());
      await page.waitForSelector('.stats-chart', { timeout: 20000 });
      await page.waitForTimeout(2500);
      break;
    case 'code': {
      await page.evaluate(() => switchTab('documents'));
      await page.waitForTimeout(2500);
      await page.evaluate(async (code) => {
        const held = (await apiJson('/documents')).find((d) => d.title === code.title);
        const made = held || await apiJson('/documents', { method: 'POST', body: JSON.stringify(code) });
        await loadDocuments(made.id);
      }, CODE);
      await page.waitForSelector('#doc-editor .cm-content', { state: 'visible', timeout: 15000 });
      await page.waitForTimeout(2500);
      await page.click('#doc-editor .cm-content');
      await page.keyboard.press('Control+Shift+Enter');
      await page.waitForFunction(() => /18 km easy at/.test(document.getElementById('tab-documents')?.innerText.split('Race pace:').slice(-1)[0] || ''), null, { timeout: 15000 });
      await page.waitForTimeout(1500);
      await page.evaluate(() => { document.querySelector('#doc-editor .cm-scroller').scrollLeft = 0; });
      break;
    }
    case 'contacts-web':
      await page.evaluate(async (people) => {
        const held = await apiJson('/contacts');
        if ((held.items || held.contacts || held).length) return;
        for (const [name, description, company, email, tags] of people) {
          await apiJson('/contacts', { method: 'POST', body: JSON.stringify({ name, description, details: [{ kind: 'email', value: email }], fields: [{ label: 'Company', value: company }, { label: 'Tags', value: tags }] }) });
        }
      }, PEOPLE);
      await page.evaluate(() => ensureModule('graph').then(() => graphPeople.show()));
      await page.waitForTimeout(9000);
      break;
    case 'screensaver':
      //: The scene as it stands once drawn, the companion in it.
      await page.evaluate(() => screensaverDo('start', 'home'));
      await page.waitForSelector('body > .screensaver[data-ready]', { timeout: 60000 });
      await page.waitForTimeout(6000);
      break;
    default:
      break;
  }
}

async function unstage(page, shot) {
  await page.keyboard.press('Escape').catch(() => {});
  await page.waitForTimeout(500);
  if (shot.sub === 'focus') await page.evaluate(() => toggleDocFocus(false));
}

async function shoot(page, file, done, { keepFocus = false, clip, kind = 'shot' } = {}) {
  await tidy(page);
  //: Nothing hovered, nothing focused: a focus ring in a picture reads as a
  //: fault. A typed-into box (the palette, the agent) keeps its focus,
  //: since blurring it closes the overlay the shot is of.
  await page.mouse.move(1439, 899);
  if (!keepFocus) await page.evaluate(() => document.activeElement && document.activeElement.blur());
  await page.waitForTimeout(600);
  await tidy(page);
  const p = `${OUT}/${file}.png`;
  const seen = await audit(page);
  seen.look = await page.evaluate(() => `${document.documentElement.dataset.theme || 'none'}/${getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()}`);
  const buf = await page.screenshot({ ...(clip ? { clip } : {}) });
  await frame(page.context().browser(), TOKENS, buf, p, kind);
  done.push({ file, ...seen });
}

(async () => {
  const browser = await chromium.launch();
  const done = [];
  const ctx = await context(browser);
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('PAGEERROR', e.message, String(e.stack || '').split('\n').slice(1, 5).join(' | ')));
  await signIn(page);
  //: The theme through the app, the call the Appearance panel's own button
  //: makes: the stored server-side preference wins over localStorage.
  await page.evaluate(() => applyThemeChoice('dark', true));
  await page.waitForTimeout(900);
  await tidy(page);
  TOKENS = await readTokens(page);
  console.log('tokens', JSON.stringify(TOKENS));

  //: The companion has its own pictures; in the others it stands over what is shown.
  await setBuddy(page, 'off');
  await page.keyboard.press('Escape');
  for (const shot of SHOTS.filter((s) => wanted(s.file))) {
    if (shot.sub === 'screensaver') {
      await setBuddy(page, 'atlas');
      await page.keyboard.press('Escape');
    }
    await stage(page, shot);
    await shoot(page, shot.file, done, { keepFocus: shot.sub === 'palette' || shot.sub === 'agent' });
    await unstage(page, shot);
  }

  //: Light and dark of the same view, cut down the middle and joined: the
  //: left half from the light theme, the right from the dark, in a canvas on
  //: a blank page. Same data, same scroll, only the theme between them.
  if (wanted('theme-split')) {
    await page.click('[data-tab="dashboard"]');
    await page.waitForTimeout(3000);
    await tidy(page);
    await page.mouse.move(1439, 899);
    await page.evaluate(() => document.activeElement?.blur());
    const dark = await page.screenshot({ type: 'png' });
    await page.evaluate(() => applyThemeChoice('light', true));
    await page.waitForTimeout(2500);
    await tidy(page);
    const light = await page.screenshot({ type: 'png' });
    await page.evaluate(() => applyThemeChoice('dark', true));
    await page.waitForTimeout(900);
    const join = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })).newPage();
    await join.setContent('<body style="margin:0;background:#000"><canvas id="c" width="2880" height="1800" style="width:1440px;height:900px"></canvas></body>');
    await join.evaluate(async ({ a, b, seam }) => {
      const load = (src) => new Promise((ok) => { const img = new Image(); img.onload = () => ok(img); img.src = src; });
      const [left, right] = await Promise.all([load(a), load(b)]);
      const c = document.getElementById('c').getContext('2d');
      //: The new design's map stands at the right, so the seam runs through it.
      const at = seam * 2;
      c.drawImage(left, 0, 0, at, 1800, 0, 0, at, 1800);
      c.drawImage(right, at, 0, 2880 - at, 1800, at, 0, 2880 - at, 1800);
      //: A hairline where they meet, so the seam reads as intended.
      c.fillStyle = 'rgba(127,127,127,0.85)';
      c.fillRect(at - 2, 0, 4, 1800);
    }, { seam: process.env.DESIGN === 'blend' ? 1064 : 720, a: 'data:image/png;base64,' + light.toString('base64'), b: 'data:image/png;base64,' + dark.toString('base64') });
    const p = `${OUT}/theme-split.png`;
    await frame(browser, TOKENS, await join.screenshot(), p, 'shot');
    done.push({ file: 'theme-split' });
    await join.context().close();
  }

  //: Ask and Chat, against the stand-in model.
  if (['ask', 'agent', 'chat', 'companion'].some(wanted)) {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'readme-shots-'));
    const answerFile = path.join(tmp, 'answer.md');
    const followFile = path.join(tmp, 'followups.txt');
    const write = (x) => { fs.writeFileSync(answerFile, x.answer); fs.writeFileSync(followFile, x.followups.join('\n')); };
    write(ASK);
    const fake = spawn(PY, [path.join(ROOT, 'scratchpad', 'fake_answer_server.py'), String(FAKE_PORT)], {
      cwd: ROOT,
      env: { ...process.env, FAKE_ANSWER_FILE: answerFile, FAKE_FOLLOWUPS_FILE: followFile, FAKE_DELAY_MS: '10', FAKE_MODEL: MODEL },
      stdio: 'ignore',
    });
    try {
      console.log('fake up', await waitForFake());
      const set = await page.evaluate(async ({ base, model }) => {
        const out = [];
        const step = async (label, fn) => { try { const r = await fn(); out.push([label, r.status !== undefined ? r.status : 'ok']); } catch (e) { out.push([label, String(e.message || e)]); } };
        await step('provider', () => api('/models/provider', { method: 'POST', body: JSON.stringify({ provider: 'openai', base_url: base }) }));
        //: The app remembers a backend that failed a probe for a while (the
        //: dead default answered nothing through the earlier shots), so the
        //: switch is retried until it takes, as a person would press it again.
        for (let i = 0; i < 25; i++) {
          await new Promise((r) => setTimeout(r, 2000));
          await step('chat-model', () => api('/models/chat-model', { method: 'POST', body: JSON.stringify({ name: model }) }));
          if (out[out.length - 1][1] === 200) break;
          out.length = 1;
        }
        await step('refresh', () => refreshModelStatus());
        return out;
      }, { base: `http://127.0.0.1:${FAKE_PORT}/v1`, model: MODEL });
      console.log('model set', JSON.stringify(set));
      await page.waitForFunction(() => typeof modelStatus !== 'undefined' && modelStatus?.chat_model_installed === true, null, { timeout: 15000 })
        .catch(() => console.log('NOTE: chat model not reported installed'));
      await page.waitForTimeout(1500);
      if (wanted('ask')) {
        await page.evaluate(() => switchTab('notes'));
        await page.evaluate(() => showNotesSection('ask'));
        await page.waitForTimeout(900);
        await page.fill('#question', ASK.question);
        await page.click('#ask-btn');
        await page.waitForFunction(() => !document.getElementById('ai-answer').classList.contains('is-generating'), null, { timeout: 60000 }).catch(() => null);
        await page.waitForTimeout(3500);
        await page.fill('#question', ASK.question);
        await shoot(page, 'ask', done);
      }
      //: The popup agent as it opens over Notes, with a model connected:
      //: without one it opens on "No model is connected".
      if (wanted('agent')) {
        await page.evaluate(() => { switchTab('notes'); showNotesSection('browse'); });
        await page.waitForTimeout(1500);
        await page.evaluate(() => toggleAgentPalette());
        await page.waitForTimeout(1500);
        await shoot(page, 'agent', done, { keepFocus: true });
        await page.keyboard.press('Escape');
        await page.waitForTimeout(600);
      }
      if (wanted('chat')) {
        write(CHAT);
        await page.evaluate(() => switchTab('chat'));
        await page.waitForTimeout(1500);
        //: Chat's own New button: a fresh conversation, not a turn on
        //: whichever chat was open last.
        await page.click('#chat-new').catch(() => {});
        //: The Agent shot leaves the mode on Agent; Chat's shot is of Ask mode.
        await page.click('[data-chat-mode="chat"]').catch(() => {});
        await page.waitForTimeout(800);
        await page.fill('#chat-input', CHAT.question);
        await page.keyboard.press('Enter');
        await page.waitForTimeout(9000);
        await shoot(page, 'chat', done);
      }
      //: The corner companion, on Chat with a model connected (without one
      //: the composer carries a "No model is connected" bar). Chat is the
      //: page with the most open room, so the companion's own spot is beside
      //: the writing rather than on a list: on Notes it settled over the
      //: Categories heading.
      if (wanted('companion')) {
        if (!wanted('chat')) {
          await page.evaluate(async () => {
            switchTab('chat');
            const list = await (await api('/conversations')).json();
            const rows = Array.isArray(list) ? list : list.items || [];
            if (rows[0]) await openConversation(rows[0].id);
          });
          await page.waitForTimeout(1500);
        }
        await setBuddy(page, 'atlas');
        await page.keyboard.press('Escape');
        //: It walks to its own spot and settles; the shot is of it at rest.
        await page.waitForTimeout(9000);
        const where = await page.evaluate(() => {
          const r = document.getElementById('nm-buddy')?.getBoundingClientRect();
          return r ? [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] : null;
        });
        console.log('companion at', JSON.stringify(where));
        await shoot(page, 'companion', done);
        await setBuddy(page, 'off');
        await page.keyboard.press('Escape');
      }
    } finally {
      fake.kill();
    }
  }

  //: Phone width, dark, its own context (a viewport is fixed per context).
  if (wanted('phone')) {
    const phone = await context(browser, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    const tab = await phone.newPage();
    await signIn(tab);
    await tab.evaluate(() => applyThemeChoice('dark', true));
    await setBuddy(tab, 'off');
    await tab.keyboard.press('Escape');
    await tab.evaluate(() => switchTab('notes'));
    await tab.waitForTimeout(3000);
    await shoot(tab, 'phone', done, { kind: 'phone' });
    await phone.close();
  }

  //: Atlas, delighted, drawn by the app's own renderer (`atlasDraw`,
  //: atlas.js) through the avatar lab the app serves, on a night tile: its
  //: body is pale light, which vanishes on GitHub's white page without one.
  if (wanted('atlas')) {
    //: Drawn in the app, whose style sheets colour the figure: the avatar lab's page has none of them, and gave a black shape
    //: with no face (seen 2026-12-24).
    const lab = await (await context(browser)).newPage();
    await signIn(lab);
    await lab.evaluate(async (mood) => {
      await Promise.all([ensureModule('characters'), ensureModule('atlasFaces')]);
      localStorage.setItem('atlas-look', 'masculine');
      const holder = document.createElement('div');
      holder.id = 'readme-atlas';
      Object.assign(holder.style, {
        position: 'fixed', left: '0', top: '0', zIndex: '99999', width: '560px', height: '560px',
        display: 'grid', placeItems: 'center',
        background: 'radial-gradient(circle at 50% 42%, color-mix(in oklab, var(--accent) 34%, #14161f), #101218)',
      });
      holder.append(atlasDraw(400, mood, 'full'));
      document.body.append(holder);
    }, process.env.ATLAS_MOOD || 'delighted');
    await lab.waitForTimeout(2500);
    const p = `${OUT}/atlas.png`;
    await frame(browser, TOKENS, await lab.locator('#readme-atlas').screenshot(), p, 'square');
    done.push({ file: 'atlas' });
    await lab.context().close();
  }

  console.log(JSON.stringify(done));
  await browser.close();
})().catch((e) => { console.log('ERR', e.message); process.exit(1); });
