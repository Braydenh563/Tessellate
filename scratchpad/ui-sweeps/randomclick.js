// randomclick.js: a seeded random walk over what can be pressed, typed and undone (L-general-1122).
// Two crashes came from such runs (a CodeMirror changeset range error at 360, seed 6; a tab crash
// after Settings, Your look at 1440, seed 5) and the harness was never kept, so neither could be
// rerun. This one is: the same SEED, W and STEPS give the same walk on the same notebook.
// Each step presses a visible enabled control, types a few letters, presses Ctrl+Z or Escape, or
// opens a tab; it stops on a page crash and prints every console error with the steps before it.
//   SEED=6 W=360 STEPS=300 node scratchpad/ui-sweeps/randomclick.js
const { boot } = require("./lib.js");
const SEED = Number(process.env.SEED || 1);
const W = Number(process.env.W || 1440);
const STEPS = Number(process.env.STEPS || 200);
const TABS = ["dashboard", "notes", "documents", "library", "graph", "settings", "chat"];

function mulberry32(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

(async () => {
  const rand = mulberry32(SEED);
  const pick = (list) => list[Math.floor(rand() * list.length)];
  const { browser, page } = await boot({ viewport: { width: W, height: W < 600 ? 780 : 900 } });
  const errors = [];
  const trail = [];
  let crashed = false;
  page.on("console", (m) => m.type() === "error" && !/Failed to load resource/.test(m.text()) && errors.push([trail.length, m.text().slice(0, 240)]));
  page.on("pageerror", (e) => errors.push([trail.length, `pageerror ${String(e).slice(0, 240)}`]));
  page.on("crash", () => { crashed = true; });
  for (let step = 0; step < STEPS && !crashed; step += 1) {
    const roll = rand();
    try {
      if (roll < 0.62) {
        //: The controls are listed in document order and picked by the seed, so a walk is repeatable.
        const n = await page.evaluate(() => {
          const ok = (el) => el.checkVisibility?.() && !el.disabled && !el.closest("[inert], .hidden") && !el.matches('[href^="http"], [download], #lock-submit, [data-action="logout"], .danger, [aria-label*="Delete" i], [title*="Delete" i]');
          window.__rc = [...document.querySelectorAll("button, [role=button], [role=tab], [role=menuitem], summary, a[href], [contenteditable=true], textarea, input[type=text], input:not([type])")].filter(ok);
          return window.__rc.length;
        });
        if (!n) continue;
        const i = Math.floor(rand() * n);
        const label = await page.evaluate((i) => { const el = window.__rc[i]; el.scrollIntoView({ block: "center" }); return `${el.tagName.toLowerCase()} ${(el.getAttribute("aria-label") || el.title || el.textContent || "").trim().slice(0, 40)}`; }, i);
        trail.push(`press ${label}`);
        await page.evaluate((i) => { const el = window.__rc[i]; el.focus?.(); el.click(); }, i);
      } else if (roll < 0.78) {
        const text = pick(["abc", "Lisbon trip ", "- [ ] milk", "**bold** ", "~~x~~"]);
        trail.push(`type ${text}`);
        await page.keyboard.type(text);
      } else if (roll < 0.88) {
        const key = pick(["Control+z", "Control+z", "Control+Shift+z", "Escape", "Enter", "Backspace"]);
        trail.push(`key ${key}`);
        await page.keyboard.press(key);
      } else {
        const tab = pick(TABS);
        trail.push(`tab ${tab}`);
        await page.evaluate((t) => typeof switchTab === "function" && switchTab(t), tab);
      }
    } catch (e) {
      if (crashed || /Target (page, context or browser has been )?closed|crashed/i.test(e.message)) crashed = true;
      else trail.push(`(${e.message.split("\n")[0].slice(0, 80)})`);
    }
    await page.waitForTimeout(80);
  }
  console.log(`seed ${SEED} at ${W}: ${trail.length} steps, ${errors.length} errors${crashed ? ", the page CRASHED" : ""}`);
  for (const [at, text] of errors) console.log(`  after step ${at}: ${text}\n    ${trail.slice(Math.max(0, at - 6), at).join(" | ")}`);
  if (crashed) console.log(`  last steps: ${trail.slice(-8).join(" | ")}`);
  await browser.close().catch(() => {});
  process.exit(errors.length || crashed ? 1 : 0);
})();
