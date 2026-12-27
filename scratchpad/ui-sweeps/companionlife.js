// companionlife.js: a generated companion's small moves, tricks, rides and walks in the running app (L-general-8500).
// node scratchpad/ui-sweeps/companionlife.js   (BASE, THEME, W as lib.js); about 50 s. Prints one line a check, exit 1 on a failure.
const { boot } = require("./lib.js");
(async () => {
  const width = Number(process.env.W || 1440);
  const { browser, page } = await boot({ viewport: { width, height: 844 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  let bad = 0;
  const say = (ok, what) => { if (!ok) bad += 1; console.log(ok ? "ok  " : "FAIL", what); };
  await page.evaluate(async () => {
    prefs.set("avatar-buddy", "me");
    await ensureModule("characters");
    setOwnNameMarkStyle({ kind: "cat" });
    syncNameMarkBuddy();
    await ensureModule("companionMenu");
    await ensureModule("companionMicro");
  });
  await page.waitForSelector("#nm-buddy .nm-figure", { timeout: 15000 });
  await page.waitForTimeout(1200);
  await page.evaluate(() => {
    window.__seen = [];
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (frames, how) {
      if (this.closest?.("#nm-buddy")) __seen.push([Math.round(performance.now()), this.getAttribute("class") || this.tagName, Object.keys(frames.at?.(0) || {})[0]]);
      return animate.call(this, frames, how);
    };
  });
  for (let i = 0; i < 30; i += 1) {
    await page.mouse.move(100 + (i % 20) * 6, 500);
    await page.waitForTimeout(400);
  }
  const moving = await page.evaluate(() => __seen.length);
  say(moving >= 2, `small moves while you are about: ${moving} in 12 s`);
  await page.waitForTimeout(6500);
  const from = await page.evaluate(() => [window.AvatarKit.nameMarkBuddyAtRest(), performance.now()]);
  await page.waitForTimeout(5000);
  const late = await page.evaluate((at) => __seen.filter(([t]) => t > at), from[1]);
  say(from[0] && !late.length, `at rest with nobody about: ${JSON.stringify(late).slice(0, 200)}`);
  const trick = await page.evaluate(async () => {
    const was = nmb.micro.trick();
    const drawn = document.querySelectorAll("#nm-buddy .nmb-trick").length;
    await new Promise((r) => setTimeout(r, 3600));
    return [was?.name, drawn, document.querySelectorAll("#nm-buddy .nmb-trick").length];
  });
  say(trick[1] > 0 && trick[2] === 0, `a trick draws and clears: ${trick}`);
  //: Each ride: where the figure is on every frame, and that ride and figure end where they should with nothing left.
  const rides = width < 700 ? ["broom", "board"] : ["broom", "wave", "pogo", "umbrella"];
  for (const name of rides) {
    const got = await page.evaluate(async (name) => {
      const buddy = document.getElementById("nm-buddy");
      const size = Math.min(420, innerWidth - 120);
      const dx = nmb.x > innerWidth / 2 ? -size : size;
      nmb.rideForce = name;
      nmb.poseWas = nmb.pose;
      nmb.travelPlay(buddy, dx, 0, 64, false, { x: nmb.x + dx, y: nmb.y }, "ride");
      const ms = nmb.anim.effect.getTiming().duration;
      const end = performance.now() + ms + 700;
      let most = 0;
      let apart = 0;
      let last = null;
      while (performance.now() < end) {
        await new Promise(requestAnimationFrame);
        const at = performance.now();
        const b = buddy.getBoundingClientRect();
        const step = last && at - last[1] < 25 ? Math.abs(b.x - last[0]) : 0;
        most = Math.max(most, step);
        const fx = document.querySelector(".nmb-ride");
        const u = (at - (end - ms - 700)) / ms;
        if (fx && u > 0.2 && u < 0.8) apart = Math.max(apart, Math.abs(fx.getBoundingClientRect().x - b.x));
        last = [b.x, at];
      }
      return { most: Math.round(most), apart: Math.round(apart), left: document.querySelectorAll(".nmb-ride, .nmb-ride-dot").length, pose: buddy.dataset.pose === nmb.pose };
    }, name);
    say(got.most < 40 && got.apart <= 3 && !got.left && got.pose, `ride ${name}: ${JSON.stringify(got)}`);
  }
  const steps = await page.evaluate(async () => {
    const out = {};
    for (const kind of ["bunny", "penguin", "robot"]) {
      setOwnNameMarkStyle({ kind });
      document.getElementById("nm-buddy")?.remove();
      syncNameMarkBuddy();
      await new Promise((r) => setTimeout(r, 900));
      const buddy = document.getElementById("nm-buddy");
      nmb.step(buddy);
      buddy.classList.add("nmb-walking");
      out[kind] = getComputedStyle(buddy.querySelector(".nm-buddy-char")).animationName;
      buddy.classList.remove("nmb-walking");
    }
    setOwnNameMarkStyle({ kind: "" });
    return out;
  });
  say(steps.bunny === "nmb-bob-hop" && steps.penguin === "nmb-bob-waddle" && steps.robot === "nmb-bob-roll", `walks: ${JSON.stringify(steps)}`);
  say(!errors.length, `page errors: ${errors.slice(0, 3)}`);
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
