// Companion event lag (L-ui-modernisation-367): Event Timing (durationThreshold 16), max per action,
// median of N, at 4x CPU, companion off against Atlas with the full figure pinned (the lite set and the
// shed are cleared every 200 ms). Actions: a pointer pass across the companion (17 moves, 32 px apart)
// and a dashboard visit then a pointer over a button and out (pointerout). Prints the style recalc ms
// (CDP Performance.getMetrics) beside each. Knobs: KINDS (off,atlas), N (5), PAUSE=<regex> pauses the
// running animations whose name or target class matches (what a loop costs), WHY=1 prints the
// long-animation-frame entries under the worst event.
//
//   BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/companionlag.js
const { boot, setBuddy } = require("./lib.js");
const KINDS = (process.env.KINDS || "off,atlas").split(",");
const N = Number(process.env.N || 5);
const OBS = () => { window.__loaf = []; try { new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__loaf.push({ s: e.startTime, d: e.duration, block: e.blockingDuration, render: e.renderStart ? e.startTime + e.duration - e.renderStart : 0, sl: e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0, scripts: e.scripts.map((x) => [Math.round(x.duration), x.invoker, String(x.sourceFunctionName || ""), Math.round(x.forcedStyleAndLayoutDuration)]).filter((x) => x[0] > 3) }); }).observe({ type: "long-animation-frame" }); } catch (e) {} window.__ev = []; try { new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__ev.push({ n: e.name, d: e.duration, s: e.startTime }); }).observe({ type: "event", buffered: false, durationThreshold: 16 }); } catch (e) {} };
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };
(async () => {
  const where = [1340, 760];
  const out = {};
  for (const kind of KINDS) {
    const { browser, ctx, page } = await boot({ viewport: { width: 1440, height: 900 } });
    await setBuddy(page, kind);
    await page.evaluate(() => document.getElementById("tab-btn-dashboard")?.click());
    await page.waitForTimeout(6000);
    await page.evaluate(OBS); page.on("console", (m) => { if (m.text().startsWith("WORST")) console.log(m.text().slice(0, 700)); }); if (process.env.WHY) await page.evaluate(() => { window.__why = 1; });  await page.evaluate((r) => { window.__pause = r; }, process.env.PAUSE || "");
    await page.evaluate(() => { setInterval(() => { document.documentElement.removeAttribute("data-atlas-lite"); if (window.atlasTailCalm) atlasTailCalm.rest.shed = false; const re = window.__pause; if (re) for (const a of document.getAnimations()) { const t = a.effect && a.effect.target; const k = (a.animationName || "") + " " + (t && t.getAttribute ? t.getAttribute("class") || "" : ""); if (a.playState === "running" && new RegExp(re).test(k)) a.pause(); } }, 100); });
    const cdp = await ctx.newCDPSession(page);
    await cdp.send("Performance.enable");
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    const rs = async () => { const m = (await cdp.send("Performance.getMetrics")).metrics; return m.find((x) => x.name === "RecalcStyleDuration").value * 1000; };
    const take = () => page.evaluate(() => { const e = window.__ev.splice(0); const lo = window.__loaf.splice(0); const w = e.reduce((a, b) => (b.d > a.d ? b : a), { d: 0 }); if (window.__why && w.d) { const f = lo.filter((x) => x.s + x.d >= w.s - 1 && x.s <= w.s + w.d); console.log("WORST " + w.n + " " + Math.round(w.d) + " :: " + JSON.stringify(f.map((x) => ({ d: Math.round(x.d), render: Math.round(x.render), sl: Math.round(x.sl), sc: x.scripts.slice(0, 4) })))); } return w.d; });
    const res = { pass: [], out: [], passRs: [], outRs: [] };
    for (let i = 0; i < N; i += 1) {
      // companion pass
      const b = await page.evaluate(() => { const el = document.querySelector("#nm-buddy .nm-buddy-face") || document.getElementById("nm-buddy"); if (!el) return null; const r = el.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
      const [cx, cy] = b || where;
      await page.mouse.move(cx - 260, cy - 10); await page.waitForTimeout(800); await take();
      let r0 = await rs();
      for (let s = 0; s <= 16; s += 1) { await page.mouse.move(cx - 260 + s * 32, cy - 10 + (s % 2) * 6); await page.waitForTimeout(40); }
      await page.waitForTimeout(500);
      res.pass.push(await take()); res.passRs.push(Math.round(await rs() - r0));
      // dash pointerout: a fresh dashboard visit, then over a card and out
      await page.evaluate(() => document.getElementById("tab-btn-notes")?.click()); await page.waitForTimeout(600);
      await page.evaluate(() => document.getElementById("tab-btn-dashboard")?.click()); await page.waitForTimeout(1500);
      const c = await page.evaluate(() => { const el = [...document.querySelectorAll("#dashboard-view button, #dashboard-view a, #view-dashboard button, main button")].find((x) => { const r = x.getBoundingClientRect(); return r.width > 20 && r.height > 10 && r.y > 80 && r.y < 700 && r.x < 1100; }); if (!el) return null; const r = el.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
      if (c) { await page.mouse.move(c[0], c[1]); await page.waitForTimeout(300); await take(); r0 = await rs(); await page.mouse.move(c[0], c[1] + 120, { steps: 3 }); await page.waitForTimeout(400); res.out.push(await take()); res.outRs.push(Math.round(await rs() - r0)); }
    }
    out[kind] = { pass: med(res.pass), out: med(res.out), raw: res };
    console.log(kind, JSON.stringify(out[kind]));
    await browser.close();
  }
  if (out.off && out.atlas) console.log(`RESULT pass +${out.atlas.pass - out.off.pass} out +${out.atlas.out - out.off.out}`);
})();
