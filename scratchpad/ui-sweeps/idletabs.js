// Idle cost per main tab: main-thread task ms per minute and JS heap after SECONDS (default 600) left alone.
// One browser per tab, all at once, so ten minutes covers all seven. With SERVER_PID the server's CPU and
// thread wake-ups over the same window are printed too (every tab open together).
//   BASE=http://127.0.0.1:8781 SERVER_PID=123 node scratchpad/ui-sweeps/idletabs.js [seconds]
const fs = require('fs');
const { boot } = require('./lib.js');
const WINDOW = Number(process.argv[2] || 600);
const SETTLE = 30;
const TABS = (process.env.TABS || 'dashboard,notes,chat,library,timeline,graph,reminders').split(',');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const server = () => {
  const pid = process.env.SERVER_PID;
  if (!pid) return null;
  let cpu = 0, wakes = 0;
  for (const t of fs.readdirSync(`/proc/${pid}/task`)) {
    const f = fs.readFileSync(`/proc/${pid}/task/${t}/stat`, 'utf8').split(') ')[1].split(' ');
    cpu += (Number(f[11]) + Number(f[12])) / 100;
    wakes += Number((fs.readFileSync(`/proc/${pid}/task/${t}/status`, 'utf8').match(/^voluntary_ctxt_switches:\s+(\d+)/m) || [0, 0])[1]);
  }
  return { cpu, wakes };
};
(async () => {
  const pages = [];
  for (const tab of TABS) {
    const { page, browser } = await boot();
    await page.click(`[data-tab="${tab}"]`);
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Performance.enable');
    const read = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((m) => [m.name, m.value]));
    pages.push({ tab, browser, read, requests: 0, page });
  }
  await sleep(SETTLE * 1000);
  for (const p of pages) { p.before = await p.read(); p.page.on('request', (r) => { p.requests += 1; (p.paths ||= new Set()).add(new URL(r.url()).pathname); }); }
  const s0 = server();
  await sleep(WINDOW * 1000);
  const s1 = server();
  for (const p of pages) {
    const after = await p.read();
    const per = (n) => (((after[n] - p.before[n]) * 1000) / (WINDOW / 60)).toFixed(0);
    console.log(`${p.tab}: task ${per('TaskDuration')} ms/min, script ${per('ScriptDuration')}, style+layout ${(Number(per('RecalcStyleDuration')) + Number(per('LayoutDuration')))}, heap ${(after.JSHeapUsedSize / 1048576).toFixed(1)} MB, nodes ${after.Nodes}, requests ${p.requests} ${[...(p.paths || [])].join(' ')}`);
    await p.browser.close();
  }
  if (s0) console.log(`server: ${(((s1.cpu - s0.cpu) * 1000) / (WINDOW / 60)).toFixed(0)} ms CPU/min, ${((s1.wakes - s0.wakes) / (WINDOW / 60)).toFixed(0)} wake-ups/min`);
})();
