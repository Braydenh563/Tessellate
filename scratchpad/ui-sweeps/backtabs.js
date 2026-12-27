// L-world-class-356 (wc-109, 421 j): "Back opened Settings".
//
// Visit every top tab in order, then walk Back three ways (the status-bar
// Back button, the browser's own Back, the mouse back button), reading the
// tab on screen after each step. Each step must land on the tab visited
// before it, and Settings must never open. The owner's exact replay stays in
// BACKLOG; this is the part that runs here.
//
// Then reopen the app on each tab (was boottabs.js): the tab you left is the
// tab the app boots into, so a surface built during boot runs before later
// scripts set their constants. Chat as the last tab threw "Cannot access
// 'PHONE_TABS' before initialization" (phone-shell.js, 2026-12-06 AI audit
// row 1) and the tab bar and Ctrl+K were dead after it.
const { boot, fillLock } = require("./lib.js");
let bad = 0;
const ok = (n, c, d) => {
  if (!c) bad += 1;
  console.log(`${c ? "PASS" : "FAIL"}  ${n}${d === undefined ? "" : "  - " + d}`);
};
const TABS = ["dashboard", "notes", "chat", "graph", "library", "timeline", "reminders"];

(async () => {
  const { browser, page } = await boot();
  await page.waitForTimeout(2500);
  const here = () =>
    page.evaluate(() => ({
      tab: localStorage.getItem("activeTab"),
      shown: [...document.querySelectorAll('#tabs [role="tab"].active')].map((b) => b.dataset.tab),
      settings: !document.getElementById("settings-modal").classList.contains("hidden"),
      confirm: (document.querySelector(".confirm-overlay") || {}).innerText || null,
    }));

  for (const way of ["button", "browser"]) {
    for (const t of TABS) {
      await page.click(`#tab-btn-${t}`, { timeout: 4000 }).catch(() => ok(`click ${t}`, false, "blocked"));
      await page.waitForTimeout(500);
    }
    for (let i = TABS.length - 2; i >= 0; i -= 1) {
      if (way === "button") await page.click("#status-back", { timeout: 4000 }).catch(() => ok("click Back", false, "blocked"));
      else if (way === "browser") await page.goBack({ waitUntil: "commit" }).catch(() => {});
      await page.waitForTimeout(700);
      const h = await here();
      ok(`${way}: Back from ${TABS[i + 1]} lands on ${TABS[i]}`, h.tab === TABS[i] && !h.settings && !h.confirm, JSON.stringify(h));
      if (h.confirm) { console.log("  confirm:", h.confirm.slice(0, 200)); await page.keyboard.press("Escape"); await page.waitForTimeout(300); }
    }
    await page.click("#tab-btn-dashboard", { timeout: 4000 }).catch(() => {});
    await page.waitForTimeout(500);
  }
  //: After a reload the first Back did nothing, the second opened the wrong page under the right address
  //: (L-whiteboard-10650): Back walks the pages visited before it, by the browser's way and by the button's, and Forward returns.
  for (const way of ["button", "browser"]) {
    for (const t of ["graph", "library", "reminders"]) {
      await page.click(`#tab-btn-${t}`, { timeout: 4000 }).catch(() => ok(`click ${t}`, false, "blocked"));
      await page.waitForTimeout(600);
    }
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForTimeout(1500);
    if (await page.isVisible("#lock-submit")) await fillLock(page);
    await page.waitForFunction(() => typeof routerBackHook === "function" && tabHistory.stack[0]?.tab === "library", null, { timeout: 20000 })
      .catch(() => ok(`${way}: the reload keeps what is under it`, false));
    const step = async (id, back) => {
      if (way === "button") await page.click(id, { timeout: 4000 }).catch(() => ok("click " + id, false, "blocked"));
      else await (back ? page.goBack({ waitUntil: "commit" }) : page.goForward({ waitUntil: "commit" })).catch(() => {});
      await page.waitForTimeout(1200);
      return page.evaluate(() => [document.body.dataset.tab, location.hash.split("/")[1]].join(" "));
    };
    const walk = [await step("#status-back", true), await step("#status-back", true), await step("#status-forward"), await step("#status-forward")];
    ok(`${way}: Back and Forward after a reload`, walk.join(", ") === "library library, graph graph, library library, reminders reminders", walk.join(", "));
  }
  //: The likelier path to "Back opened Settings": Settings opened and closed
  //: over a tab, then Back. Back must step off the tab, never reopen Settings.
  for (const way of ["button", "browser"]) {
    for (const close of ["Escape", "close button"]) {
      await page.click("#tab-btn-notes", { timeout: 4000 }).catch(() => {});
      await page.waitForTimeout(500);
      await page.click("#tab-btn-chat", { timeout: 4000 }).catch(() => {});
      await page.waitForTimeout(500);
      await page.click("#settings-btn", { timeout: 4000 }).catch(() => ok("open Settings", false, "blocked"));
      await page.waitForTimeout(900);
      if (close === "Escape") await page.keyboard.press("Escape");
      else await page.click("#settings-modal .modal-close, #settings-modal [data-close], #settings-close", { timeout: 4000 }).catch(() => page.keyboard.press("Escape"));
      await page.waitForTimeout(700);
      const before = await here();
      ok(`${way}/${close}: Settings closed before Back`, !before.settings, JSON.stringify(before));
      if (way === "button") await page.click("#status-back", { timeout: 4000 }).catch(() => ok("click Back", false, "blocked"));
      else await page.goBack({ waitUntil: "commit" }).catch(() => {});
      await page.waitForTimeout(900);
      const h = await here();
      ok(`${way}/${close}: Back after Settings does not reopen it`, !h.settings, JSON.stringify(h));
      ok(`${way}/${close}: and lands on a tab visited before`, ["notes", "chat"].includes(h.tab), JSON.stringify(h));
      if (h.settings) { await page.keyboard.press("Escape"); await page.waitForTimeout(400); }
    }
  }
  //: Settings with a pane change inside it, then closed, then Back: each pane
  //: may push an entry of its own, and the close steps off only one.
  for (const way of ["button", "browser"]) {
    await page.click("#tab-btn-notes", { timeout: 4000 }).catch(() => {});
    await page.waitForTimeout(500);
    await page.click("#tab-btn-chat", { timeout: 4000 }).catch(() => {});
    await page.waitForTimeout(500);
    await page.click("#settings-btn", { timeout: 4000 }).catch(() => {});
    await page.waitForTimeout(900);
    const panes = await page.$$eval("#settings-modal [data-section]", (bs) => bs.filter((b) => b.offsetParent).map((b) => b.dataset.section));
    for (const sec of panes.slice(1, 4)) {
      await page.click(`#settings-modal [data-section="${sec}"]`, { timeout: 4000 }).catch(() => {});
      await page.waitForTimeout(400);
    }
    const stack = await page.evaluate(() => tabHistory.stack.map((e) => e.tab + (e.section ? ":" + e.section : "")).slice(-6));
    console.log(`  ${way} panes ${panes.slice(1, 4).join(",")} stack before close ${JSON.stringify(stack)}`);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(700);
    if (way === "button") await page.click("#status-back", { timeout: 4000 }).catch(() => ok("click Back", false, "blocked"));
    else await page.goBack({ waitUntil: "commit" }).catch(() => {});
    await page.waitForTimeout(900);
    const h = await here();
    ok(`${way}: Back after Settings with pane changes does not reopen it`, !h.settings, JSON.stringify(h));
    ok(`${way}: and lands on notes`, h.tab === "notes", JSON.stringify(h));
    if (h.settings) { await page.keyboard.press("Escape"); await page.waitForTimeout(400); }
  }
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  for (const tab of TABS) {
    errors.splice(0);
    await page.evaluate((t) => window.switchTab?.(t), tab).catch((e) => errors.push(String(e.message).split("\n")[0]));
    await page.waitForTimeout(800);
    const opening = errors.splice(0);
    await page.reload({ waitUntil: "domcontentloaded" });
    await page.waitForTimeout(1500);
    if (await page.locator("#lock-password").isVisible().catch(() => false)) {
      await fillLock(page, "testpassword123");
      await page.waitForTimeout(2000);
    }
    const other = tab === "notes" ? "dashboard" : "notes";
    await page.locator(`#tab-btn-${other}`).click({ timeout: 5000 }).catch(() => {});
    await page.waitForTimeout(600);
    const switched = await page.evaluate((o) => location.hash.includes(o) || !!document.querySelector(`#tab-btn-${o}[aria-selected="true"]`), other);
    ok(`reopen on ${tab}: no page errors and the tab bar works`, !opening.length && !errors.length && switched, `${opening[0] || errors[0] || ""} ${switched ? "works" : "dead"}`);
  }
  console.log(bad ? `FAILED ${bad}` : "ALL PASS");
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
