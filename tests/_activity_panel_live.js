// The measure behind tests/test_activity_panel_1222.py: the Activity panel's one height, its tabs, its rows and
// what stays still under the pointer, on made-up runs (the two GETs are answered here, so every state can be had).
// Prints one JSON object. Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps); WIDTH, HEIGHT, TEXT (a root font share).
const { boot } = require(process.env.SWEEPS + '/lib.js');
const now = Math.floor(Date.now() / 1000);
const note = (id, name) => [{ kind: 'note', id, name }];
const run = (n, more) => ({ run_id: `r${n}`, kind: 'file-entry', label: 'Filing a note', title: 'Filing a note', origin: 'the app started it', why: '', yours: false,
  outcome: 'completed', result: 'Filed in Errands, by meaning', started: now - n * 60, finished: now - n * 60 + 2, duration_ms: 2400, count: 1, about: note(n, `Note ${n}`), fold: '', retry: '', ...more });
const upkeep = (n) => run(n, { kind: 'embed-entry', title: 'Making a note searchable', result: '', fold: 'Kept search up to date' });
const job = (n, more) => ({ id: `run:j${n}`, run_id: `j${n}`, kind: 'file-entry', label: 'Filing a note', title: 'Filing a note', detail: '', progress: null, started: now - 5, queued: false, stoppable: true,
  about: note(200 + n, `Live ${n}`), yours: false, lines: [], fold: '', retry: '', ...more });
const state = { jobs: [], finished: [], runs: [] };
state.runs = [
  run(1, { kind: 'generation', title: 'Answering "what is a mouse"', origin: 'you started it', why: 'you asked for it', yours: true, result: '', about: [{ kind: 'chat', id: 3, name: 'what is a mouse' }] }),
  upkeep(2), run(3, { outcome: 'failed', result: 'the filing model did not answer within its time and the note was left where it was', retry: '/entries/3/reevaluate' }),
  upkeep(4), upkeep(5), run(6, { about: [{ kind: 'note', id: null, name: 'A private note' }], result: '' }), upkeep(7),
  ...Array.from({ length: 80 }, (_, i) => run(1500 + i * 20)),
];
(async () => {
  const width = Number(process.env.WIDTH || 1440), height = Number(process.env.HEIGHT || 900);
  const { browser, page } = await boot({ viewport: { width, height }, serviceWorkers: 'block' });
  await page.route('**/activity', (route) => route.fulfill({ json: { jobs: state.jobs, finished: state.finished, model: { model: 'a-model', loaded: true }, now: Date.now() / 1000 } }));
  await page.route('**/activity/history', (route) => route.fulfill({ json: { runs: state.runs } }));
  if (process.env.TEXT) await page.evaluate((share) => { document.documentElement.style.fontSize = `${share}%`; }, process.env.TEXT);
  const out = { heights: {}, heads: {} };
  const wait = (ms) => page.waitForTimeout(ms);
  const mark = async (name) => {
    const box = await page.evaluate(() => {
      const top = (id) => Math.round(document.getElementById(id).getBoundingClientRect().top);
      const panel = document.getElementById('agent-monitor').getBoundingClientRect();
      return [Math.round(panel.height), `${Math.round(panel.top)},${top('activity-tabs')}`];
    });
    [out.heights[name], out.heads[name]] = box;
  };
  const tab = async (name) => { await page.click(`#activity-tab-${name}`); await wait(350); };
  await page.evaluate(() => openActivity('running')); await wait(1500);
  // The agent runs a measure before this one left on the server.
  await page.evaluate(() => document.getElementById('agent-monitor-clear').click()); await wait(300);
  await mark('open, nothing running');
  out.emptySays = await page.locator('#activity-empty').innerText();
  out.zeroBadges = await page.evaluate(() => ['running', 'runs'].map((n) => document.getElementById(`activity-count-${n}`).getBoundingClientRect().width));
  state.jobs = [job(1), job(2, { progress: 0.4 }), job(3, { queued: true })]; await wait(2300);
  await mark('three jobs running');
  out.running = await page.evaluate(() => [...document.querySelectorAll('#activity-list .activity-row')].map((x) => [x.querySelector('.activity-facts').textContent, x.querySelector('.activity-acts').textContent, Boolean(x.querySelector('progress'))]));
  // The pointer on the second row: a run above it ends and two arrive; the row under the pointer does not move.
  await page.locator('#activity-list .activity-row').nth(1).hover({ position: { x: 60, y: 10 } });
  const under = () => page.evaluate(() => { const li = document.querySelector('[data-run-id="j2"]'); return [Math.round(li.getBoundingClientRect().top), li.querySelector('.activity-name').textContent, document.querySelectorAll('#activity-list li').length]; });
  const before = await under();
  state.finished = [{ ...run(0, { run_id: 'j1', about: note(201, 'Live 1') }), id: 'run:j1', lines: [], stoppable: false, queued: false }];
  state.jobs = [job(8), job(9), job(2, { progress: 0.6 }), job(3, { queued: true })]; await wait(2300);
  out.underPointer = [before, await under()];
  out.endedInPlace = await page.evaluate(() => document.querySelector('[data-run-id="j1"] .activity-facts').textContent);
  await mark('a run ended, two arrived');
  await page.mouse.move(width - 5, 5); await wait(300);
  out.afterLeaving = await page.evaluate(() => [...document.querySelectorAll('#activity-running-scroll li')].map((x) => x.dataset.runId));
  await tab('history'); await mark('history');
  out.tabsInside = await page.evaluate(() => {
    const strip = document.getElementById('activity-tabs').getBoundingClientRect();
    return [...document.querySelectorAll('#activity-tabs > button')].every((b) => { const r = b.getBoundingClientRect(); return r.left >= strip.left - 1 && r.right <= strip.right + 1 && b.scrollWidth <= b.clientWidth + 1; });
  });
  out.scrolls = await page.evaluate(() => [...document.querySelectorAll('#agent-monitor, #agent-monitor *')].filter((x) => x.clientHeight && x.scrollHeight > x.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(x).overflowY)).map((x) => x.id));
  const rows = () => page.evaluate(() => [...document.querySelectorAll('#activity-history-list .activity-row')].map((x) => ({
    name: x.querySelector('.activity-name').textContent, facts: x.querySelector('.activity-facts').textContent, height: Math.round(x.getBoundingClientRect().height), acts: [...x.querySelectorAll('.activity-acts button')].map((b) => b.getAttribute('aria-label') || b.textContent) })));
  const all = await rows();
  out.rows = all.slice(0, 5); out.shownAtFirst = all.length;
  out.days = await page.evaluate(() => [...document.querySelectorAll('#activity-history-list .activity-day')].map((x) => x.textContent));
  await page.locator('#activity-history-list summary').first().click(); await wait(100);
  out.openedSays = await page.locator('#activity-history-list .activity-body').first().innerText();
  await mark('a row opened');
  await page.click('#activity-history-more'); await wait(200);
  out.shownAfterMore = (await rows()).length; await mark('earlier runs loaded');
  const filter = async (value) => { await page.selectOption('#activity-history-filter', value); await wait(150); return (await rows()).map((r) => r.name).slice(0, 2); };
  out.yours = await filter('yours'); await mark('filtered to one row');
  out.failed = await filter('failed'); out.app = await filter('app');
  await tab('runs'); await mark('agent, nothing yet');
  await page.evaluate(() => { for (let i = 1; i <= 9; i++) endAgentRun(addAgentRun({ kind: 'skill', name: `Skill ${i}`, icon: 'ph:lightning', steps: ['Read'] }), { state: 'done' }); });
  await wait(300); await mark('agent, nine runs');
  out.agentOrder = await page.evaluate(() => [...document.querySelectorAll('#agent-monitor-runs > *')].slice(0, 3).map((x) => x.querySelector('.agent-run-name')?.textContent || x.textContent));
  await page.evaluate(() => setAgentMonitorLogVisible(true)); await wait(100); await mark('the log');
  await page.evaluate(() => setAgentMonitorLogVisible(false));
  await tab('running'); await mark('back on running');
  out.inWindow = await page.evaluate(() => { const r = document.getElementById('agent-monitor').getBoundingClientRect(); return r.top >= 0 && r.left >= 0 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1; });
  // The keyboard inside an open row keeps its place over a poll, and a job that vanished with no record is not called done.
  state.finished = [run(50, { run_id: 'j50', id: 'run:j50', outcome: 'failed', result: 'no room', lines: [] })]; state.jobs = [job(60), job(61, { queued: true })];
  await page.evaluate(() => ActivityKit.refresh()); await page.mouse.move(width - 5, 5); await wait(2300);
  await page.locator('[data-run-id="j50"] summary').click(); await page.mouse.move(width - 5, 5);
  await page.locator('[data-run-id="j50"] .activity-body button').focus(); await page.keyboard.press('Shift+Tab'); await page.keyboard.press('Tab');
  const focused = () => page.evaluate(() => document.activeElement.textContent.trim());
  const at = await focused(); state.jobs = []; await wait(2300);
  out.keepsFocus = [at, await focused()];
  out.vanished = await page.evaluate(() => ['j60', 'j61'].map((id) => { const li = document.querySelector(`[data-run-id="${id}"]`); return [li.querySelector('.activity-facts').textContent.split(' · ')[1], li.querySelector('.activity-acts').textContent]; }));
  await page.evaluate(() => document.activeElement.blur());
  // Opening what a run worked on.
  await tab('history'); await page.selectOption('#activity-history-filter', 'app');
  await page.evaluate(() => { window.flashEntry = (id) => { window.__opened = id; }; });
  await page.locator('#activity-history-list [data-about="note"]').first().click(); await wait(150);
  out.opened = await page.evaluate(() => window.__opened);
  console.log(JSON.stringify(out)); await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
