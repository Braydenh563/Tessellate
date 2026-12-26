// doingends.js: each of the generated companions' doings, played to its natural end, lets go without a snap (L-general-8500).
// node scratchpad/ui-sweeps/doingends.js   (BASE as lib.js, OWN=human, ACTS=a,b); about 50 s for all. Every animation is moved on to the
// act's last 60 ms, the act is ended as the app ends it, and the most any limb or the body moves in the frame it lets go is
// read. Exit 1 when that is over 7 px.
const { boot } = require("./lib.js");
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  await page.evaluate(async (own) => {
    await ensureModule("characters");
    setOwnNameMarkStyle({ kind: own });
    prefs.set("avatar-buddy", "me");
    syncNameMarkBuddy();
  }, process.env.OWN || "human");
  await page.waitForSelector("#nm-buddy .nm-figure", { timeout: 15000 });
  await page.evaluate(() => {
    clearTimeout(nmb.timer);
    nameMarkBuddyRide(null, 700, 420);
    nameMarkBuddyMoveTo(document.getElementById("nm-buddy"), { kind: "card", pose: "stand", legs: "", x: 700, y: 420 }, true);
    nmb.pinned = true;
    lazyScript("/css/companion-doings-lazy.css");
    lazyScript("/js/avatars-doings.js");
  });
  await page.waitForTimeout(2500);
  const acts = process.env.ACTS ? process.env.ACTS.split(",") : await page.evaluate(() => Object.keys(nmb.doings.acts));
  let bad = 0;
  for (const act of acts) {
    const got = await page.evaluate((name) => new Promise((done) => {
      const buddy = document.getElementById("nm-buddy");
      nameMarkBuddyAct("");
      setTimeout(() => {
        nameMarkBuddyAct(name);
        const ms = (NAME_MARK_BUDDY_ACTS[name] || {}).ms || 1500;
        const boxes = () => [...buddy.querySelectorAll(".nmb-arm, .nm-buddy-char, .nm-buddy-head, .nmb-leg")].map((el) => { const b = el.getBoundingClientRect(); return [el, b.left, b.top, b.width, b.height]; });
        setTimeout(() => {
          for (const a of buddy.getAnimations({ subtree: true })) if (/^nmd-/.test(a.animationName || "")) a.currentTime = ms - 60;
          requestAnimationFrame(() => requestAnimationFrame(() => nmb.afterLayout(() => {
            const was = boxes();
            const seen = buddy.classList.contains(`nmb-act-${name}`);
            nameMarkBuddyAct("");
            requestAnimationFrame(() => {
              const now = boxes();
              let most = 0; let who = "";
              was.forEach(([el, ...v], i) => { if (now[i]?.[0] !== el || !v[2] || getComputedStyle(el).opacity === "0") return; v.forEach((x, k) => { const d = Math.abs(x - now[i][k + 1]); if (d > most) { most = d; who = el.getAttribute("class"); } }); });
              done({ seen, most: +most.toFixed(1), who });
            });
          })));
        }, 500);
      }, 500);
    }), act);
    const ok = got.seen && got.most <= 7;
    if (!ok) bad += 1;
    console.log(ok ? "ok  " : "BAD ", act, JSON.stringify(got));
  }
  console.log(bad ? `FAIL ${bad}` : "PASS");
  await browser.close();
  process.exitCode = bad ? 1 : 0;
})();
