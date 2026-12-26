// node shoot.js <now|blend> <dark|light> <width> screen...   pictures of the real app, to $SHOTS, webp to ../pics with SAVE=1.
// Data: seed-showcase.py on its own server (BASE). `blend` sets data-design="blend" before the page loads.
const { boot } = require('../../../scratchpad/ui-sweeps/lib.js');
const { execFileSync } = require('child_process');
const OUT = process.env.SHOTS || '/tmp';
const [design, theme, width, ...screens] = process.argv.slice(2);
const phone = Number(width) < 600;
process.env.THEME = theme;
const wait = (p, ms) => p.waitForTimeout(ms);
const tab = (n) => async (p) => { await p.evaluate((t) => { if (document.body.classList.contains("settings-open")) document.querySelector("#settings-close").click(); switchTab(t); }, n); await wait(p, 1200); };
const STEPS = {
  dash: tab('dashboard'), notes: tab('notes'), chat: tab('chat'), time: tab('timeline'), lib: tab('library'),
  graph: async (p) => { await tab('graph')(p); await wait(p, 2500); }, rem: tab('reminders'), set: async (p) => { await p.evaluate(() => document.querySelector('#settings-btn').click()); await wait(p, 2000); },
  look: async (p) => { await STEPS.set(p); await p.evaluate(() => document.querySelector('#settings-nav-appearance').click()); await wait(p, 1500); },
docs: async (p) => { await tab('library')(p); await p.evaluate(() => document.querySelector('#library-subtab-docs').click()); await wait(p, 1200); },
  doc: async (p) => { await STEPS.docs(p); await p.evaluate(() => [...document.querySelectorAll('.doc-list-title')].find((b) => /^Harbor/.test(b.textContent.trim())).click()); await wait(p, 2500); },
  skills: async (p) => { await tab('library')(p); await p.evaluate(() => document.querySelector('#library-subtab-skills').click()); await wait(p, 1200); },
  find: async (p) => { await tab('dashboard')(p); await p.evaluate(() => openPalette()); await wait(p, 900); await p.keyboard.type('harbor'); await wait(p, 1200); },
  shut: async (p) => { await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await wait(p, 400); },
  alerts: async (p) => { await STEPS.shut(p); await tab('dashboard')(p); await p.evaluate(() => document.querySelector('#notif-btn').click()); await wait(p, 1200); },
  ...Object.fromEntries(['capture', 'writing', 'ask', 'questions', 'goals', 'tasks', 'promises'].map((n) => [n, async (p) => { await STEPS.shut(p); await tab('notes')(p); await p.evaluate((n) => [...document.querySelectorAll('#notes-subtabs button')].find((b) => b.textContent.trim().toLowerCase().startsWith(n))?.click(), n); await wait(p, 1500); }])),
  boards: async (p) => { await STEPS.shut(p); await tab('library')(p); await p.evaluate(() => document.querySelector('#library-subtab-boards').click()); await wait(p, 1500); },
  images: async (p) => { await tab('library')(p); await p.evaluate(() => document.querySelector('#library-subtab-images').click()); await wait(p, 1500); },
  ...Object.fromEntries(['files', 'recordings', 'links', 'contacts', 'contents'].map((n) => [n, async (p) => { await STEPS.shut(p); await tab('library')(p); await p.evaluate((n) => document.querySelector(`#library-subtab-${n}`).click(), n); await wait(p, 1500); }])),
  board: async (p) => { await STEPS.boards(p); await p.evaluate(() => [...document.querySelectorAll('.library-board-card .card-open')].find((e) => /Harbor/.test(e.textContent)).click()); await wait(p, 3000); },
  map: async (p) => { await STEPS.boards(p); await p.evaluate(() => [...document.querySelectorAll('.library-board-card .card-open')].find((e) => /Portugal/.test(e.textContent)).click()); await wait(p, 3000); },
  person: async (p) => { await STEPS.contacts(p); await p.evaluate(() => [...document.querySelectorAll('.contacts-row-open')].find((e) => /Ines/.test(e.textContent)).click()); await wait(p, 1500); },
  code: async (p) => { await STEPS.docs(p); await p.evaluate(() => [...document.querySelectorAll('.doc-list-title')].find((b) => /bakers/.test(b.textContent)).click()); await wait(p, 3000); },
  meeting: async (p) => { await tab('notes')(p); await p.evaluate(() => [...document.querySelectorAll('#entry-list > li')].find((e) => /check-in/.test(e.textContent))?.querySelector('.entry-title').click()); await wait(p, 1500); },
  week: async (p) => { await tab('timeline')(p); await p.evaluate(() => document.querySelector('#timeline-view-calendar').click()); await wait(p, 2000); },
  room: async (p) => { await tab('notes')(p); await p.evaluate(() => blend.subject('Travel')); await wait(p, 2500); },
  roomopen: async (p) => { await tab('notes')(p); await p.evaluate(() => blend.subject('Travel')); await wait(p, 2500); await p.evaluate(() => document.querySelectorAll('.blend-room details').forEach((d, i) => { d.open = i < 3; })); await wait(p, 400); },
  named: async (p) => { await tab('notes')(p); await p.evaluate(() => openEntityPage(1)); await wait(p, 1800); },
  roomwork: async (p) => { await tab('notes')(p); await p.evaluate(() => blend.subject('Work')); await wait(p, 2500); },
  weekmonth: async (p) => { await STEPS.week(p); await p.evaluate(() => document.querySelectorAll(".timeline-cal-span button")[0].click()); await wait(p, 1500); },
  hours: async (p) => { await STEPS.week(p); await p.evaluate(() => [...document.querySelectorAll('.timeline-cal-span button')][1].click()); await wait(p, 1500); },
  more: async (p) => { await STEPS.shut(p); await tab('dashboard')(p); await p.evaluate(() => (innerWidth < 600 ? document.querySelector("#phone-more-btn") : [...document.querySelectorAll(".blend-foot button")].at(-1)).click()); await wait(p, 700); },
  newmenu: async (p) => { await STEPS.shut(p); await tab('dashboard')(p); await p.evaluate(() => document.querySelector('.blend-new').click()); await wait(p, 700); },
  notemenu: async (p) => { await STEPS.shut(p); await STEPS.note(p); await p.evaluate(() => document.querySelector('.blend-page-bar .menu-wrap > button').click()); await wait(p, 700); },
  bin: async (p) => { await STEPS.shut(p); await STEPS.note(p); await p.keyboard.press('Escape'); await p.evaluate(() => { document.querySelector('.blend-page-bar .menu-wrap > button').click(); }); await wait(p, 400); await p.evaluate(() => [...document.querySelectorAll('.action-menu:not(.hidden) .menu-item')].find((b) => /remind/i.test(b.textContent))?.click()); await wait(p, 900); },
  edit: async (p) => { await STEPS.shut(p); await STEPS.note(p); await p.evaluate(() => [...document.querySelectorAll('.blend-page-bar button')].find((b) => /edit/i.test(b.getAttribute('aria-label') || b.textContent))?.click()); await wait(p, 1500); },
  lock: async (p) => { await p.evaluate(() => (document.querySelector('#lock-btn') || {}).click?.()); await p.evaluate(() => fetch('/auth/logout', { method: 'POST' }).catch(() => 0)); await p.reload({ waitUntil: 'domcontentloaded' }); await wait(p, 2500); },
  sky: async (p) => { await tab('dashboard')(p); await p.evaluate(() => document.querySelector('.blend-views button:last-child')?.click()); await wait(p, 900); },
  note: async (p) => { await tab('notes')(p); await p.evaluate(() => { const r = [...document.querySelectorAll('#tab-notes .entry, #tab-notes [data-entry-id], #tab-notes [data-id]')].find((e) => /Harbor launch plan/.test(e.textContent)); r?.querySelector(".entry-title")?.click(); }); await wait(p, 1200); },
  answer: async (p) => { await tab('chat')(p); await p.evaluate(() => [...document.querySelectorAll('#conversation-list .conv-title')].find((e) => /Harbor launch/.test(e.textContent))?.click()); await wait(p, 1500); },
};
(async () => {
  const { page, browser } = await boot({ viewport: { width: Number(width), height: phone ? 844 : { 768: 1024, 834: 1112, 1920: 1080, 2560: 1440 }[width] || 768 }, scale: Number(process.env.SCALE || (process.env.SAVE ? 2 : 1)), ...(phone ? { hasTouch: true, isMobile: true } : {}), before: design });
  await page.evaluate((d) => { localStorage.setItem('design', d === 'blend' ? 'blend' : ''); }, design);
  if (design === 'blend') { await page.reload({ waitUntil: 'domcontentloaded' }); await wait(page, 4000); } else await wait(page, 2500);
  for (const s of screens) {
    await page.evaluate(() => document.querySelector('.sheet-overlay .sheet-close')?.click());
    await wait(page, 200);
    await STEPS[s](page);
    await page.mouse.move(2, 760).catch(() => {});
    await wait(page, 500);
    const f = `${OUT}/${s}-${design}-${theme}-${width}.png`;
    await page.screenshot({ path: f });
    const m = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth }));
    if (m.sw > m.iw) console.log(s, 'sideways', m);
    if (process.env.SAVE) execFileSync(__dirname + '/../../../.venv/bin/python', ['-c', `from PIL import Image;Image.open('${f}').convert('RGB').save('${__dirname}/../pics/${s}-${design}-${theme}-${width}.webp',quality=84,method=5)`]);
    console.log(f);
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
