// W34: "Chat Sources rows extend to the right" (INBOX 1712). Asks Chat a question over notes with very long
// titles and unbroken words, opens the Sources panel and measures every card against its container.
// BASE=http://127.0.0.1:8785 FAKE=<fake_answer_server url, optional> node w34-chat-sources.js
const { fakeAnswerer } = require("./lib.js");
const { run } = require("./w34-common.js");
(async () => {
  const FAKE = await fakeAnswerer();
  await run("chat-sources", async (page, ok, w) => {
    await page.waitForTimeout(3000);
    await page.evaluate(async (base) => {
      const have = await apiJson("/entries").catch(() => []);
      if (!(have.length || have.entries?.length)) {
        const long = "Supercalifragilisticexpialidocious".repeat(3);
        const texts = [`${long} sourdough starter fed with rye flour every morning at seven`,
          "Sourdough starter notes: " + "very long descriptive title words ".repeat(6) + " rye flour",
          "Hiking boots need resoling before the Snowdon trip in October, starter of sourdough aside"];
        for (const content of texts) await apiJson("/entries", { method: "POST", body: JSON.stringify({ content, category: "General" }) });
      }
      await api("/models/provider", { method: "POST", body: JSON.stringify({ provider: "openai", base_url: base }) });
      await api("/models/chat-model", { method: "POST", body: JSON.stringify({ name: "fake-answerer" }) }).catch(() => null);
    }, FAKE);
    await page.evaluate(() => switchTab("chat"));
    await page.waitForTimeout(1500);
    await page.fill("#chat-input", "What do my notes say about the sourdough starter and rye flour?");
    await page.click("#chat-send");
    await page.waitForSelector(".chat-sources", { timeout: 40000 }).catch(() => {});
    await page.waitForSelector("#chat-send:not(.hidden)", { timeout: 40000 }).catch(() => {});
    await page.waitForTimeout(2500);
    const n = await page.evaluate(() => document.querySelectorAll(".chat-sources").length);
    ok("a Sources panel was drawn", n > 0, `${n} panels`);
    if (!n) return;
    await page.evaluate(() => (() => { const d = document.querySelector(".chat-sources"); const chip = [...document.querySelectorAll(".answer-foot-chip")].find((c) => (c.getAttribute("aria-controls") || "").split(" ").includes(d.id)); if (chip) chip.click(); d.open = true; })());
    await page.waitForTimeout(800);
    const dbg = await page.evaluate(() => { const d = document.querySelector(".chat-sources"); const g = d.querySelector(".chat-sources-grid"); return { open: d.open, g: g && g.getBoundingClientRect().width, kids: g && g.children.length, tag: g && g.firstElementChild.tagName }; });
    ok("panel opens", dbg.open && dbg.g > 0, JSON.stringify(dbg));
    const m = await page.evaluate(() => {
      const out = [];
      const vw = document.documentElement.clientWidth;
      for (const d of document.querySelectorAll(".chat-sources")) {
        const body = d.getBoundingClientRect();
        for (const c of d.querySelectorAll(".chat-sources-grid > *, .chat-sources-list > *")) {
          const r = c.getBoundingClientRect();
          out.push({ right: Math.round(r.right), bodyRight: Math.round(body.right), w: Math.round(r.width), over: Math.round(r.right - body.right), sw: c.scrollWidth - c.clientWidth });
        }
      }
      return { vw, scrollW: document.documentElement.scrollWidth, cards: out };
    });
    ok("cards present", m.cards.length > 0, `${m.cards.length} cards`);
    const worst = Math.max(0, ...m.cards.map((c) => c.over));
    ok("no card past the panel's right edge", worst <= 1, `worst overshoot ${worst}px, widths ${m.cards.map((c) => c.w).join("/")}`);
    ok("no card clips its own text sideways", Math.max(0, ...m.cards.map((c) => c.sw)) <= 1, `max scrollW-clientW ${Math.max(0, ...m.cards.map((c) => c.sw))}`);
    ok("page has no horizontal scroll", m.scrollW <= m.vw + 1, `scrollWidth ${m.scrollW} vs ${m.vw}`);
  });
})();
