// A list's placeholders stand where its rows come (owner, 2026-12-25: "skeleton loaders are wrong and out of date").
// Every tab, sub-tab and Settings section is visited, then opened again with its answers held: each placeholder's box
// is compared with what is drawn there once the answers are let go. The views are read from the page's own tabs and
// section buttons, so a new list is checked without being named here.
const { test, expect } = require("@playwright/test");
const { openApp, api } = require("../helpers");

test.use({ serviceWorkers: "block", bypassCSP: true, viewport: { width: 1440, height: 900 } });

//: Views whose placeholders are known to differ, each with its LEDGER row.
const OPEN = {
  "tab:timeline": "L-general-7301: scrolls to today and narrows for its rail as the rows come",
};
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

test("every list's placeholders stand where its rows come", async ({ page }) => {
  test.setTimeout(600_000);
  await openApp(page);
  await seed(page);
  await openApp(page);
  const home = page.url().split("#")[0];
  const all = await views(page);
  expect(all.length).toBeGreaterThan(30);

  let holding = false;
  const waiting = [];
  await page.route("**/*", (route) => (holding && !ASSET.test(route.request().url()) && route.request().resourceType() !== "document" ? waiting.push(route) : route.fallback()));
  const release = () => { holding = false; for (const route of waiting.splice(0)) route.fallback().catch(() => {}); };

  const faults = [];
  let compared = 0;
  for (const view of all) {
    if (OPEN[view.name]) continue;
    const go = async (hold) => {
      release();
      await page.evaluate(() => { for (const key of ["activeTab", "notesSection"]) localStorage.removeItem(key); });
      await page.goto("about:blank");
      await openApp(page, home);
      await page.waitForTimeout(800);
      holding = hold;
      await page.evaluate((code) => { setTimeout(() => (0, eval)(code), 0); }, view.press);
      await page.waitForTimeout(hold ? 2000 : 1500);
    };
    await go(false);
    await go(true);
    const held = await placeholders(page);
    release();
    if (!held.length) continue;
    compared += held.length;
    await expect(page.locator("[id][aria-busy='true'] > .skeleton:visible")).toHaveCount(0);
    await page.waitForTimeout(1200);
    faults.push(...(await astray(page, held)).map((fault) => `${view.name}: ${fault}`));
  }
  expect(compared).toBeGreaterThan(20);
  expect(faults).toEqual([]);
});
