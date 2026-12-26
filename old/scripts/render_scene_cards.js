// The pictures on the scene cards of Settings (Animated background, Screensaver), drawn once here and shipped, so a card
// costs an image instead of the scene's own code, its shaders and a frame of it (the owner, 2026-12-24).
//
//     BASE=http://127.0.0.1:8781 PASSWORD=... NODE_PATH=$(npm root -g) node scripts/render_scene_cards.js [scene ...]
//
// Needs a running app and Playwright. Writes frontend/img/scenes/<scene>-<hour>.webp, 320 by 180. Run it again
// for a scene whose look has changed; tests/test_scene_cards_1224.py names any that is missing.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const OUT = path.join(__dirname, "..", "frontend", "img", "scenes");

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(process.env.BASE, { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#lock-password", { timeout: 30000 });
  await page.waitForTimeout(800);
  await page.fill("#lock-password", process.env.PASSWORD);
  await page.click("#lock-submit");
  await page.waitForFunction(() => typeof screensaverDo === "function" || typeof ensureModule === "function");
  await page.waitForTimeout(2000);
  await page.evaluate(() => ensureModule("screensaver"));
  await page.waitForFunction(() => typeof screensaverDo === "function" && window.screensaverScenes);
  const places = await page.evaluate(() => screensaverScenes.filter((one) => one.group !== "saver").map((one) => one.id));
  const wanted = process.argv.slice(2);
  fs.mkdirSync(OUT, { recursive: true });
  for (const id of places.filter((one) => !wanted.length || wanted.includes(one))) {
    for (const hour of ["dawn", "day", "dusk", "night"]) {
      const data = await page.evaluate(async ([scene, at]) => {
        await screensaverDo("fetch", scene);
        const canvas = Object.assign(document.createElement("canvas"), { width: 320, height: 180 });
        await screensaverScene.picture(canvas, scene, { hour: at, sky: scene === "night" ? "clear" : "fair" });
        return canvas.toDataURL("image/webp", 0.82);
      }, [id, hour]);
      const bytes = Buffer.from(data.split(",")[1], "base64");
      fs.writeFileSync(path.join(OUT, `${id}-${hour}.webp`), bytes);
      console.log(id, hour, bytes.length);
    }
  }
  await browser.close();
})();
