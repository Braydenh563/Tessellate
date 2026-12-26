// INBOX 443, the owner: "I also want companion transitions to be better
// even with reduced motion on". With reduced motion the companion does not
// travel: a move was a fade out where it was and a fade in where it went,
// with a moment of nothing between. Now a still copy fades out where it was
// while it fades in where it is. This boots with prefers-reduced-motion,
// sends it to a new perch (a tab change, then its own beat) and samples
// every frame for 700ms: the companion's opacity, the copy's, and their
// combined presence (1 - (1 - a)(1 - b)). Exits 1 when the presence ever
// drops under 0.75 (the old dip went to 0), or no copy was drawn.
// Env: KIND (atlas), W (1440).
const { boot, setBuddy } = require("./lib.js");

(async () => {
  const { browser, page } = await boot({ viewport: { width: Number(process.env.W || 1440), height: 900 }, reducedMotion: "reduce" });
  //: Through lib.js setBuddy: the select's change listener is in the lazy Settings bundle, so a bare change event fell on nothing.
  await setBuddy(page, process.env.KIND || "atlas");
  // The companion's code is a lazy bundle: on a loaded CI runner it can arrive after a fixed wait (nm-buddy null on ddf0bda96).
  const errs = [];
  page.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") errs.push(m.text().slice(0, 200)); });
  page.on("pageerror", (e) => errs.push(String(e).slice(0, 200)));
  page.on("requestfailed", (q) => errs.push(`failed ${q.url().slice(-80)}`));
  try {
    await page.waitForFunction(() => document.getElementById("nm-buddy") && typeof nmb !== "undefined", null, { timeout: 20000 });
  } catch (e) {
    //: CI-only timeout (5 of 5 on the stable list, never locally): say what the page held, so the cause is read, not guessed.
    const why = await page.evaluate(() => ({
      pref: prefs.get("avatar-buddy", null), look: typeof appearancePref === "function" ? appearancePref("avatar-buddy") : "?",
      nmb: typeof nmb, seed: typeof nameMarkBuddySeed, buddyEl: !!document.getElementById("nm-buddy"),
      vis: document.visibilityState, body: document.body.className.slice(0, 200),
      tab: document.querySelector(".tab-btn.active, [aria-selected=true]")?.id || "",
      scripts: [...document.scripts].map((x) => x.src.split("/").pop()).filter((x) => /avatar|atlas|buddy|compan/.test(x)),
      modal: !!document.querySelector(".modal.open, dialog[open]"),
    })).catch((x) => String(x));
    console.log(JSON.stringify({ why, errs: errs.slice(-15) }));
    throw e;
  }
  await page.waitForTimeout(3500);
  const r = await page.evaluate(async () => {
    const buddy = document.getElementById("nm-buddy");
    const from = [nmb.x, nmb.y];
    //: A move it would make on its own: the far end of the window's bar.
    const { bottom } = nameMarkBuddyLedges();
    const x = nmb.x > innerWidth / 2 ? 40 : innerWidth - 140;
    nameMarkBuddyMoveTo(buddy, { kind: "bar", pose: "stand", legs: "", x, y: bottom.top - NMB_FEET + 1, edge: { el: document.getElementById("status-bar"), type: "top", kind: "bar", y: bottom.top } });
    const samples = [];
    let ghosts = 0;
    //: This move's copy, not any copy: parked on a status-bar control, the companion steps off it within the window
    //: (moveWhy "covering a control", CI 3b1a0af28), and that second move's copy is rightly still fading.
    const mine = document.querySelector(".nmb-ghost");
    const t0 = performance.now();
    await new Promise((done) => {
      const step = () => {
        const ghost = document.querySelector(".nmb-ghost");
        if (ghost) ghosts += 1;
        const a = Number(getComputedStyle(buddy).opacity);
        const b = ghost ? Number(getComputedStyle(ghost).opacity) : 0;
        samples.push({ t: Math.round(performance.now() - t0), a, b, presence: 1 - (1 - a) * (1 - b) });
        if (performance.now() - t0 < 700) requestAnimationFrame(step);
        else done();
      };
      requestAnimationFrame(step);
    });
    return { from: from.map(Math.round), to: [nmb.x, nmb.y].map(Math.round), ghosts, own: !!mine, left: !!mine?.isConnected, min: Math.min(...samples.map((s) => s.presence)), samples: samples.filter((_, i) => i % 4 === 0) };
  });
  console.log(`moved ${r.from} -> ${r.to}; frames with a copy ${r.ghosts}; copy left after ${r.left}; lowest presence ${r.min.toFixed(2)}`);
  console.log(r.samples.map((s) => `${s.t}ms a=${s.a.toFixed(2)} b=${s.b.toFixed(2)}`).join("\n"));
  const bad = r.min < 0.75 || !r.ghosts || !r.own || r.left;
  console.log(bad ? "FAIL" : "PASS");
  process.exitCode = bad ? 1 : 0;
  await browser.close();
})();
