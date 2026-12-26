// INBOX 266 part 1 and INBOX 270's rule, the owner: "the user needs to be
// able to view and access what they want within around 3 clicks and they need
// to know how to instantly access what they want after loading the app."
//
// Each primary task is driven from a fresh load of the dashboard by pressing
// the controls a person would see, one visible click at a time, and the task
// passes when its end state is on screen within its budget (three, unless the
// row says otherwise and why). The count is the number of presses this script
// made, not an estimate: a path that needs a control the script could not find
// or press fails rather than being counted. Typing and the OS file dialog are
// not clicks and are not counted. The table these rows produce is in
// docs/roadmap/archive/agent-remaining/guideia.md.
//
//   BASE=http://127.0.0.1:8797 node scratchpad/ui-sweeps/clicks.js
//   ONLY="board" BASE=... node scratchpad/ui-sweeps/clicks.js   (rows whose task matches)
//
// Wants a notebook with at least one note; the bin path makes its own binned
// note (PREP below). Exit code 1 on any row over budget.
const { boot } = require('./lib.js');

const dash = (label) => `#tab-dashboard button:has-text("${label}")`;
const settings = (section) => ['#settings-btn', `#settings-modal [data-section="${section}"]`];
// checkVisibility, not offsetParent: a tab page and the Settings modal are
// fixed-position, and a fixed element has no offsetParent however visible.
// A string, not a closure: `page.evaluate` sends a function's source to the
// page, and a closed-over `id` does not travel with it (it arrived as an
// undefined name and every row using this failed with the pane on screen).
const shown = (id) => `Boolean(document.getElementById(${JSON.stringify(id)})?.checkVisibility())`;

const PATHS = [
  // [task, [selectors pressed in order], end state (runs in the page), budget]
  ['Write a note', [dash('New note')], () => Boolean(document.activeElement?.closest('#entry-content, #capture'))],
  ['Search everything', ['#dash-find'], () => !document.getElementById('finder-overlay').classList.contains('hidden')],
  ['Ask a question of your notes', [dash('Ask your notes')], () => ['question', 'chat-input'].includes(document.activeElement?.id)],
  ['Set a reminder', [dash('Remind me')], () => ['reminder-magic', 'reminder-text'].includes(document.activeElement?.id)],
  // New meeting is a sheet (title, when, who); "Start and open recorder" makes the
  // meeting and opens the recorder writing into it, so recording is two presses.
  ['Record a meeting', [dash('New meeting'), '#meeting-new-record'], () => Boolean(document.getElementById('meeting-record')?.checkVisibility())],
  ['Learn how something works (the guide)', ['#status-more', '.action-menu:not(.hidden) [role^="menuitem"]:has(.ph-compass)'], () => Boolean(document.querySelector('[data-sheet="guide"]'))],
  ['Edit a note', ['#tab-btn-notes', '#tab-notes button[title="Edit this note"]'], () => Boolean(document.querySelector('#tab-notes .cm-editor, #tab-notes textarea:not([hidden])'))],
  ['See the graph', ['#tab-btn-graph'], shown('tab-graph')],
  ['See the timeline', ['#tab-btn-timeline'], shown('tab-timeline')],
  ['Create a document', ['#tab-btn-library', '#library-new-doc', '.library-create-picker [data-kind="document"]'], () => Boolean(document.querySelector('.cm-editor')?.offsetParent)],
  ['Create a board', ['#tab-btn-library', '#library-new-doc', '.library-create-picker [data-kind="board"]'], () => Boolean(document.getElementById('wb-topbar')?.offsetParent)],
  ['Create a mind map', ['#tab-btn-library', '#library-new-doc', '.library-create-picker [data-kind="mindmap"]'],
    // Create > Mind map opens an empty mind map board with its starter
    // templates row on screen (wbNewUntitledBoard("map")); it no longer asks
    // for a subject first, so the open map is the end of the clicking.
    shown('wb-map-templates')],
  // The end is the file dialog itself (the tab that holds the upload opens after it).
  ['Upload a file', ['#tab-btn-library', '#library-new-doc', '.library-create-picker [data-kind="file"]'], () => window.__filePicked === true],
  // Four: the bin, then a card, then Restore. A deleted note's toast offers
  // Undo in one; this row is the later, deliberate recovery, and the fourth
  // press is the one that reads the note before deciding, on purpose.
  ['Restore a note from the bin', ['#tab-btn-library', '#library-filters button[data-kind="archived"]', '#library-grid article', '#binned-restore'], () => /Restored/.test(document.querySelector('.toast:last-child, #toast')?.textContent || document.body.textContent), 4],
  ['Import notes from files', [...settings('data'), '[data-target=\'[data-fold-key="data-import"]\']'], shown('import-md')],
  ['Back up the notebook', [...settings('data'), '[data-target=\'[data-fold-key="data-backups"]\']'], shown('backup-now')],
  ['Connect a model', settings('models'), shown('settings-models')],
  ['See keyboard shortcuts', settings('shortcuts'), shown('settings-shortcuts')],
  ['Take the guided tour', [...settings('help'), '#tour-replay-buttons button'], () => Boolean(document.querySelector('.tour-card')?.checkVisibility())],
  // The page menu's "Widgets…" row (dashboard.js dashCustomiseItems); the old
  // `#dash-widgets-open` button is hidden and only that row presses it.
  ['Change the dashboard widgets', ['#dash-customise button', '.action-menu button:has-text("Widgets")'], () => Boolean(document.getElementById('dash-widgets-dialog')?.open)],
  ['Switch space or make one', ['#space-switcher-btn'], () => Boolean([...document.querySelectorAll('[role="menu"], .action-menu, .space-menu')].find((m) => m.offsetParent && /new space/i.test(m.textContent)))],
  ['Change the theme', ['#theme-btn'], () => document.documentElement.dataset.mode === 'dark' || localStorage.getItem('theme') === 'dark'],
];

// What a path needs in the notebook before its fresh load, made through the
// app's own API from the signed-in page so the sweep carries its own data.
const PREP = {
  // A binned note: made and deleted here, and restored by the path itself.
  'Restore a note from the bin': () => apiJson('/entries', { method: 'POST', body: JSON.stringify({ content: 'A note bound for the bin.' }) })
    .then((made) => apiJson(`/entries/${made.id}`, { method: 'DELETE' })),
};

// A fresh load of the dashboard on the one signed-in page: the tab is set to
// the dashboard first (the app reopens on the last tab), then the page is
// loaded again and waited on by condition, not a fixed pause. SWEEP_EAGER=1
// loads every lazy module again, as boot() does for the first load.
async function freshDashboard(page) {
  await page.evaluate(() => switchTab('dashboard')).catch(() => {});
  await page.goto(process.env.BASE + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => document.getElementById('tab-dashboard')?.checkVisibility() && !document.documentElement.classList.contains('shell-curtain')
    && document.getElementById('lock-overlay')?.classList.contains('hidden'), null, { timeout: 20000, polling: 100 });
  if (process.env.SWEEP_EAGER) await page.evaluate(() => Promise.all(Object.keys(LAZY_MODULES).map((k) => ensureModule(k)))).catch(() => {});
  await quiet(page);
}

// Resolves once the page has made no request for `idle` ms and none is in
// flight (a condition, where `networkidle` never settles on this app's
// long-lived streams: those are not counted, only fetch; capped at 2.5 s for a
// page that polls without rest). A press made
// while the first draw is still fetching is undone by it.
async function quiet(page, idle = 400, max = 2500) {
  await page.evaluate(({ idle, max }) => new Promise((resolve) => {
    const start = performance.now();
    let last = performance.now();
    let pending = 0;
    const realFetch = window.fetch;
    if (!window.__quietWrapped) {
      window.__quietWrapped = true;
      window.__quiet = { pending: 0, last: performance.now() };
      window.fetch = function (...args) {
        window.__quiet.pending++; window.__quiet.last = performance.now();
        return realFetch.apply(this, args).finally(() => { window.__quiet.pending--; window.__quiet.last = performance.now(); });
      };
    }
    const tick = () => {
      const q = window.__quiet;
      if ((q.pending === 0 && performance.now() - q.last >= idle) || performance.now() - start > max) return resolve();
      setTimeout(tick, 50);
    };
    tick();
  }), { idle, max });
}

// The end state, polled by evaluating it in the page every 200 ms for up to 8 s.
// Not `waitForFunction`: its in-page poll, started at once after the press, left
// the new mind map as a plain board (measured, five runs of five; see L-world-class-402).
async function reachedWithin(page, done, ms = 8000) {
  for (let t = 0; t <= ms; t += 200) {
    if (await page.evaluate(done).catch(() => false)) return true;
    await page.waitForTimeout(200);
  }
  return false;
}

(async () => {
  let fails = 0;
  const only = process.env.ONLY ? new RegExp(process.env.ONLY, 'i') : null;
  // One browser for the whole run: boot() pays about five seconds of fixed
  // waits, which twenty-one boots turned into most of a 189 s run.
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.addInitScript(() => {
    const open = HTMLInputElement.prototype.click;
    HTMLInputElement.prototype.click = function () { if (this.type === 'file') window.__filePicked = true; else open.call(this); };
  });
  for (const [task, steps, done, budget = 3] of PATHS) {
    if (only && !only.test(task)) continue;
    const began = Date.now();
    if (PREP[task]) await page.evaluate(PREP[task]);
    await freshDashboard(page);
    let clicks = 0; let stuck = '';
    for (const sel of steps) {
      const loc = page.locator(sel).filter({ visible: true }).first();
      try { await loc.waitFor({ state: 'visible', timeout: 8000 }); } catch { stuck = `nothing visible matches ${sel}`; break; }
      await loc.click({ timeout: 8000 }).catch((e) => { stuck = `could not press ${sel}: ${e.message.split('\n')[0]}`; });
      if (stuck) break;
      clicks++;
      //: Between presses only: a tab restores its last sub-tab a moment after the
      //: switch (lib.js openBoardsTab), so a press made at once can be undone.
      if (clicks < steps.length) await page.waitForTimeout(500);
    }
    const reached = stuck ? false : await reachedWithin(page, done);
    const ok = reached && clicks <= budget;
    if (!ok) fails++;
    console.log(`${ok ? 'PASS' : 'FAIL'} ${clicks}/${budget} ${task} ${((Date.now() - began) / 1000).toFixed(1)}s${stuck ? ' (' + stuck + ')' : reached ? '' : ' (end state not reached)'}`);
  }
  await browser.close();
  console.log(fails ? `\nFAIL: ${fails} path${fails === 1 ? '' : 's'}` : '\nPASS: every task within its budget');
  process.exitCode = fails ? 1 : 0;
})();
