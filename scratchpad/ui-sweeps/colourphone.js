// The picker as a phone's sheet: what is coloured stays in view; Cancel, Done, a tap outside and Back close the
// picker and nothing else; a later Back closes Settings as before. usage: BASE=... node colourphone.js
process.env.THEME ||= "dark";
const lib = require("./lib.js");
const W = (p, ms) => p.waitForTimeout(ms);
(async () => {
  const { browser, page } = await lib.boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const errors = []; page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));
  await page.evaluate(async () => { await openSettingsModal("appearance"); }); await W(page, 1400);
  const reveal = () => page.evaluate(() => { const el = document.querySelector("#accent-custom"); for (let p = el; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true; el.scrollIntoView({ block: "end" }); });
  const st = () => page.evaluate(() => { const m = document.querySelector(".colour-picker:not(.hidden)"); const r = m?.getBoundingClientRect(); const o = document.querySelector("#accent-custom").getBoundingClientRect(); const s = document.getElementById("settings-modal"); return { picker: !!m, top: r && Math.round(r.top), h: r && Math.round(r.height), maxh: m && getComputedStyle(m).maxHeight, openerBottom: Math.round(o.bottom), settings: !s.classList.contains("hidden"), kept: localStorage.getItem("accent-custom"), hash: location.hash, ends: m && [...m.querySelectorAll(".colour-ends button")].map((b) => b.textContent + ":" + Math.round(b.getBoundingClientRect().bottom)) }; });
  const open = async () => { await reveal(); await page.tap("#accent-custom"); await W(page, 900); };
  const type = async (hex) => { await page.fill(".colour-picker:not(.hidden) .colour-hex input", hex); await page.press(".colour-picker:not(.hidden) .colour-hex input", "Tab"); await W(page, 300); };
  await open(); console.log("open", JSON.stringify(await st()));
  await type("#b0432f"); await page.tap(".colour-cancel"); await W(page, 900); console.log("cancel", JSON.stringify(await st()));
  await open(); await type("#7a3fb0"); await page.tap(".colour-done"); await W(page, 900); console.log("done", JSON.stringify(await st()));
  await open(); await page.touchscreen.tap(195, 60); await W(page, 900); console.log("outside", JSON.stringify(await st()));
  await open(); await page.goBack(); await W(page, 1200); console.log("back", JSON.stringify(await st()));
  await open(); await page.tap(".colour-done"); await W(page, 900); console.log("done2", JSON.stringify(await st()));
  await page.goBack(); await W(page, 1500); console.log("back again (Settings)", JSON.stringify(await st()));
  console.log("errors", errors);
  await browser.close();
})();
