// The avatar builder in the running app: describe it, a costume, Shuffle, both hosts, at 1440 and 390 in the theme asked for.
//   BASE=http://127.0.0.1:8781 THEME=dark SCRATCH=<dir> node scratchpad/ui-sweeps/lookstudio.js
const { boot } = require("./lib.js");
const fs = require("fs");
const OUT = `${process.env.SCRATCH || "."}/shots`;
const THEME = process.env.THEME || "light";
let bad = 0;
const check = (name, ok, value) => {
  if (!ok) bad += 1;
  console.log(ok ? "ok  " : "FAIL", name, value ?? "");
};
(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  for (const width of [1440, 390]) {
    const { browser, page } = await boot({ width, height: 900, viewport: { width, height: 900 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    for (const [section, host, parts] of [["preferences", "profile-look", "profile-look"], ["appearance", "avatar-buddy", "avatar-buddy-look"]]) {
      if (host === "avatar-buddy") await page.evaluate(() => { const s = document.getElementById("avatar-buddy"); if (s) { s.value = "custom"; s.dispatchEvent(new Event("change", { bubbles: true })); } });
      await page.evaluate(([where, id]) => openSettingsModal(where, id), [section, `${host}-studio`]);
      await page.waitForSelector(`#${host}-studio .look-stage svg`, { state: "attached", timeout: 15000 });
      await page.evaluate((id) => { for (let d = document.getElementById(id).closest("details"); d; d = d.parentElement.closest("details")) d.open = true; }, `${host}-studio`);
      const tag = `${width}-${THEME} ${host}`;
      const style = () => page.evaluate((id) => (id === "profile-look" ? ownNameMarkStyle() : nameMarkBuddyCustom().style), host);
      const input = page.locator(`#${host}-studio-words`);
      await input.scrollIntoViewIfNeeded();
      const first = JSON.stringify(await style());
      await input.fill("Harry Potter with red hair and a lantern");
      await input.press("Enter");
      const got = await style();
      check(`${tag} described`, got.costume === "wizardpupil" && got.hairtone === "red" && got.hand === "lamp", JSON.stringify(got));
      check(`${tag} said`, true, await page.locator(`#${host}-studio .look-note`).textContent());
      const start = Date.now();
      await page.locator(`#${host}-studio .look-costume-fold > summary`).click();
      await page.waitForSelector(`#${host}-studio .look-costume-tile svg`);
      check(`${tag} shelves ms`, true, Date.now() - start);
      const tile = page.locator(`#${host}-studio [data-costume=thor]`);
      await tile.focus();
      await page.keyboard.press("Enter");
      check(`${tag} costume by key`, (await style()).costume === "thor" && (await tile.getAttribute("aria-pressed")) === "true");
      check(`${tag} focus stays`, await page.evaluate(() => document.activeElement?.dataset?.costume === "thor"));
      const shuffle = page.locator(`#${host}-shuffle`);
      if (await shuffle.isVisible()) await shuffle.click();
      const shuffled = await style();
      check(`${tag} shuffle keeps`, shuffled.costume === "thor" && shuffled.set === "fresh", JSON.stringify(shuffled));
      //: Words change only what they name; "no" takes off; Undo goes back a step at a time and keeps what was picked since.
      await input.fill("blue eyes, no hat");
      await input.press("Enter");
      const spoken = await style();
      check(`${tag} words keep the rest`, spoken.costume === "thor" && spoken.set === "fresh" && spoken.eyetone === "blue" && spoken.hat === "none", JSON.stringify(spoken));
      const undo = page.locator(`#${host}-studio .look-describe button`, { hasText: "Undo" });
      await undo.click();
      check(`${tag} undo`, JSON.stringify(await style()) === JSON.stringify(shuffled), JSON.stringify(await style()));
      while (await undo.isVisible()) await undo.click();
      check(`${tag} undone to the start`, JSON.stringify(await style()) === first && (await page.evaluate(() => document.activeElement?.id)) === `${host}-studio-words`, JSON.stringify(await style()));
      if ((await style()).costume !== "thor") await tile.click();
      check(`${tag} picker follows`, (await page.evaluate((id) => document.getElementById(id)?.value, `${parts}-costume`)) === "thor");
      const wide = await page.evaluate((id) => {
        const box = document.getElementById(id);
        const small = [...box.querySelectorAll("button, summary, input")].map((b) => b.getBoundingClientRect()).filter((r) => r.width && r.height < 24).length;
        const tiles = [...box.querySelectorAll(".look-costume-tile")].map((t) => [t.getBoundingClientRect(), t.querySelector("svg").getBoundingClientRect(), t.scrollWidth - t.clientWidth]);
        const spill = tiles.filter(([t, s, over]) => s.top < t.top || s.bottom > t.bottom || over > 0).length;
        const props = [...box.querySelectorAll("svg .nmp")].filter((p) => getComputedStyle(p).opacity !== "0" && getComputedStyle(p).display !== "none").length;
        return { spill, props, over: box.scrollWidth - box.clientWidth, small, tiles: box.querySelectorAll(".look-costume-tile").length };
      }, `${host}-studio`);
      check(`${tag} fits`, wide.over <= 0 && !wide.small && !wide.spill && !wide.props && wide.tiles > 40, JSON.stringify(wide));
      await page.locator(`#${host}-studio`).evaluate((node) => node.scrollIntoView({ block: "start" }));
      await page.screenshot({ path: `${OUT}/look-${host}-${width}-${THEME}.png` });
      await page.evaluate((id) => { document.querySelector(`#${id}-studio .look-costume-fold`).open = false; const f = document.getElementById(`${id}-parts`).closest("details"); f.open = true; f.scrollIntoView(); }, host);
      await page.screenshot({ path: `${OUT}/parts-${host}-${width}-${THEME}.png` });
    }
    check(`${width} page errors`, !errors.length, errors.slice(0, 3).join(" | "));
    await browser.close();
  }
  process.exit(bad ? 1 : 0);
})();
