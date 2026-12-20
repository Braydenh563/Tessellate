const { boot } = require("./lib.js");
const [vw, vh] = (process.env.VIEWPORT || "1440x900").split("x").map(Number);
const probe = () => {
  const ch = (el) => { const s = document.createElement("span"); s.style.cssText = "position:absolute;visibility:hidden;width:100ch"; el.appendChild(s); const w = s.getBoundingClientRect().width / 100; s.remove(); return w; };
  const out = [];
  for (const el of document.querySelectorAll("#app *, body *")) {
    if (!el.checkVisibility() || el.closest("#settings-modal, .dock-menu-list, .help-body, nav")) continue;
    if (!["P","DIV","SPAN","LI","SMALL","TD","ARTICLE","SECTION"].includes(el.tagName)) continue;
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim();
    if (own.length < 30) continue;
    const r = el.getBoundingClientRect(); const cols = r.width / ch(el);
    if (cols > 80) out.push([el.tagName + "." + [...el.classList].join(".") + "#" + el.id, Math.round(cols), Math.round(r.width), own.length]);
  }
  return out;
};
(async () => {
  const { page, browser } = await boot({ viewport: { width: vw, height: vh } });
  for (const t of ["dashboard","notes","library","reminders","timeline","ask"]) {
    await page.evaluate((t) => { const b = document.querySelector(`[data-tab="${t}"], [data-target="tab-${t}"], #tab-btn-${t}`); b && b.click(); }, t);
    await page.waitForTimeout(700);
    console.log(t, JSON.stringify((await page.evaluate(probe)).slice(0, 12)));
  }
  await browser.close();
})();
