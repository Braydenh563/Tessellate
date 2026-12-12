// The browser half of tests/test_extras_live_c.py: each scenario drives the real app and
// prints one JSON object of measurements. Env: BASE, SWEEPS (scratchpad/ui-sweeps), SCENARIO.
const { boot } = require(process.env.SWEEPS + '/lib.js');

const SCENARIOS = {
  //: L-world-class-939: Escape and Skip while the recovery key is being made.
  async recoveryHold(page) {
    let posted = 0;
    await page.route('**/auth/recovery-key', async (route) => {
      posted += 1;
      await new Promise((r) => setTimeout(r, 1500));
      await route.continue();
    });
    const open = () => page.evaluate(() => document.getElementById('recovery-key-dialog')?.open || false);
    await page.evaluate(() => { offerRecoveryKey('testpassword123'); });
    await page.waitForFunction(() => document.getElementById('recovery-key-dialog')?.open, null, { timeout: 15000 });
    await page.click('#recovery-key-make');
    await page.waitForTimeout(150);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(100);
    const afterEscape = await open();
    await page.evaluate(() => document.getElementById('recovery-key-skip').click());
    await page.evaluate(() => document.querySelector('#recovery-key-dialog [data-close-dialog]').click());
    const afterSkip = await open();
    await page.waitForTimeout(2200);
    const shown = await page.evaluate(() => ({
      open: document.getElementById('recovery-key-dialog').open,
      key: document.getElementById('recovery-key-value').textContent.length,
      toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent.trim()),
    }));
    // A plain close works again once the request has settled.
    await page.evaluate(() => document.getElementById('recovery-key-done').click());
    const closedAfter = !(await open());
    return { posted, afterEscape, afterSkip, shown, closedAfter };
  },
  //: L-world-class-940: a voice take with enhancement on (the default) and no Voice notes add-on.
  async oneTakeOneRow(page) {
    const before = (await page.evaluate(() => apiJson('/recordings'))).recordings.length;
    await page.evaluate(() => openMeetingRecorder());
    await page.waitForFunction(() => !document.getElementById('meeting-overlay')?.classList.contains('hidden'), null, { timeout: 15000 });
    await page.fill('#meeting-title', 'Lane take');
    await page.click('#meeting-record');
    await page.waitForTimeout(2500);
    await page.click('#meeting-record');
    await page.waitForFunction(() => ['saved', 'review'].includes(document.getElementById('meeting-card').dataset.state), null, { timeout: 30000 });
    await page.waitForTimeout(800);
    const list = (await page.evaluate(() => apiJson('/recordings'))).recordings;
    return { before, after: list.length, state: await page.evaluate(() => document.getElementById('meeting-card').dataset.state), titles: list.map((r) => r.title) };
  },
  //: L-world-class-941: first-run answers are bookkeeping, never a settings change with an Undo.
  async flagsQuiet(page) {
    await page.evaluate(() => apiJson('/preferences'));
    await page.evaluate(() => apiJson('/update/choice', { method: 'POST', body: JSON.stringify({ check: false }) }));
    await page.evaluate(() => apiJson('/preferences', { method: 'PUT', body: JSON.stringify({ semantic_auto_install: false }) }));
    await page.waitForTimeout(1500);
    return page.evaluate(() => ({
      toasts: [...document.querySelectorAll('.toast')].map((t) => t.textContent.trim()),
      history: (prefs.json('settingsHistory', []) || []).map((c) => c.label),
    }));
  },
  //: L-world-class-945: geometry read inside the tour's key and scroll handlers (a forced layout per press).
  async tourKeys(page) {
    await page.evaluate(() => openTour('basics'));
    const settle = () => page.waitForFunction(
      () => openTour.inspect().run && document.getElementById('tour-card').getAttribute('aria-busy') !== 'true',
      null, { timeout: 10000 });
    await settle();
    await page.waitForTimeout(300);
    const presses = [];
    for (const key of ['ArrowRight', 'ArrowRight', 'ArrowLeft', 'ArrowRight', 'scroll']) {
      presses.push(await page.evaluate((key) => {
        const proto = Element.prototype;
        const real = proto.getBoundingClientRect;
        const top = Object.getOwnPropertyDescriptor(proto, 'scrollTop');
        let reads = 0;
        proto.getBoundingClientRect = function () { reads += 1; return real.call(this); };
        Object.defineProperty(proto, 'scrollTop', { configurable: true, get() { reads += 1; return top.get.call(this); }, set(v) { top.set.call(this, v); } });
        const was = openTour.inspect().run.index;
        const t0 = performance.now();
        try {
          if (key === 'scroll') window.dispatchEvent(new Event('scroll'));
          else document.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
        } finally {
          proto.getBoundingClientRect = real;
          Object.defineProperty(proto, 'scrollTop', top);
        }
        return { key, reads, ms: Math.round(performance.now() - t0), was, now: openTour.inspect().run.index };
      }, key));
      await settle();
      await page.waitForTimeout(250);
    }
    const end = await page.evaluate(() => ({ index: openTour.inspect().run.index, busy: document.getElementById('tour-card').getAttribute('aria-busy') }));
    await page.evaluate(() => document.getElementById('tour-close').click());
    return { presses, end };
  },
  //: L-world-class-944: the tour left the person on its last step's tab and Notes section.
  async tourReturns(page) {
    const where = () => page.evaluate(() => ({
      tab: document.querySelector('#tab-bar [role="tab"].active')?.dataset?.tab,
      section: activeNotesSection(),
    }));
    const walk = async (section, start, presses, close) => {
      await page.evaluate(async ([tab, sub]) => {
        await switchTab(tab);
        if (sub) showNotesSection(sub);
      }, start);
      await page.waitForTimeout(600);
      const before = await where();
      await page.evaluate((id) => openTour(id), section);
      const settle = () => page.waitForFunction(
        () => !openTour.inspect().run || document.getElementById('tour-card').getAttribute('aria-busy') !== 'true',
        null, { timeout: 10000 });
      await settle();
      for (let i = 0; i < presses; i += 1) {
        await page.keyboard.press('ArrowRight');
        await page.waitForTimeout(80);
        await settle();
      }
      const during = await where();
      if (close === 'escape') await page.keyboard.press('Escape');
      else await page.evaluate(() => document.getElementById('tour-close').click());
      await page.waitForTimeout(900);
      return { before, during, after: await where() };
    };
    return {
      basics: await walk('basics', ['dashboard', null], 9, 'escape'),
      notes: await walk('notes', ['notes', 'questions'], 4, 'close'),
    };
  },
};

(async () => {
  const fakeMic = ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required'];
  const { browser, ctx, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', args: fakeMic });
  await ctx.grantPermissions(['microphone']);
  await page.waitForTimeout(1500);
  let out;
  try {
    out = await SCENARIOS[process.env.SCENARIO](page);
  } catch (error) {
    out = { error: String(error && error.stack || error).slice(0, 1500) };
  }
  console.log(JSON.stringify(out));
  await browser.close();
})();
