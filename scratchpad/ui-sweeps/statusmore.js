// The status bar speaks when something changed (L-ui-modernisation-6975): the
// controls that only open something are rows of one ⋯ and come back out while
// they have news. Per width and theme: what stays out, one ink, one height, one
// icon size, no overflow, with and without everything live at once. Then by
// keyboard alone: each row opens its thing and the focus comes back to the ⋯.
// Prints one line per finding; exit 1 on any. SHOT=1 writes the bar.
//
//   BASE=http://127.0.0.1:8794 WIDTHS=1440,1024,820,700,600 node statusmore.js
const { boot } = require("./lib.js");
const widths = (process.env.WIDTHS || "1440,1024,820,700,600").split(",").map(Number);
const found = [];
const say = (w, words) => found.push(`${w}: ${words}`);

const measure = (page) => page.evaluate(() => {
  const bar = document.getElementById("status-bar");
  const items = [...bar.querySelectorAll("button, .emblem-mark, #ai-status")].filter((e) => e.checkVisibility() && !e.closest(".action-menu, .ai-status-popup"));
  const uniq = (list) => [...new Set(list)];
  return {
    ids: items.map((e) => e.id || e.className),
    //: One ink for the controls; a warning (no model, a reminder due) is amber on purpose.
    inks: uniq(items.filter((e) => !['ai-status', 'ai-mark', 'status-reminders'].includes(e.id)).map((e) => getComputedStyle(e).color)),
    heights: uniq(items.map((e) => Math.round(e.getBoundingClientRect().height))),
    icons: uniq(items.map((e) => e.querySelector(".ph")).filter(Boolean).map((e) => getComputedStyle(e).fontSize)),
    grounds: uniq(items.map((e) => getComputedStyle(e).backgroundColor).filter((c) => !/, 0\)$|transparent/.test(c))),
    over: Math.max(bar.scrollWidth - bar.clientWidth, document.documentElement.scrollWidth - innerWidth),
    cut: items.filter((e) => e.getBoundingClientRect().right > innerWidth + 0.5).map((e) => e.id),
  };
});
//: The rows, opened by the keyboard, and which has the focus.
const openMore = async (page) => {
  await page.focus("#status-more");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(150);
  return page.evaluate(() => ({
    rows: [...document.querySelectorAll("#sweep-more [role^=menuitem]")].map((e) => e.innerText.replace(/\s+/g, " ").trim()),
    inside: Boolean(document.activeElement.closest("#sweep-more")),
  }));
};
const choose = async (page, words) => {
  await openMore(page);
  const at = await page.evaluate((w) => [...document.querySelectorAll("#sweep-more [role^=menuitem]")].findIndex((e) => e.innerText.includes(w)), words);
  if (at < 0) return false;
  await page.keyboard.press("Home");
  for (let i = 0; i < at; i++) await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(700);
  return true;
};
const holder = (page) => page.evaluate(() => document.activeElement.id || document.activeElement.className || document.activeElement.tagName);
const shown = (page, sel) => page.evaluate((s) => Boolean(document.querySelector(s)?.checkVisibility()), sel);

async function atWidth(w) {
  const { page, browser, OUT } = await boot({ viewport: { width: w, height: 900 } });
  page.on("pageerror", (e) => say(w, `page error ${e.message}`));
  //: An open menu moves to the end of the page, so it is named here.
  await page.evaluate(() => { document.getElementById("status-more").parentElement.lastElementChild.id = "sweep-more"; switchTab("notes"); });
  await page.waitForTimeout(1200);
  const inkOf = {};
  for (const theme of ["light", "dark"]) {
    await page.evaluate((t) => { document.documentElement.dataset.mode = t; }, theme);
    await page.waitForTimeout(300);
    const m = await measure(page);
    console.log(w, theme, JSON.stringify(m));
    inkOf[theme] = m.inks.join();
    for (const [key, most] of [["inks", 1], ["heights", 1], ["icons", 1], ["grounds", 0]]) if (m[key].length > most) say(w, `${theme} ${key} ${m[key].join(" ")}`);
    if (m.over > 0 || m.cut.length) say(w, `${theme} overflow ${m.over} ${m.cut}`);
    if (process.env.SHOT) await page.screenshot({ path: `${OUT}/statusmore-${w}-${theme}.png`, clip: { x: 0, y: 900 - 60, width: w, height: 60 } });
  }
  if (inkOf.light === inkOf.dark) say(w, `dark was never on: the ink is ${inkOf.dark} in both`);
  //: Its script is lazy, and a server just started is slow: `earlyTray` below holds the press that comes first.
  await page.waitForFunction(() => document.getElementById("obj-tray").dataset.helpPopover, null, { timeout: 20000 });
  const first = await openMore(page);
  console.log(w, "rows", JSON.stringify(first.rows));
  if (!first.inside) say(w, "the menu opened by Enter did not take the focus");
  if (first.rows.length < 6) say(w, `only ${first.rows.length} rows`);
  await page.keyboard.press("Escape");
  if ((await holder(page)) !== "status-more") say(w, `Escape in the menu left the focus on ${await holder(page)}`);

  for (const [words, sel] of [["Tray", "#obj-tray"], ["Other devices", "#lan-popover"], ["Recent places", "#status-nav-history-menu"], ["Commands", "#finder-overlay"], ["Agent", "#command-palette-overlay"]]) {
    if (!(await choose(page, words))) { say(w, `no row ${words}`); continue; }
    const open = await shown(page, sel);
    if (!open) say(w, `${words} did not open ${sel}`);
    const box = await page.evaluate((s) => { const r = document.querySelector(s)?.getBoundingClientRect(); return r && [r.left, r.top, r.right, r.bottom].map(Math.round); }, sel);
    if (open && box && (box[0] < 0 || box[2] > w || box[3] > 900 || box[1] < 0)) say(w, `${words} opens outside the window ${box}`);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(350);
    if (await shown(page, sel)) say(w, `Escape did not close ${words}`);
    const at = await holder(page);
    console.log(w, words, "opened", open, box, "focus after", at);
    if (at !== "status-more") say(w, `after ${words} the focus is on ${at}`);
  }
  //: Notes goes to a tab: the focus is the page's, the menu is closed.
  await choose(page, "note");
  if (await shown(page, "#sweep-more")) say(w, "the menu stayed open after Notes");

  //: Keys: the panel hangs from its button though that was tucked, and closing puts it back.
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.press("Alt+l");
  await page.waitForTimeout(500);
  const lan = await page.evaluate(() => ({ button: document.getElementById("status-lan").checkVisibility(), panel: document.getElementById("lan-popover").checkVisibility(), b: document.getElementById("status-lan").getBoundingClientRect().top, p: document.getElementById("lan-popover").getBoundingClientRect().bottom }));
  if (!lan.button || !lan.panel || lan.p > lan.b + 1 || lan.b - lan.p > 24) say(w, `Alt+L ${JSON.stringify(lan)}`);
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
  if (await shown(page, "#status-lan")) say(w, "Other devices stayed out after its panel closed");

  //: Everything live at once: each comes out, leaves the menu, and nothing is cut.
  const live = await page.evaluate(async () => {
    document.getElementById("status-lan").toggleAttribute("data-live", true);
    document.getElementById("status-tray").classList.add("has-count");
    const run = addAgentRun({ kind: "skill", title: "Sweep run" });
    await new Promise((r) => setTimeout(r, 400));
    const out = ["status-lan", "status-tray", "status-agent"].map((id) => [id, document.getElementById(id).checkVisibility() && !document.getElementById(id).hidden]);
    window.sweepRun = run;
    return Object.fromEntries(out);
  });
  //: Out of room, the tray and Other devices give way and the ⋯ says it for them.
  const shed = Object.keys(live).filter((id) => !live[id]);
  if (shed.length && (w >= 700 || !(await page.evaluate(() => document.getElementById("status-more").matches(".status-due"))))) say(w, `${shed} has news and neither the bar nor the ⋯ says so`);
  const busy = await measure(page);
  console.log(w, "live", busy.ids.join(" "), "over", busy.over);
  if (busy.over > 0 || busy.cut.length) say(w, `live overflow ${busy.over} ${busy.cut}`);
  const rows = (await openMore(page)).rows;
  if (rows.filter((r) => /^(Agent|Tray|Other)/.test(r)).length !== shed.length) say(w, `a control is in both places: ${rows}`);
  await page.keyboard.press("Escape");
  if (process.env.SHOT) await page.screenshot({ path: `${OUT}/statusmore-${w}-live.png`, clip: { x: 0, y: 840, width: w, height: 60 } });
  await page.evaluate(() => { endAgentRun(window.sweepRun, "done"); document.getElementById("status-lan").removeAttribute("data-live"); document.getElementById("status-tray").classList.remove("has-count"); });
  await page.waitForTimeout(300);
  if (await shown(page, "#status-agent")) say(w, "the agent stayed out after its run ended");

  //: A question waiting in the agent's window, closed; then answered.
  const asks = await page.evaluate(async () => {
    const wait = () => new Promise((r) => setTimeout(r, 250));
    await ensureModule("palette");
    const button = document.getElementById("status-agent");
    const card = document.createElement("div");
    card.className = "tool-confirm";
    card.dataset.pendingAct = "Move a note";
    document.getElementById("command-palette-overlay").append(card);
    ActivityKit.statusItem();
    await wait();
    const waiting = { seen: button.checkVisibility(), title: button.title, ink: getComputedStyle(button).color };
    delete card.dataset.pendingAct;
    await wait();
    card.remove();
    return { waiting, after: button.checkVisibility(), rest: getComputedStyle(document.getElementById("status-find")).color };
  });
  if (!asks.waiting.seen || !/waiting/.test(asks.waiting.title) || asks.waiting.ink === asks.rest || asks.after) say(w, `the agent's question ${JSON.stringify(asks)}`);

  //: Switched off in Settings: in neither place, news or not.
  const off = await page.evaluate(() => {
    const before = prefsCache.status_bar_hidden;
    prefsCache.status_bar_hidden = ["tray", "guide"];
    applyStatusBarSlots();
    document.getElementById("status-tray").classList.add("has-count");
    const seen = document.getElementById("status-tray").checkVisibility();
    document.getElementById("status-more").click();
    const rows = [...document.querySelectorAll("#sweep-more [role^=menuitem]")].map((e) => e.innerText);
    document.getElementById("status-more").click();
    document.getElementById("status-tray").classList.remove("has-count");
    prefsCache.status_bar_hidden = before;
    applyStatusBarSlots();
    return { seen, rows: rows.filter((r) => /Tray|Guide/.test(r)) };
  });
  if (off.seen || off.rows.length) say(w, `switched off and still there ${JSON.stringify(off)}`);
  await browser.close();
}
//: What the server says decides whether Other devices is out: answered here, one state a page.
async function lanStates() {
  const quiet = { allow_lan: true, serving: true, held: null, network: "Home", error: "", live: true, switched_off: "", pending: [], in_use: false };
  for (const [name, change, want] of [["open, nobody", {}, false], ["in use", { in_use: true }, true], ["off", { allow_lan: false, serving: false, live: false }, false],
    ["not in effect", { serving: false }, true], ["an error", { serving: false, error: "port taken" }, true], ["an untrusted network", { held: { reason: "untrusted_network" } }, false]]) {
    const { page, browser } = await boot({ viewport: { width: 1024, height: 900 }, serviceWorkers: "block" });
    await page.route("**/auth/lan-watch*", async (route) => {
      if (!/since=-1/.test(route.request().url())) await new Promise((r) => setTimeout(r, 20000));
      await route.fulfill({ json: { ...quiet, ...change, version: 5 } }).catch(() => {});
    });
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForTimeout(3000);
    await page.waitForTimeout(1500);
    const seen = await page.evaluate(() => { const b = document.getElementById("status-lan"); return { out: b.checkVisibility(), there: !b.classList.contains("hidden"), title: b.title }; });
    console.log(1024, "other devices", name, JSON.stringify(seen));
    if (seen.out !== want || !seen.there) say(1024, `other devices, ${name}: ${JSON.stringify(seen)}`);
    await browser.close();
  }
}
//: The tray's script is lazy: a press it was not there for is answered as it arrives.
async function earlyTray() {
  const { page, browser } = await boot({ viewport: { width: 1440, height: 900 }, serviceWorkers: "block" });
  await page.route("**/js/obj-tray.js*", async (route) => { await new Promise((r) => setTimeout(r, 6000)); await route.continue().catch(() => {}); });
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForTimeout(2500);
  await page.focus("#status-more");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(200);
  await page.evaluate(() => [...document.querySelectorAll("[role^=menuitem]")].find((e) => /Tray/.test(e.innerText) && e.checkVisibility()).click());
  const early = await shown(page, "#obj-tray");
  await page.waitForFunction(() => document.getElementById("obj-tray").dataset.helpPopover, null, { timeout: 25000 });
  await page.waitForTimeout(1500);
  console.log("tray pressed before its script", early, "then", await shown(page, "#obj-tray"));
  if (early || !(await shown(page, "#obj-tray"))) say(1440, "a press before the tray had loaded was lost");
  await browser.close();
}
async function phone() {
  const { page, browser } = await boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  page.on("pageerror", (e) => say(390, `page error ${e.message}`));
  await page.waitForTimeout(800);
  if (await shown(page, "#status-more")) say(390, "the ⋯ shows in a phone's bar, which holds running work only");
  await page.evaluate(() => document.getElementById("status-tray").click());
  await page.waitForTimeout(500);
  const tray = await page.evaluate(() => [...document.querySelectorAll("[data-sheet]")].some((e) => e.checkVisibility() && /tray/i.test(e.innerText)));
  console.log(390, "tray by its button", tray);
  if (!tray) say(390, "the tray's sheet did not open");
  await browser.close();
}
(async () => {
  const jobs = widths.map((w) => () => atWidth(w)).concat(phone, lanStates, earlyTray);
  while (jobs.length) await Promise.all(jobs.splice(0, 3).map((job) => job()));
  console.log(found.length ? found.join("\n") : "PASS");
  process.exit(found.length ? 1 : 0);
})();
