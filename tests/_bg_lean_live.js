// The picture behind the page leans from the mouse, near more than far (tests/test_bg_lean_9000.py): hills by where their
// ridges are on the canvas, a scene by where its camera is while it draws.
const { boot } = require(process.env.SWEEPS + "/lib.js");

(async () => {
  const { browser, page } = await boot();
  await page.setViewportSize({ width: 1280, height: 800 });
  const style = (name, more = {}) => page.evaluate(async ([name, more]) => {
    for (const [key, value] of Object.entries({ bgArt: "on", "bg-style": name, "bg-motion": "moving", "bg-turn": "never", "bg-lean": "on", ...more })) prefs.set(key, value);
    startBgArt();
  }, [name, more]);
  //: How far each height of the picture has slid from the one kept: the shift at which the two rows differ least.
  const keep = () => page.evaluate(() => { const c = document.getElementById("bg-art-canvas"); window.keptArt = c.getContext("2d").getImageData(0, 0, c.width, c.height); });
  const slid = () => page.evaluate(() => {
    const c = document.getElementById("bg-art-canvas");
    const [a, b] = [window.keptArt, c.getContext("2d").getImageData(0, 0, c.width, c.height)];
    //: Where the ridge is dark at each column of a row's band: the top edge of the firs (near) or of the paler hill (far).
    const row = (d, y) => Array.from({ length: c.width }, (_, x) => d.data[(y * c.width + x) * 4 + 1]);
    const best = (from, to) => {
      let [least, at] = [Infinity, 0];
      for (let s = -24; s <= 24; s += 1) {
        let sum = 0;
        for (let y = from; y < to; y += 2) { const [p, q] = [row(a, y), row(b, y)]; for (let x = 30; x < c.width - 30; x += 1) sum += Math.abs(q[x + s] - p[x]); }
        if (sum < least) [least, at] = [sum, s];
      }
      return at * innerWidth / c.width;
    };
    const h = c.height;
    return { far: best(Math.round(h * 0.6), Math.round(h * 0.63)), near: best(Math.round(h * 0.88), Math.round(h * 0.95)), lean: BgArtKit.parallax.x };
  });
  const out = {};
  const settle = () => page.waitForTimeout(2600);
  await page.mouse.move(640, 400);
  await style("dusk");
  await page.waitForFunction(() => document.getElementById("bg-art-canvas"));
  await settle();
  await keep();
  await page.mouse.move(1270, 400);
  await settle();
  out.right = await slid();
  await page.evaluate(() => openAppearancePanel());
  await page.waitForFunction(() => document.getElementById("bg-lean"));
  await page.evaluate(async () => { await ensureModule("settingsAppearance").catch(() => 0); document.getElementById("bg-lean").click(); });
  out.off = await page.evaluate(() => prefs.get("bg-lean", null));
  await settle();
  await page.mouse.move(20, 400);
  await settle();
  out.level = (await slid()).lean;
  out.calm = await page.evaluate(() => {
    prefs.set("bg-lean", "on");
    const usual = BgArtKit.parallax.allowed();
    const real = window.reducedMotionWanted;
    window.reducedMotionWanted = () => true;
    const less = BgArtKit.parallax.allowed();
    window.reducedMotionWanted = real;
    return [usual, less];
  });

  //: The long pause of Contour lines, whose two sheets take turns: the picture kept is the one in view, not both. The page's
  //: long waits are cut short for it.
  await style("contours");
  await page.waitForTimeout(2500);
  out.frozen = await page.evaluate(async () => {
    const lit = (c) => { const { data } = c.getContext("2d").getImageData(0, 0, c.width, c.height); let n = 0; for (let i = 3; i < data.length; i += 4) if (data[i] > 12) n += 1; return n; };
    const found = [];
    const real = [window.setTimeout.bind(window), HTMLCanvasElement.prototype.toBlob];
    HTMLCanvasElement.prototype.toBlob = function kept(...given) { found.push([lit(this), ...[...document.querySelectorAll("canvas.bg-art-canvas")].filter((c) => c.style.opacity !== "0").map(lit)]); return real[1].apply(this, given); };
    window.setTimeout = (go, ms, ...more) => real[0](go, ms > 2000 ? 60 : ms, ...more);
    window.dispatchEvent(new Event("blur"));
    await new Promise((go) => real[0](go, 600));
    const now = performance.now.bind(performance);
    performance.now = () => now() + 60000;
    for (let i = 0; i < 60 && !found.length; i += 1) await new Promise((go) => real[0](go, 100));
    [window.setTimeout, HTMLCanvasElement.prototype.toBlob] = real;
    delete performance.now;
    window.dispatchEvent(new Event("focus"));
    return found[0] || null;
  });

  //: A scene, on the page itself so that its camera can be read while it draws.
  await page.evaluate(async () => {
    window.Worker = undefined;
    await screensaverDo("fetch", "night");
    const real = screensaverScene.behind;
    screensaverScene.behind = (...given) => (window.heldScene = real(...given));
  });
  await page.mouse.move(640, 400);
  await style("night");
  await page.waitForFunction(() => window.heldScene?.kit.place && document.querySelector(".bg-art-layer[data-read]"), null, { timeout: 60000 });
  out.scene = await page.evaluate(async () => {
    const { kit } = window.heldScene;
    const { frame } = kit.place;
    const wait = (ms) => new Promise((go) => setTimeout(go, ms));
    const drawn = [];
    kit.place.frame = (k, ...more) => { drawn.push(k.cam.x); return frame(k, ...more); };
    const move = (x) => window.dispatchEvent(new PointerEvent("pointermove", { clientX: x, clientY: 300, pointerType: "mouse" }));
    move(innerWidth);
    await wait(3500);
    const right = drawn.at(-1) - kit.cam.x;
    move(0);
    await wait(3500);
    const left = drawn.at(-1) - kit.cam.x;
    window.dispatchEvent(new PointerEvent("pointermove", { clientX: innerWidth, clientY: 300, pointerType: "touch" }));
    await wait(1500);
    const touch = drawn.at(-1) - kit.cam.x;
    //: The switch, with the mouse where it was: the scene hears it too.
    prefs.set("bg-lean", "off");
    BgArtKit.parallax.level();
    await wait(3500);
    return { right, left, touch, level: drawn.at(-1) - kit.cam.x };
  });
  console.log(`JSON:${JSON.stringify(out)}`);
  await browser.close();
})();
