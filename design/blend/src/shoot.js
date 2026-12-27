// node shoot.js <now|blend> <dark|light> <width> screen...   pictures of the real app, to $SHOTS, webp to ../pics with SAVE=1.
// Data: seed-showcase.py on its own server (BASE). `blend` sets data-design="blend" before the page loads.
const { boot } = require('../../../scratchpad/ui-sweeps/lib.js');
const { execFileSync } = require('child_process');
const OUT = process.env.SHOTS || '/tmp';
const [design, theme, size, ...screens] = process.argv.slice(2);
const [width, tall] = size.split('x'); // 1366, or 844x390 for a phone held sideways
const phone = Number(width) < 600;
process.env.THEME = theme;
//: A real press, so a control that takes the focus shows its ring only when a person would see it; a hidden one is clicked.
const press = async (p, find) => {
  const e = (await p.evaluateHandle(find)).asElement();
  if (!e) return;
  await e.scrollIntoViewIfNeeded({ timeout: 800 }).catch(() => 0);
  await (phone ? e.tap({ timeout: 1500 }) : e.click({ timeout: 1500 })).catch(() => e.evaluate((x) => x.click()));
};
const wait = (p, ms) => p.waitForTimeout(ms);
const tab = (n) => async (p) => { await p.evaluate((t) => { if (document.body.classList.contains("settings-open")) document.querySelector("#settings-close").click(); switchTab(t); }, n); await wait(p, 1200); };
const STEPS = {
  dash: tab('dashboard'), notes: tab('notes'), chat: tab('chat'), time: tab('timeline'), lib: tab('library'),
  graph: async (p) => { await tab('graph')(p); await wait(p, 2500); }, rem: tab('reminders'), set: async (p) => { await press(p, () => document.querySelector('#settings-btn')); await wait(p, 2000); },
  look: async (p) => { await STEPS.set(p); await press(p, () => document.querySelector('#settings-nav-appearance')); await wait(p, 1500); },
docs: async (p) => { await tab('library')(p); await press(p, () => document.querySelector('#library-subtab-docs')); await wait(p, 1200); },
  doc: async (p) => { await STEPS.docs(p); await press(p, () => [...document.querySelectorAll('.doc-list-title')].find((b) => /^Harbor/.test(b.textContent.trim()))); await wait(p, 2500); },
  skills: async (p) => { await tab('library')(p); await press(p, () => document.querySelector('#library-subtab-skills')); await wait(p, 1200); },
  find: async (p) => { await tab('dashboard')(p); await p.evaluate(() => openPalette()); await wait(p, 900); await p.keyboard.type('harbor'); await wait(p, 1200); },
  shut: async (p) => { await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await wait(p, 400); },
  alerts: async (p) => { await STEPS.shut(p); await tab('dashboard')(p); await press(p, () => document.querySelector('#notif-btn')); await wait(p, 1200); },
  ...Object.fromEntries(['capture', 'writing', 'ask', 'questions', 'goals', 'tasks', 'promises'].map((n) => [n, async (p) => { await STEPS.shut(p); await tab('notes')(p); await p.evaluate((n) => [...document.querySelectorAll('#notes-subtabs button')].find((b) => b.textContent.trim().toLowerCase().startsWith(n))?.click(), n); await wait(p, 1500); }])),
  boards: async (p) => { await STEPS.shut(p); await tab('library')(p); await press(p, () => document.querySelector('#library-subtab-boards')); await wait(p, 1500); },
  images: async (p) => { await tab('library')(p); await press(p, () => document.querySelector('#library-subtab-images')); await wait(p, 1500); },
  ...Object.fromEntries(['files', 'recordings', 'links', 'contacts', 'contents'].map((n) => [n, async (p) => { await STEPS.shut(p); await tab('library')(p); await p.evaluate((n) => document.querySelector(`#library-subtab-${n}`).click(), n); await wait(p, 1500); }])),
  board: async (p) => { await STEPS.boards(p); await press(p, () => [...document.querySelectorAll('.library-board-card .card-open')].find((e) => /Harbor/.test(e.textContent))); await wait(p, 3000); },
  map: async (p) => { await STEPS.boards(p); await press(p, () => [...document.querySelectorAll('.library-board-card .card-open')].find((e) => /Portugal/.test(e.textContent))); await wait(p, 3000); },
  person: async (p) => { await STEPS.contacts(p); await press(p, () => [...document.querySelectorAll('.contacts-row-open')].find((e) => /Ines/.test(e.textContent))); await wait(p, 1500); },
  code: async (p) => { await STEPS.docs(p); await press(p, () => [...document.querySelectorAll('.doc-list-title')].find((b) => /bakers/.test(b.textContent))); await wait(p, 3000); },
  meeting: async (p) => { await tab('notes')(p); await press(p, () => [...document.querySelectorAll('#entry-list > li')].find((e) => /check-in/.test(e.textContent))?.querySelector('.entry-title')); await wait(p, 1500); },
  week: async (p) => { await tab('timeline')(p); await press(p, () => document.querySelector('#timeline-view-calendar')); await wait(p, 2000); },
  room: async (p) => { await tab('notes')(p); await p.evaluate(() => blend.subject('Travel')); await wait(p, 2500); },
  roomopen: async (p) => { await tab('notes')(p); await p.evaluate(() => blend.subject('Travel')); await wait(p, 2500); await p.evaluate(() => document.querySelectorAll('.blend-room details').forEach((d, i) => { d.open = i < 3; })); await wait(p, 400); },
  named: async (p) => { await tab('notes')(p); await p.evaluate(() => openEntityPage(1)); await wait(p, 1800); },
  roomwork: async (p) => { await tab('notes')(p); await p.evaluate(() => blend.subject('Work')); await wait(p, 2500); },
  weekmonth: async (p) => { await STEPS.week(p); await press(p, () => document.querySelectorAll(".timeline-cal-span button")[0]); await wait(p, 1500); },
  hours: async (p) => { await STEPS.week(p); await press(p, () => [...document.querySelectorAll('.timeline-cal-span button')][1]); await wait(p, 1500); },
  more: async (p) => { await STEPS.shut(p); await tab('dashboard')(p); await press(p, () => (innerWidth < 600 ? document.querySelector("#phone-more-btn") : [...document.querySelectorAll(".blend-foot button")].at(-1))); await wait(p, 700); },
  newmenu: async (p) => { await STEPS.shut(p); await tab('dashboard')(p); await press(p, () => document.querySelector('.blend-new')); await wait(p, 700); },
  notemenu: async (p) => { await STEPS.shut(p); await STEPS.note(p); await press(p, () => document.querySelector('.blend-page-bar .menu-wrap > button')); await wait(p, 700); },
  bin: async (p) => { await STEPS.shut(p); await STEPS.note(p); await p.keyboard.press('Escape'); await p.evaluate(() => { document.querySelector('.blend-page-bar .menu-wrap > button').click(); }); await wait(p, 400); await press(p, () => [...document.querySelectorAll('.action-menu:not(.hidden) .menu-item')].find((b) => /remind/i.test(b.textContent))); await wait(p, 900); },
  edit: async (p) => { await STEPS.shut(p); await STEPS.note(p); await press(p, () => [...document.querySelectorAll('.blend-page-bar button')].find((b) => /edit/i.test(b.getAttribute('aria-label') || b.textContent))); await wait(p, 1500); },
  lock: async (p) => { await p.evaluate(() => (document.querySelector('#lock-btn') || {}).click?.()); await p.evaluate(() => fetch('/auth/logout', { method: 'POST' }).catch(() => 0)); await p.reload({ waitUntil: 'domcontentloaded' }); await wait(p, 2500); },
  sky: async (p) => { await tab('dashboard')(p); await press(p, () => document.querySelector('.blend-views button:last-child')); await wait(p, 900); },
  note: async (p) => { await tab('notes')(p); await press(p, () => [...document.querySelectorAll('#entry-list > li')].find((e) => /Harbor launch plan/.test(e.textContent))?.querySelector('.entry-title')); await wait(p, 1200); },
  answer: async (p) => { await tab('chat')(p); await press(p, () => [...document.querySelectorAll('#conversation-list .conv-title')].find((e) => /Harbor launch/.test(e.textContent))); await wait(p, 1500); },
};
(async () => {
  const { page, browser } = await boot({ viewport: { width: Number(width), height: Number(tall) || (phone ? 844 : { 768: 1024, 834: 1112, 1920: 1080, 2560: 1440 }[width] || 768) }, scale: Number(process.env.SCALE || (process.env.SAVE ? 2 : 1)), ...(phone ? { hasTouch: true, isMobile: true } : {}), before: design });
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
