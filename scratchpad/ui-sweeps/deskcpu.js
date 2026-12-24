// L744: the desk companion's CPU budget, measured headless (owner 2026-11-29:
// "measure it yourself"). The desk page at its rest window (112x152), idle 60 s
// then a pointer moving over the figure 60 s; CPU is the browser's whole process
// tree (utime+stime from /proc), as a percent of one core over each window.
// Budget: idle < 1%, moving < 3% over a blank page's floor (L744 met 2026-12-07: a flat lid over the figure, desk-companion-lazy.css). Exits 1 when either is over, so the gate's
// --sweeps step fails on a regression.
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/deskcpu.js [seconds]
// Headless Chromium rasters in software, so these figures are an upper bound on
// a GPU-composited desktop window.
const fs = require('fs');
const { chromium } = require('playwright');
const BASE = process.env.BASE || 'http://127.0.0.1:8781';
const PW = 'testpassword123';
const WINDOW = Number(process.argv[2] || 60);
const BUDGET = { idle: 1, moving: 3 };
//: What the pointer alone costs on a blank page, on the machine the budgets were set on. A slower one reads everything
//: higher (main, 2026-12-24: floor 5.3 and moving 3.1, the same code 3.4 and 1.5 an hour before), so its figures are
//: brought back to this one before they meet the budget; a faster one is left as it reads.
const FLOOR = 4;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const TICK = 100; // CLK_TCK

// Every live process under this node process (the browser and its children).
const tree = () => {
  const kids = {};
  for (const d of fs.readdirSync('/proc')) {
    if (!/^\d+$/.test(d)) continue;
    try {
      const f = fs.readFileSync(`/proc/${d}/stat`, 'utf8');
      const rest = f.slice(f.lastIndexOf(')') + 2).split(' ');
      (kids[rest[1]] ||= []).push({ pid: d, cpu: (Number(rest[11]) + Number(rest[12])) / TICK });
    } catch { /* gone */ }
  }
  let total = 0;
  const walk = (pid) => { for (const k of kids[pid] || []) { total += k.cpu; walk(k.pid); } };
  walk(String(process.pid));
  return total;
};

const measure = async (seconds, during) => {
  const c0 = tree(); const t0 = Date.now();
  await during(seconds * 1000);
  return (100 * (tree() - c0)) / ((Date.now() - t0) / 1000);
};

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 112, height: 152 } });
  await ctx.request.post(BASE + '/auth/setup', { data: { password: PW } }).catch(() => {});
  const token = (await (await ctx.request.post(BASE + '/auth/unlock', { data: { password: PW } })).json()).token;
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(BASE + '/desktop-companion.html', { waitUntil: 'domcontentloaded' });
  await page.evaluate((t) => localStorage.setItem('token', t), token);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await sleep(10000); // boot is not idle: let the first frames and polls land
  const idle = await measure(WINDOW, (ms) => sleep(ms));
  const circle = async (ms) => {
    const end = Date.now() + ms; let i = 0;
    while (Date.now() < end) {
      const a = (i++ / 30) * Math.PI;
      await page.mouse.move(56 + 30 * Math.cos(a), 76 + 40 * Math.sin(a));
      await sleep(16);
    }
  };
  const page_moving = await measure(WINDOW, circle);
  // The owner, 2026-11-29: moving is the page's CPU less a blank page's under the same pointer (the input itself, about 4%).
  await page.goto('about:blank');
  await sleep(2000);
  const floor = await measure(WINDOW, circle);
  const slower = Math.max(1, floor / FLOOR);
  const moving = Math.max(0, page_moving - floor) / slower;
  // No expected failures. Moving was one (L744) until 2026-12-07: a flat lid over the figure stops the pointer
  // hit-testing its SVG parts on every move (3.2 and 3.76 before, 1.63 to 2.13 after, 30 s windows, local).
  const XFAIL = {};
  const over = { idle: idle / slower >= BUDGET.idle, moving: moving >= BUDGET.moving };
  const xpass = Object.keys(XFAIL).filter((k) => !over[k]);
  const ok = Object.keys(over).every((k) => (k in XFAIL ? over[k] : !over[k]));
  console.log(JSON.stringify({ idle: +(idle / slower).toFixed(2), slower: +slower.toFixed(2), moving: +moving.toFixed(2), page_moving: +page_moving.toFixed(2), floor: +floor.toFixed(2), budget: BUDGET, seconds: WINDOW, xfail: XFAIL, xpass, errors, ok }));
  await browser.close();
  process.exit(ok && !errors.length ? 0 : 1);
})();
