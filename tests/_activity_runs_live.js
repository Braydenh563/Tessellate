// The measure behind tests/test_activity_runs_860.py: the Agent runs tab's per-run kebab, facts block, filter and Clear failed,
// driven on three runs (a background job that finished, one that failed with a reason, a skill still running). Prints one JSON object.
// Env: BASE (the server), SWEEPS (scratchpad/ui-sweeps).
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  const res = await page.evaluate(async () => {
    const wait = (ms) => new Promise((r) => setTimeout(r, ms));
    const rows = () => [...document.querySelectorAll('#agent-monitor-runs .agent-run-row')]; // newest first
    const shown = () => rows().map((x) => !x.classList.contains('hidden'));
    const filter = async (value) => { const pick = document.getElementById('agent-runs-filter'); pick.value = value; pick.dispatchEvent(new Event('change', { bubbles: true })); await wait(80); return shown(); };
    const menuOf = async (row) => {
      row.querySelector('.kebab-opener').click(); await wait(250);
      return [...document.querySelectorAll('.action-menu:not(.hidden) .menu-item')];
    };
    const out = {};
    const a = addAgentRun({ kind: 'job', name: 'Warming up the filing model', icon: 'ph:gear' });
    const b = addAgentRun({ kind: 'job', name: 'Describing sketch', icon: 'ph:gear' });
    const c = addAgentRun({ kind: 'skill', name: 'Summarise my week', icon: 'ph:lightning', steps: ['Read', 'Write'], stop: () => { window.__stopped = true; } });
    endAgentRun(a, { state: 'done' });
    endAgentRun(b, { state: 'failed', detail: 'the vision model was not loaded' });
    openActivity('runs'); await wait(1200);
    const list = rows();
    out.rows = list.length;
    out.kebabs = list.map((x) => Boolean(x.querySelector('.agent-run-kebab .kebab-opener')));
    out.facts = list.map((x) => x.querySelector('.agent-run-facts')?.textContent || '');
    list[2].querySelector('summary').click();
    out.opensWithoutSteps = list[2].open;
    const running = await menuOf(list[0]);
    out.runningMenu = running.map((x) => x.textContent.trim());
    out.removeDisabledWhileRunning = running.find((x) => /Remove/.test(x.textContent)).getAttribute('aria-disabled');
    const kebab = list[0].querySelector('.kebab-opener').getBoundingClientRect();
    out.kebabClearsState = kebab.left >= list[0].querySelector('.agent-run-state').getBoundingClientRect().right;
    running.find((x) => /Stop/.test(x.textContent)).click(); await wait(150);
    out.stopCalled = window.__stopped === true;
    out.filterFailed = await filter('failed');
    out.filterRunning = await filter('running');
    out.filterFinished = await filter('finished');
    await filter('all');
    out.clearFailedShown = !document.getElementById('agent-runs-clear-failed').classList.contains('hidden');
    endAgentRun(c, { state: 'done' }); await wait(100);
    document.getElementById('agent-monitor-clear').click();
    out.afterClearFinished = agentRuns.map((x) => x.name);
    document.getElementById('agent-runs-clear-failed').click();
    out.afterClearFailed = agentRuns.map((x) => x.name);
    const d = addAgentRun({ kind: 'job', name: 'One more', icon: 'ph:gear' }); endAgentRun(d, { state: 'done' }); await wait(100);
    const done = await menuOf(rows()[0]);
    out.doneMenu = done.map((x) => x.textContent.trim());
    done.find((x) => /Remove/.test(x.textContent)).click(); await wait(200);
    out.afterRemove = agentRuns.length;
    const e = addAgentRun({ kind: 'plan', name: 'Kept across a reload', icon: 'ph:compass', steps: ['Find the notes'] });
    e.steps[0].state = 'done'; endAgentRun(e, { state: 'done' }); await wait(400);
    return out;
  });
  // L-chat-1113: the ended run comes back after a reload, with its step; the removed ones do not.
  await page.reload({ waitUntil: 'domcontentloaded' }); await page.waitForTimeout(1500);
  if (await page.locator('#lock-password').isVisible().catch(() => false)) {
    await page.fill('#lock-password', 'testpassword123'); await page.click('#lock-submit'); await page.waitForTimeout(2500);
  }
  res.afterReload = await page.evaluate(async () => {
    openActivity('runs'); await new Promise((r) => setTimeout(r, 1200));
    return agentRuns.map((x) => `${x.name}|${x.state}|${x.steps.map((s) => s.summary.textContent).join(';')}`);
  });
  console.log(JSON.stringify(res)); await browser.close();
})();
