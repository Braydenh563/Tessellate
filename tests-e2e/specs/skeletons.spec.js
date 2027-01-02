// A list's placeholders stand where its rows come (owner, 2026-12-25: "skeleton loaders are wrong and out of date").
// Every tab, sub-tab and Settings section is visited, then opened again with its answers held: each placeholder's box
// is compared with what is drawn there once the answers are let go. The views are read from the page's own tabs and
// section buttons, so a new list is checked without being named here.
const { test, expect } = require("@playwright/test");
const { openApp, api } = require("../helpers");

//: One after another, not side by side: the first visits write notes, goals and reminders, and a row that comes between a
//: view's two openings reads as a placeholder out of place (2026-12-27).
test.use({ serviceWorkers: "block", bypassCSP: true, viewport: { width: 1440, height: 900 } });

//: Views whose placeholders are known to differ, each with its LEDGER row.
const OPEN = {};
const ASSET = /\.(js|css|svg|ico|png|jpe?g|webp|woff2?|webmanifest)(\?|$)|\/(surfaces|vendor|js|css|fonts|media)\//;

async function seed(page) {
  for (let i = 1; i <= 6; i += 1) {
    await api(page, "/entries", { method: "POST", body: JSON.stringify({ content: `Skeleton note ${i}\nA second line. #one` }) });
    await api(page, "/reminders", { method: "POST", body: JSON.stringify({ text: `Skeleton reminder ${i}`, due_at: `2031-01-0${i}T09:00:00` }) });
    await api(page, "/bookmarks", { method: "POST", body: JSON.stringify({ url: `https://example.com/${i}`, title: `Bookmark ${i}` }) });
  }
}

const views = (page) => page.evaluate(() => {
  const out = [];
  for (const tab of document.querySelectorAll("[id^='tab-btn-']")) {
    const name = tab.id.slice(8);
    out.push({ name: `tab:${name}`, press: `switchTab('${name}')` });
    for (const sub of document.querySelectorAll(`#tab-${name} [role='tablist'] [role='tab']`)) {
      const which = sub.id ? `#${sub.id}` : sub.dataset.section && `#tab-${name} [data-section="${sub.dataset.section}"]`;
      if (which) out.push({ name: `${name}:${which}`, press: `switchTab('${name}').then(() => document.querySelector('${which}').click())` });
    }
  }
  for (const button of document.querySelectorAll("button[data-section]")) {
    if (button.closest(".tab-page")) continue;
    out.push({ name: `settings:${button.dataset.section}`, press: `openSettingsModal('${button.dataset.section}')` });
  }
  return out;
});

//: The log is the one list that grows by being looked at: lines come from the server, its live stream and the page's own
//: console (Playwright's "Service Worker registration blocked" is one line tall, and stood first on a quick machine), so two
//: visits never drew the same rows. Here it is the server's last twenty, each as long as a usual one, at every visit.
async function usualLog(page) {
  const usual = { logger: "tessellate.lag", level: "WARNING", trace: "", message: "[lag] request 4745.0ms on library: /whiteboard/boards/import" };
  await page.route(/\/logs\/stream/, () => {}); //: open, and says nothing
  await page.route(/\/logs(\?|$)/, async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: (await response.json()).slice(-20).map((line) => ({ ...line, ...usual })) });
  });
}
const quietConsole = (page) => page.evaluate(() => (0, eval)("recordBrowserLog = () => {}; browserLogs.length = 0;"));

//: Each visible list's placeholders, by the list's id.
const placeholders = (page) => page.evaluate(() => {
  const out = [];
  for (const list of document.querySelectorAll("[id][aria-busy='true']")) {
    for (const piece of list.querySelectorAll(":scope > .skeleton")) {
      if (!piece.checkVisibility({ visibilityProperty: true }) || piece.closest(".tab-loading > .tab-part")) continue;
      const r = piece.getBoundingClientRect();
      if (r.width && r.top < innerHeight && r.bottom > 0) out.push({ list: list.id, box: [r.x, r.y, r.width, r.height] });
    }
  }
  return out;
});

//: Of those, the ones further than 4px from anything the list then drew.
const astray = (page, held) => page.evaluate((boxes) => boxes.flatMap(({ list, box }) => {
  const el = document.getElementById(list);
  const drawn = [...el.querySelectorAll("*")].filter((c) => !c.classList.contains("skeleton") && c.checkVisibility({ visibilityProperty: true }));
  if (!drawn.length) return []; // it answered with nothing
  const off = Math.min(...drawn.map((c) => {
    const r = c.getBoundingClientRect();
    //: A wrapper's heading is a strip of it: top and sides, not its height.
    const strip = box[3] < r.height && Math.abs(r.y - box[1]) <= 4;
    return Math.max(Math.abs(r.x - box[0]), Math.abs(r.y - box[1]), Math.abs(r.width - box[2]), strip ? 0 : Math.abs(r.height - box[3]));
  }));
  return off > 4 ? [`${list} ${box.map(Math.round)} off ${Math.round(off)}`] : [];
}), held);

//: Pages at work on the views at once: one after another they are a quarter of an hour, past the test's own limit
//: (2026-12-27). One test still, so what was compared is counted over them all.
const LANES = Number(process.env.LANES || 3);
//: TESSELLATE_E2E_VIEWS: only the views whose names it matches, for a run by hand.
const ONLY = new RegExp(process.env.TESSELLATE_E2E_VIEWS || "");

test("every list's placeholders stand where its rows come", async ({ page, browser }, info) => {
  test.setTimeout(600_000);
  await openApp(page);
  await seed(page);
  await openApp(page);
  const home = page.url().split("#")[0];
  const all = await views(page);
  expect(all.length).toBeGreaterThan(30);
  const left = all.filter((view) => ONLY.test(view.name));

  const faults = [];
  let compared = 0;
  //: A browser context each: what a list's rows were is remembered per browser, and one lane's held answers are its own.
  const lane = async () => {
    const context = await browser.newContext({ ...info.project.use, serviceWorkers: "block", bypassCSP: true, viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();
    let holding = false;
    const waiting = [];
    await usualLog(page);
    await page.route("**/*", (route) => (holding && !ASSET.test(route.request().url()) && route.request().resourceType() !== "document" ? waiting.push(route) : route.fallback()));
    const release = () => { holding = false; for (const route of waiting.splice(0)) route.fallback().catch(() => {}); };
    const go = async (view, hold) => {
      release();
      await page.evaluate(() => { for (const key of ["activeTab", "notesSection"]) localStorage.removeItem(key); });
      await page.goto("about:blank");
      await openApp(page, home);
      await page.waitForTimeout(800);
      await quietConsole(page);
      holding = hold;
      await page.evaluate((code) => { setTimeout(() => (0, eval)(code), 0); }, view.press);
      await page.waitForTimeout(hold ? 2000 : 1500);
      if (hold) return;
      //: What a list showed is kept a second after its rows are drawn (skeleton-memory.js): left before that, the next
      //: visit has the usual row's shape and not this list's.
      await expect(page.locator("[id][aria-busy='true'] > .skeleton:visible")).toHaveCount(0);
      await page.waitForTimeout(2700); //: that second, and the idle slot it then asks for (1.5 s at most)
    };
    await openApp(page, home);
    for (let view = left.shift(); view; view = left.shift()) {
      await go(view, false);
      await go(view, true);
      const held = await placeholders(page);
      release();
      if (!held.length) continue;
      compared += held.length;
      await expect(page.locator("[id][aria-busy='true'] > .skeleton:visible")).toHaveCount(0);
      await page.waitForTimeout(1200);
      faults.push(...(await astray(page, held)).map((fault) => `${view.name}: ${fault}`));
    }
    await context.close();
  };
  await Promise.all(Array.from({ length: LANES }, lane));
  if (!process.env.TESSELLATE_E2E_VIEWS) expect(compared).toBeGreaterThan(20);
  expect(faults).toEqual([]);
});

//: **A list never drawn yet** (L-general-6500, 6501): with nothing remembered, the first placeholder is the first row's box.
//: Not the Library's All grid, whose card heights are its notes' own.
//: A shelf is pressed once the Library's files have run, as the page takes no pointer before that.
const shelf = (name) => `switchTab('library'); ensureModule('libraryList').then(() => setTimeout(() => document.querySelector('#library-subtab-${name}').click(), 700))`;
const FIRST = [
  ["goals-list", "switchTab('notes'); setTimeout(() => document.querySelector('#tab-notes [data-section=\"goals\"]').click(), 700)"],
  ["library-docs-list", shelf("docs")],
  ["bookmark-list", shelf("links")],
  ["contacts-list", shelf("contacts")],
  ["library-boards-grid", shelf("boards")],
  ["persona-list", "openSettingsModal('personas')"],
  ["reminder-groups", "switchTab('reminders')", 0, true],
  ["tasks-list", "switchTab('notes'); setTimeout(() => document.querySelector('#tab-notes [data-section=\"tasks\"]').click(), 700)", 0, true],
  ["log-list", "openSettingsModal('logs')", 0, true],
  ["chat-suggest", "switchTab('chat')", 0, true, "now"], //: the new design offers its own starts, from the notes already read
  ["tool-list", "openSettingsModal('tools')", 0, true],
  ["privacy-switches", "openSettingsModal('privacy')", 0, true],
  ["backup-list", "openSettingsModal('data')", 0, true],
  ["timeline-feed", "switchTab('timeline')", 1440, true], //: a phone opens the Timeline on another view
];

for (const width of [1440, 390]) test.describe(`at ${width}`, () => {
  test.use({ viewport: { width, height: 900 }, hasTouch: width < 600, isMobile: width < 600 });
  test("a first visit's placeholder is its row's box", async ({ page }, info) => {
    test.setTimeout(300_000);
    await openApp(page);
    //: Both widths write into one notebook at once, and a second try into the first one's: a year each, so a day of
    //: the Timeline holds one row (a second try could not pass: its days held two).
    const year = (width < 600 ? 2032 : 2031) + 2 * info.retry;
    for (let i = 1; i <= 3; i += 1) {
      await api(page, "/reminders", { method: "POST", body: JSON.stringify({ text: `Due ${i}`, due_at: `${year}-02-0${i}T09:00:00` }) });
      await api(page, "/entries", { method: "POST", body: JSON.stringify({ content: `Jobs ${i}\n- [ ] one thing` }) });
      await api(page, "/goals", { method: "POST", body: JSON.stringify({ title: `Goal ${i}`, items: [{ text: "First step" }] }) });
      await api(page, "/documents", { method: "POST", body: JSON.stringify({ title: `Document ${i}`, content: "Some words here." }) });
      await api(page, "/bookmarks", { method: "POST", body: JSON.stringify({ url: `https://example.org/${width}/${i}`, title: `First ${i}` }) });
      await api(page, "/contacts", { method: "POST", body: JSON.stringify({ name: `Person ${i}` }) });
      await api(page, "/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: `Board ${width} ${i}` }) });
    }
    await page.addInitScript(() => ["skeleton-seen", "pageBoxes", "activeTab", "notesSection", "design"].forEach((key) => localStorage.removeItem(key)));
    const home = page.url().split("#")[0];
    let holding = false;
    const waiting = [];
    await usualLog(page);
    await page.route("**/*", (route) => (holding && !ASSET.test(route.request().url()) && route.request().resourceType() !== "document" ? waiting.push(route) : route.fallback()));
    const faults = [];
    for (const [id, press, only, within, design] of FIRST.filter(([id]) => ONLY.test(id))) {
      if (only && only !== width) continue;
      holding = false;
      await page.goto("about:blank");
      await openApp(page, design ? home.replace(/\/?(?:\?.*)?$/, `/?design=${design}`) : home);
      await page.waitForTimeout(800);
      await quietConsole(page);
      holding = true;
      await page.evaluate((code) => { setTimeout(() => (0, eval)(code), 0); }, press);
      //: `within`: measured from the list's own corner, for one under other lists that come when they come.
      const first = () => page.evaluate(([list, own]) => {
        const el = [...(document.getElementById(list)?.children || [])].find((c) => c.getBoundingClientRect().height);
        const r = el?.getBoundingClientRect();
        const box = own && r && el.parentElement.getBoundingClientRect();
        const from = box ? { x: box.x, y: box.y - el.parentElement.scrollTop } : { x: 0, y: 0 }; //: the log opens at its newest line, scrolled
        return r && [el.classList.contains("skeleton"), r.x - from.x, r.y - from.y, r.width, r.height].map((n) => Math.round(n));
      }, [id, within]);
      await expect.poll(async () => (await first())?.[0], { message: `${id}: placeholders` }).toBe(1);
      //: The tab's own arrival moves what is measured, so the last look in two seconds counts; a list whose first
      //: read left before the hold (the log) may draw its rows within them, and a row is no placeholder.
      let held = await first();
      for (let look = 0; look < 10; look += 1) {
        await page.waitForTimeout(200);
        const now = await first();
        if (now?.[0] !== 1) break;
        held = now;
      }
      holding = false;
      for (const route of waiting.splice(0)) route.fallback().catch(() => {});
      await expect.poll(async () => (await first())?.[0], { message: `${id}: rows` }).toBe(0);
      await page.waitForTimeout(1200);
      const drawn = await first();
      if (held.slice(1).some((n, i) => Math.abs(n - drawn[i + 1]) > 4)) faults.push(`${id} ${held.slice(1)} drawn ${drawn.slice(1)}`);
    }
    expect(faults).toEqual([]);
  });
});

//: Views whose rows placeholders cannot stand in (a table's `<tr>`s, a month's grid): a block waits where they come.
test("the Timeline's table and calendar wait with placeholders of their own", async ({ page }) => {
  await openApp(page);
  const home = page.url().split("#")[0];
  let holding = false;
  const waiting = [];
  await page.route("**/*", (route) => (holding && /\/timeline/.test(route.request().url()) && !ASSET.test(route.request().url()) ? waiting.push(route) : route.fallback()));
  for (const [view, holder, least] of [["table", "timeline-table-loading", 36 * 8], ["calendar", "timeline-calendar-loading", 300]]) {
    holding = false;
    await page.goto("about:blank");
    await openApp(page, home);
    holding = true;
    await page.evaluate((mode) => { prefs.set("timeline-view", mode); setTimeout(() => switchTab("timeline"), 0); }, view);
    await expect.poll(() => page.evaluate((id) => [...document.querySelectorAll(`#${id} > .skeleton`)].reduce((sum, el) => sum + el.offsetHeight, 0), holder), { message: view }).toBeGreaterThanOrEqual(least);
    holding = false;
    for (const route of waiting.splice(0)) route.fallback().catch(() => {});
    await expect(page.locator(`#${holder}`)).toHaveCount(0);
  }
});

test("a phone's Timeline table comes where its placeholders stood, recall row and all", async ({ page }) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 390, height: 844 });
  await openApp(page);
  await api(page, "/entries", { method: "POST", body: JSON.stringify({ content: "We moved house." }) });
  let release = null; //: a promise every /timeline request waits on while the placeholders are read
  await page.route("**/timeline?*", async (route) => {
    await release;
    const url = route.request().url();
    if (!url.includes("&on=")) return route.fallback();
    //: The "on this day" answer is given a note from a year back: what gives the recall row its chip.
    const response = await route.fetch({ url: url.replace(/&on=[0-9-]+/, "") });
    const body = await response.json();
    body.rows = body.rows.slice(0, 1).map((row) => {
      const at = `${new Date().getFullYear() - 1}${row.at.slice(4)}`;
      return { ...row, at, date: at.slice(0, 10) }; //: the day it names too, which may lie ahead: that is no memory
    });
    return route.fulfill({ response, json: body });
  });
  const home = page.url().split("#")[0];
  const open = async () => {
    //: The look before the new design: a phone's Timeline there opens as the table, in the new one as its list.
    await page.evaluate(() => { localStorage.removeItem("activeTab"); localStorage.setItem("design", "now"); });
    await page.goto("about:blank");
    await openApp(page, home);
    await page.evaluate(() => { setTimeout(() => switchTab("timeline"), 0); });
  };
  const chip = page.locator("#timeline-recall > .library-chip").first();
  await open();
  await expect(chip).toBeVisible();
  let answer;
  release = new Promise((resolve) => { answer = resolve; });
  await open();
  const tops = (selector) => page.locator(selector).evaluateAll((els) => els.slice(0, 3).map((el) => el.getBoundingClientRect().top));
  await expect(page.locator("#timeline-table-loading > .skeleton").first()).toBeVisible();
  const held = await tops("#timeline-table-loading > .skeleton");
  answer();
  await expect(chip).toBeVisible();
  await expect(page.locator("#timeline-table-body tr").first()).toBeVisible();
  //: The table begins where its scroll box does; with days ahead the box is scrolled to Today, so its rows are not read.
  await expect.poll(async () => Math.abs((await page.locator("#timeline-scroll").boundingBox()).y - held[0]), { message: `held ${held}` }).toBeLessThanOrEqual(4);
  //: The strip's head stays one row whatever the month is called and however wide the letters are: "Dec 2026 to Jan 2027"
  //: filled it to the pixel, and a wider font put the year menu on a row of its own, 52px down the list.
  const head = await page.evaluate(() => {
    document.getElementById("timeline-month-text").textContent = "Sept 2026 to March 2027";
    document.getElementById("timeline-month-btn").style.letterSpacing = "0.05em";
    const parts = ["#timeline-days-earlier", "#timeline-month-btn", "#timeline-days-later", ".timeline-daystrip-head .select-shell"].map((at) => document.querySelector(at));
    const words = document.getElementById("timeline-month-text").getBoundingClientRect();
    const button = parts[1].getBoundingClientRect();
    return { tops: [...new Set(parts.map((el) => Math.round(el.getBoundingClientRect().top)))].length, inside: words.top >= button.top && words.bottom <= button.bottom && words.left >= button.left && words.right <= button.right };
  });
  expect(head).toEqual({ tops: 1, inside: true });
});
