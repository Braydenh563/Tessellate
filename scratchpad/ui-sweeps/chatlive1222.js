// chatlive1222.js: four things the owner hit live in Chat on 2026-12-22, measured.
//   SCRATCH=<dir> BASE=http://127.0.0.1:8781 node scratchpad/ui-sweeps/chatlive1222.js
const { boot } = require("./lib.js");
(async () => {
  const got = await boot({ viewport: { width: 1440, height: 900 } });
  const page = got.page || got;
  const bad = [];
  const say = (name, ok, detail) => { console.log(ok ? "ok  " : "FAIL", name, detail); if (!ok) bad.push(name); };
  await page.evaluate(() => switchTab("chat"));
  await page.waitForSelector("#chat-voice-pill");
  await page.waitForTimeout(1200);
  const width = () => page.evaluate(() => document.getElementById("chat-voice-pill").offsetWidth);
  const was = await width();
  for (let i = 0; i < 3; i += 1) {
    await page.evaluate(() => document.getElementById("chat-voice-pill").click());
    await page.waitForTimeout(250);
  }
  say("the voice pill keeps its size", (await width()) === was, `${was} then ${await width()}`);
  await page.keyboard.press("Escape");
  await page.locator("#chat-emoji").click();
  await page.waitForTimeout(1200);
  const foot = await page.evaluate(() => Math.round(document.querySelector(".icon-picker").getBoundingClientRect().bottom));
  say("the emoji panel is inside the window", foot <= 900, `bottom ${foot} of 900`);
  await page.keyboard.press("Escape");
  await page.evaluate(() => { document.querySelectorAll(".toast").forEach((n) => dismissToast(n)); toast("Persona changed to Coach."); });
  await page.waitForTimeout(900);
  const [toastFoot, dockTop] = await page.evaluate(() => [
    Math.max(...[...document.querySelectorAll("#toast-box .toast")].map((t) => t.getBoundingClientRect().bottom)),
    document.querySelector("#tab-chat .chat-dock").getBoundingClientRect().top,
  ].map(Math.round));
  say("a toast stands above the composer", toastFoot <= dockTop, `${toastFoot} against ${dockTop}`);
  await page.evaluate(async () => { await ensureModule("companionMenu"); openNameMarkViewer("Atlas"); });
  await page.waitForTimeout(700);
  const top = await page.evaluate(() => document.querySelector(".nm-viewer-card").getBoundingClientRect().top);
  await page.mouse.move(720, top - 3);
  await page.waitForTimeout(80);
  await page.mouse.move(720, top + 60, { steps: 3 });
  await page.waitForTimeout(80);
  const cursor = await page.evaluate(() => getComputedStyle(document.querySelector(".modal-overlay.nm-viewer")).cursor);
  say("the resize cursor stays at the edge", !/resize/.test(cursor), cursor);
  process.exit(bad.length ? 1 : 0);
})();
