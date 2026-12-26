// "More colours" previews while choosing and chooses once, when the picker closes; Escape leaves the row exactly as
// it was (L-ui-modernisation-8501). usage: BASE=... node colourmore.js
// `PHONE=1`: the picker as a phone's sheet instead. What is coloured stays in view; Cancel, Done, a tap outside and Back
// close the picker and nothing else; a later Back closes Settings as before.
const lib = require("./lib.js");
const W = (p, ms) => p.waitForTimeout(ms);
const press = async (page, sel) => { await page.waitForSelector(sel, { state: "attached", timeout: 6000 }); await page.focus(sel); await page.keyboard.press("Enter"); await W(page, 700); };
const picker = ".colour-picker:not(.hidden)";
const state = (page) => page.evaluate(() => ({
  sheet: !!document.querySelector(".swatch-card"),
  picker: !!document.querySelector(".colour-picker:not(.hidden)"),
  checked: [...document.querySelectorAll(".swatch-card [role=radio][aria-checked=true]")].map((b) => b.getAttribute("aria-label")),
  swatches: document.querySelectorAll(".swatch-card [role=radio]").length,
}));
const arrow = async (page) => { await page.focus(`${picker} .colour-area`); await page.keyboard.press("Shift+ArrowDown"); await W(page, 600); };
let bad = 0;
const check = (name, ok, got) => { if (!ok) bad++; console.log(ok ? "ok  " : "BAD ", name, ok ? "" : JSON.stringify(got)); };

async function phone() {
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
}

async function desk() {
  const { browser, page } = await lib.boot({ viewport: { width: 1440, height: 900 } });
  const sent = [];
  page.on("request", (r) => { if (["PATCH", "POST", "PUT"].includes(r.method()) && /\/(note-types|categories|documents)/.test(r.url())) sent.push(`${r.method()} ${r.url().split("/").slice(-2).join("/")}`); });
  await page.evaluate(async () => {
    await apiJson("/note-types", { method: "POST", body: JSON.stringify({ name: "More type" }) }).catch(() => {});
    await ensureModule("categories"); await openNoteTypesSheet();
  });
  await W(page, 900);
  await page.getByRole("button", { name: "Actions for More type" }).click(); await W(page, 400);
  await page.getByRole("menuitem", { name: "Colour…" }).click(); await W(page, 600);
  sent.length = 0;
  let before = await state(page);
  await press(page, ".swatch-card .swatch-more");
  await arrow(page);
  let now = await state(page);
  check("note type: an arrow keeps sheet and picker, sends nothing", now.sheet && now.picker && !sent.length, { now, sent });
  await page.keyboard.press("Escape"); await W(page, 700);
  now = await state(page);
  check("note type: Escape leaves the row as it was, sends nothing", !sent.length && JSON.stringify([now.checked, now.swatches, now.sheet]) === JSON.stringify([before.checked, before.swatches, true]), { before, now, sent });
  await press(page, ".swatch-card .swatch-more");
  await arrow(page);
  await page.evaluate(() => closeActionMenus()); await W(page, 900);
  check("note type: closing the picker chooses once", sent.length === 1, sent);
  await page.keyboard.press("Escape"); await W(page, 600);

  await page.evaluate(() => { openCategoryLook([]); }); await W(page, 900);
  before = await state(page); sent.length = 0;
  await press(page, ".swatch-card .swatch-more");
  await arrow(page);
  await page.keyboard.press("Escape"); await W(page, 700);
  now = await state(page);
  check("new category: Escape returns to Automatic alone", JSON.stringify(now.checked) === JSON.stringify(before.checked) && now.swatches === before.swatches, { before, now });
  await page.fill(".swatch-card input[type=text]", "More cat");
  await page.click(".swatch-card .confirm-actions button:last-child"); await W(page, 900);
  const made = await page.evaluate(async () => (await apiJson("/categories")).find((c) => c.name === "More cat"));
  check("new category: Create after Escape stores no colour", made && !made.colour, made);
  await page.evaluate(async () => { await openSettingsModal("appearance"); }); await W(page, 1400);
  await page.evaluate(() => { const el = document.querySelector("#accent-custom"); for (let p = el; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true; });
  await press(page, "#accent-custom");
  let out = 0;
  for (let i = 0; i < 70; i++) {
    await page.keyboard.press(i < 35 ? "Tab" : "Shift+Tab");
    if (!(await page.evaluate(() => document.querySelector(".colour-picker:not(.hidden)")?.contains(document.activeElement)))) out++;
  }
  check("Tab and Shift Tab stay in the open picker", !out, out);
  await browser.close();
  process.exit(bad ? 1 : 0);
}

(process.env.PHONE ? phone : desk)();
