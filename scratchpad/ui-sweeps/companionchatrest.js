// L-general-8510, the owner's picture of Chat (dark, about 1740 wide): Atlas rested over the end of a sent message, its
// small picture and the "..." menu, its head cut by the top edge. A conversation of six turns at each width; the companion
// is put at rest from many starts and after scrolls, and every drawn part is measured against every message, picture and
// button on show and against the window's edges. `W=1366,1740,390 KIND=atlas node scratchpad/ui-sweeps/companionchatrest.js`
const { boot, setBuddy } = require("./lib.js");
const widths = (process.env.W || "1366,1740,390").split(",").map(Number);
const measure = () => {
  const buddy = document.getElementById("nm-buddy");
  if (!buddy || buddy.hasAttribute("data-crowded")) return { hidden: true };
  const drawn = (el) => { for (let n = el; n && n !== buddy; n = n.parentElement) { const cs = getComputedStyle(n); if (cs.display === "none" || cs.visibility === "hidden" || Number(cs.opacity) < 0.05) return false; } return true; };
  const ink = [...buddy.querySelectorAll(".nm-buddy-char *")].filter((el) => el instanceof SVGGraphicsElement && !(el instanceof SVGGElement) && !(el instanceof SVGSVGElement)
    && !el.closest("defs, clipPath, mask, .atl-orbits, .atl-aura, .atl-glow, .atl-tip-glow, [class*='shadow']") && drawn(el)).map((el) => {
      const r = el.getBoundingClientRect();
      //: What the band's clip leaves of it: hidden behind the top or the bottom bar covers nothing.
      const bar = (id) => document.getElementById(id)?.getBoundingClientRect();
      const top = nmb.perch === "hang" ? Math.max(r.top, bar("top-bar")?.bottom || 0) : r.top;
      const low = nmb.perch === "bar" ? Math.min(r.bottom, (bar("phone-tab-dock")?.height ? bar("phone-tab-dock") : bar("status-bar"))?.top || innerHeight) : r.bottom;
      return { left: r.left, right: r.right, top, bottom: low, width: r.width, height: low - top, name: el.getAttribute("class") || el.parentNode.getAttribute("class") || el.tagName };
    }).filter((r) => r.width && r.height > 0);
  const pane = document.getElementById("chat-messages").getBoundingClientRect();
  const things = [...document.querySelectorAll("#chat-messages .msg, #chat-messages button, #chat-messages img, #chat-messages .nm-mark, #tab-chat button, #top-bar button")]
    .filter((el) => !el.closest("#nm-buddy") && el.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
  let worst = 0; let who = "";
  for (const el of things) {
    const b = el.getBoundingClientRect();
    const inPane = el.closest("#chat-messages");
    const top = inPane ? Math.max(b.top, pane.top) : b.top; const bottom = inPane ? Math.min(b.bottom, pane.bottom) : b.bottom;
    for (const p of ink) {
      const over = Math.min(Math.min(p.right, b.right) - Math.max(p.left, b.left), Math.min(p.bottom, bottom) - Math.max(p.top, top));
      if (over > worst) { worst = over; who = `${p.name} on ${el.id || el.className || el.tagName}`; }
    }
  }
  const cut = Math.max(0, ...ink.map((p) => Math.max(-p.left, -p.top, p.right - innerWidth, p.bottom - innerHeight)));
  return { at: [nmb.x, nmb.y].map(Math.round), perch: nmb.perch, pose: nmb.pose, legs: nmb.legs, act: nmb.act || "", over: Math.round(worst), who: String(who).slice(0, 60), cut: Math.round(cut), cutBy: cut > 1 ? ink.find((p) => Math.max(-p.left, -p.top, p.right - innerWidth) >= cut - 0.01)?.name.slice(0, 30) : "", moving: Boolean(nmb.anim && nmb.anim.playState === "running") || buddy.classList.contains("nmb-walking") };
};
(async () => {
  let bad = 0; let looks = 0;
  for (const W of widths) {
    const phone = W < 700;
    const { browser, page } = await boot({ viewport: { width: W, height: phone ? 844 : 900 }, ...(phone ? { hasTouch: true, isMobile: true } : {}) });
    await setBuddy(page, process.env.KIND || "atlas");
    await page.evaluate(() => switchTab("chat"));
    await page.waitForTimeout(1500);
    for (const q of ["What tags do I have?", "Tell me everything about the garden plan, the seeds I ordered and what is still left to do before the first frost comes in", "What is due?", "Summarise my notes on bread and list every one of the recipes with its oven time", "Hello", "What did I write last week?"]) {
      await page.fill("#chat-input", q);
      await page.press("#chat-input", "Enter");
      await page.waitForTimeout(1800);
    }
    await page.waitForTimeout(3000);
    const look = async (label) => {
      let m = await page.evaluate(measure);
      for (let i = 0; i < 8 && m.moving; i += 1) { await page.waitForTimeout(400); m = await page.evaluate(measure); }
      looks += 1;
      const wrong = !m.hidden && (m.over > 2 || m.cut > 1);
      if (wrong) bad += 1;
      if (wrong || process.env.ALL) console.log(`${W} ${label}: ${wrong ? "BAD" : "ok"} ${JSON.stringify(m)}`);
      if (wrong && process.env.SHOT) await page.screenshot({ path: `${process.env.SHOT}/chatrest-${W}-${label}.png` });
    };
    await look("sent");
    //: From a grid of starts: the chooser with somewhere to be near.
    for (const [i, [fx, fy]] of [[0.95, 0.02], [0.95, 0.3], [0.95, 0.6], [0.5, 0.02], [0.5, 0.4], [0.3, 0.2]].entries()) {
      await page.evaluate(([x, y]) => { const b = document.getElementById("nm-buddy"); nmb.spot = null; placeNameMarkBuddy(b, false, [innerWidth * x, innerHeight * y]); }, [fx, fy]);
      await page.waitForTimeout(1200);
      await look(`near${i}`);
      for (const to of [0, 0.5, 1]) {
        await page.evaluate((f) => { const p = document.getElementById("chat-messages"); p.scrollTop = (p.scrollHeight - p.clientHeight) * f; }, to);
        await page.waitForTimeout(2600);
        await look(`near${i}-scroll${to}`);
      }
    }
    await browser.close();
  }
  console.log(`${bad} of ${looks} looks cover something or are cut`);
  process.exitCode = bad ? 1 : 0;
})();
