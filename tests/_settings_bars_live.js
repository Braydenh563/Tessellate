// Every Settings page's row of section tabs, measured in the running app (tests/test_settings_bars_1227.py). One JSON line.
const { boot } = require(process.env.SWEEPS + "/lib.js");
(async () => {
  const { browser, page } = await boot({ viewport: { width: 390, height: 800 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error)));
  const measure = (name) => page.evaluate((name) => {
    const nav = document.querySelector(`#settings-${name} .pane-tabs`);
    if (!nav?.getClientRects().length) return null;
    const rect = (el) => { const b = el.getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, cy: (b.top + b.bottom) / 2 }; };
    const box = rect(nav);
    const from = box.l + nav.clientLeft, to = from + nav.clientWidth;
    const words = [...nav.querySelectorAll("button:not([hidden])")].map((tab) => {
      const range = document.createRange();
      range.selectNodeContents([...tab.childNodes].find((n) => n.nodeType === 3 && n.nodeValue.trim()) || tab.querySelector("span"));
      return { ...rect(range), icon: rect(tab.querySelector("i")) };
    });
    const shown = (el) => el.getClientRects().length;
    const arrows = [...nav.parentNode.querySelectorAll(".scroll-row-arrow")].filter(shown).map(rect);
    const tools = [...nav.closest(".settings-section").querySelectorAll(":scope > .dock button")].filter(shown).map(rect)
      .filter((t) => Math.abs(t.cy - box.cy) < 16).sort((a, b) => a.l - b.l);
    const under = (a) => words.filter((w) => Math.max(w.icon.l, from) < a.r - 0.5 && Math.min(w.r, to) > a.l + 0.5).length;
    const active = nav.querySelector("button.active");
    const at = active && rect(active);
    const row = [...(arrows[1] ? [arrows[1]] : []), ...tools];
    return {
      name, top: box.t, over: nav.scrollWidth - nav.clientWidth > 1, arrows: arrows.length, faded: /fade-(start|end)/.test(nav.className),
      covered: arrows.reduce((n, a) => n + under(a), 0), underTools: tools.reduce((n, t) => n + under(t), 0),
      off: Math.max(...words.flatMap((w) => [w.cy, w.icon.cy]).concat(arrows.map((a) => a.cy), tools.map((t) => t.cy)).map((y) => Math.abs(y - box.cy))),
      inner: words.map((w) => w.l - w.icon.r), toolGaps: tools.length > 1 ? row.slice(1).map((t, i) => t.l - row[i].r) : [],
      whole: !at || (at.l >= from - 1 && at.r <= to + 1),
    };
  }, name);
  const out = { first: null, rows: {}, chosen: [] };
  await page.evaluate(() => openSettingsModal("skills"));
  await page.waitForTimeout(1500);
  out.first = await measure("skills");
  const names = await page.evaluate(() => [...document.querySelectorAll(".settings-section")].map((s) => s.id.replace("settings-", "")));
  for (const width of [390, 1100, 2560]) {
    await page.setViewportSize({ width, height: 800 });
    out.rows[width] = [];
    for (const name of names) {
      await page.evaluate((name) => openSettingsModal(name), name);
      await page.waitForTimeout(350);
      out.rows[width].push(await measure(name));
    }
  }
  await page.setViewportSize({ width: 1100, height: 800 });
  await page.evaluate(() => openSettingsModal("appearance"));
  await page.waitForTimeout(500);
  const tabs = page.locator("#settings-appearance .pane-tabs button:not([hidden])");
  for (const i of [5, 8, 2]) {
    await tabs.nth(i).evaluate((tab) => tab.click());
    await page.waitForTimeout(900);
    out.chosen.push({ i, whole: (await measure("appearance")).whole, active: await tabs.nth(i).evaluate((tab) => tab.classList.contains("active")) });
  }
  await page.setViewportSize({ width: 860, height: 800 });
  await page.waitForTimeout(600);
  out.narrowed = (await measure("appearance")).whole;
  // The left list, scrolled: its search field stays, and stays level with the row beside it.
  out.search = await page.evaluate(async () => {
    const nav = document.getElementById("settings-nav"), field = nav.querySelector(".settings-search-field");
    const top = () => field.getBoundingClientRect().top - nav.getBoundingClientRect().top;
    const row = document.querySelector("#settings-appearance .pane-tabs").getBoundingClientRect();
    const f = field.getBoundingClientRect();
    const level = (f.top + f.bottom - row.top - row.bottom) / 2;
    nav.scrollTop = 0; const rest = top();
    nav.scrollTop = 200; await new Promise((r) => requestAnimationFrame(r));
    const stuck = top(), scrolled = nav.scrollTop;
    // A row brought back into view from above comes to rest under the field, not behind it.
    const rows = [...nav.querySelectorAll("button")].filter((b) => b.getClientRects().length && b.getBoundingClientRect().bottom < field.getBoundingClientRect().bottom);
    const hidden = rows.at(-1);
    nearestScrollParent.reveal(hidden, nav);
    return { rest, stuck, scrolled, level, clear: hidden ? hidden.getBoundingClientRect().top - field.getBoundingClientRect().bottom : null };
  });
  // The names by keyboard: one Tab stop, and each key lands on a name that is whole.
  out.keys = [];
  await tabs.nth(0).focus();
  for (const key of ["ArrowRight", "ArrowRight", "End", "ArrowLeft", "Home"]) {
    await page.keyboard.press(key);
    await page.waitForTimeout(700);
    out.keys.push(await page.evaluate(() => {
      const nav = document.querySelector("#settings-appearance .pane-tabs"), names = [...nav.querySelectorAll("button:not([hidden])")];
      const a = document.activeElement.getBoundingClientRect(), n = nav.getBoundingClientRect(), from = n.left + nav.clientLeft;
      const at = names.indexOf(document.activeElement);
      return { box: [a.left, a.right, from, from + nav.clientWidth, nav.scrollLeft, nav.scrollWidth - nav.clientWidth, innerWidth].map(Math.round).join(), at: at === names.length - 1 ? "last" : at === names.length - 2 ? "last but one" : at, whole: a.left >= from - 1 && a.right <= from + nav.clientWidth + 1, stops: names.filter((b) => b.tabIndex === 0).length };
    }));
  }
  out.errors = errors;
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
