// L-documents-2081: at 390 the code tools (Snippets, Format, Assistant) are rows of the ⋯ menu,
// first after AI edit; a keyboard reaches and presses each. BASE=http://127.0.0.1:8781 node ...
const { boot } = require("./lib.js");
let bad = 0;
const ok = (n, c, d) => { if (!c) bad += 1; console.log(`${c ? "PASS" : "FAIL"}  ${n}${d === undefined ? "" : "  - " + d}`); };
(async () => {
  const fresh = async () => {
    const { browser, page } = await boot({ viewport: { width: 390, height: 844 } });
    await page.evaluate(() => switchTab("documents")); await page.waitForTimeout(2000);
    await page.evaluate(async () => {
      const d = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: "a.js", content: "let x = 1;\nfunction  f( ){return 1}\n", file_type: "js" }) });
      await loadDocuments(d.id);
    });
    await page.waitForTimeout(1500);
    return { browser, page };
  };
  let { browser, page } = await fresh();
  const widths = await page.evaluate(() => ["doc-code-format", "doc-code-assist-open", "doc-code-snippets-open", "doc-focus-tools"].map((id) => document.getElementById(id).getBoundingClientRect().width));
  ok("the dock's own buttons are folded away at 390 (the premise)", widths.every((w) => w === 0), widths.join(","));
  const act = () => page.evaluate(() => (document.activeElement.textContent || document.activeElement.title || "").trim().slice(0, 20));
  for (const [label, check] of [
    ["Snippets", async () => (await page.evaluate(() => { const r = document.getElementById("doc-snippet-save")?.getBoundingClientRect(); return r && r.width > 0; }))],
    ["Format", async () => (await page.evaluate(() => document.querySelector(".cm-content").textContent.includes("function f()")))],
    ["Assistant", async () => (await page.evaluate(() => document.getElementById("doc-assist-send").getBoundingClientRect().width > 0))],
  ]) {
    await browser.close(); ({ browser, page } = await fresh());
    await page.locator("#doc-dock-menu > summary").focus();
    await page.waitForTimeout(600); await page.keyboard.press("Enter"); await page.waitForTimeout(300);
    ok(`${label}: Enter on the menu button opens it`, await page.evaluate(() => document.getElementById("doc-dock-menu").open));
    let presses = 0, at = "";
    if (process.env.SEQ) { const o=[]; for (let i=0;i<7;i++){await page.keyboard.press("Tab"); o.push(await act());} console.log(label,o.join(" > ")); }
    while (presses < 8 && !at.startsWith(label)) { await page.keyboard.press("Tab"); presses += 1; at = await act(); }
    ok(`${label}: reached by Tab from the menu button`, at.startsWith(label) && presses <= 5, `${presses} presses`);
    const box = await page.evaluate(() => { const r = document.activeElement.getBoundingClientRect(); return [r.top >= 0, r.bottom <= innerHeight, r.height >= 44]; });
    ok(`${label}: row on screen and 44px`, box.every(Boolean), box.join(","));
    await page.keyboard.press("Enter"); await page.waitForTimeout(900);
    ok(`${label}: Enter does its job`, await check());
  }
  await browser.close();
  console.log(bad ? `${bad} FAILED` : "all passed"); process.exit(bad ? 1 : 0);
})();
