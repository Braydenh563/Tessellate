// Prose measure (L-ui-modernisation-606): visible text blocks wider than 80 ch, per Settings pane, dashboard and Reminders.
//   BASE=http://127.0.0.1:8781 VIEWPORT=1920x1000 node measure606.js
const { boot } = require("./lib.js");
const [vw, vh] = (process.env.VIEWPORT || "1440x900").split("x").map(Number);
const probe = () => {
  const ch = (el) => { const s = document.createElement("span"); s.style.cssText = "position:absolute;visibility:hidden;width:100ch;font:" + getComputedStyle(el).font; el.appendChild(s); const w = s.getBoundingClientRect().width / 100; s.remove(); return w; };
  const out = [];
  for (const el of document.querySelectorAll("p, .muted, small, li, .note-body, .dashboard-caption, .reminder-row, .timeline-row")) {
    if (!el.checkVisibility() || el.closest(".dock-menu-list, .help-body")) continue;
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim();
    if (own.length < 40) continue;
    const w = el.getBoundingClientRect().width, c = ch(el);
    const cols = w / c;
    if (cols > 80) out.push([el.tagName + "." + [...el.classList].join("."), Math.round(cols), own.length]);
  }
  return out;
};
(async () => {
  const { page, browser } = await boot({ viewport: { width: vw, height: vh } });
  const res = {};
  await page.evaluate(() => openSettingsModal("models")); await page.waitForTimeout(700);
  const secs = await page.evaluate(() => [...document.querySelectorAll("#settings-modal [data-section]")].map((b) => b.dataset.section));
  for (const s of secs) { await page.evaluate((s) => openSettingsModal(s), s); await page.waitForTimeout(300); res["settings:" + s] = await page.evaluate(probe); }
  await page.evaluate(() => document.getElementById("settings-modal")?.close?.());
  console.log(JSON.stringify(res, null, 0).replace(/\],"/g, "],\n\""));
  await browser.close();
})();
