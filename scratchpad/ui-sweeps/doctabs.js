// D52 (audit 1028): the editor's open files as a tab strip
// (documents-tabs.js). Opens three code files and a prose one (every kind joins), and measures
// when the strip shows, what a click, a tab's x, Delete and a middle-click do,
// the x's box against its label, and the strip at desktop and phone widths.
const { boot } = require("./lib.js");
let bad = 0;
const ok = (n, c, d) => {
  if (!c) bad += 1;
  console.log(`${c ? "PASS" : "FAIL"}  ${n}${d === undefined ? "" : "  - " + d}`);
};

(async () => {
  const width = Number(process.env.W) || 1440;
  const { browser, page } = await boot({ viewport: { width, height: 900 } });
  //: A fresh data dir asks about updates first (any time in the first seconds): answer it.
  const dismiss = async () => {
    const no = page.locator(".confirm-overlay button", { hasText: "Don't check" });
    if (await no.count()) await no.first().click();
  };
  await page.waitForTimeout(2500);
  await dismiss();
  await page.evaluate(() => switchTab("documents"));
  await page.waitForTimeout(2200);
  const ids = await page.evaluate(async () => {
    localStorage.removeItem("doc-tabs");
    const make = async (title, file_type, content) =>
      (await apiJson("/documents", { method: "POST", body: JSON.stringify({ title, content, file_type }) })).id;
    //: The newest document opens by itself when the page loads its list, so alpha.py is made last: it is the one opened first.
    const made = {};
    made.p = await make("Prose note", "md", "# prose\n");
    made.c = await make("a-very-long-file-name-that-should-be-cut-with-an-ellipsis.css", "css", "a { color: red }\n");
    made.b = await make("beta.js", "js", "console.log('b')\n");
    made.a = await make("alpha.py", "py", "print('a')\n");
    return made;
  });
  await page.evaluate(() => loadDocuments());
  const open = async (id) => {
    await dismiss();
    await page.evaluate((i) => openDocument(i), id);
    await page.waitForTimeout(1500);
  };
  const state = () =>
    page.evaluate(() => {
      const row = document.getElementById("doc-tabs-row");
      const tabs = [...document.querySelectorAll("#doc-tabs .doc-tab")];
      const r = row.getBoundingClientRect();
      return {
        hidden: row.classList.contains("hidden"),
        labels: tabs.map((t) => t.textContent),
        //: The x's box, its opacity, and the gap to its own label (negative is an overlap).
        xs: tabs.map((t) => {
          const x = t.querySelector(".doc-tab-x").getBoundingClientRect();
          const n = t.querySelector(".doc-tab-name");
          const nr = n.getBoundingClientRect();
          return { w: Math.round(x.width), h: Math.round(x.height), gap: Math.round(x.left - nr.right), op: getComputedStyle(t.querySelector(".doc-tab-x")).opacity, cut: n.scrollWidth > n.clientWidth, ellipsis: getComputedStyle(n).textOverflow };
        }),
        selected: tabs.filter((t) => t.getAttribute("aria-selected") === "true").map((t) => t.textContent),
        cur: currentDoc && currentDoc.id,
        h: Math.round(r.height),
        w: Math.round(r.width),
        stripScroll: document.getElementById("doc-tabs").scrollWidth,
        stripClient: document.getElementById("doc-tabs").clientWidth,
        pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        tabW: tabs.map((t) => Math.round(t.getBoundingClientRect().width)),
        tabH: tabs.map((t) => Math.round(t.getBoundingClientRect().height)),
      };
    });

  await open(ids.a);
  let s = await state();
  ok("one code file: no strip", s.hidden && s.labels.length === 0, JSON.stringify(s.labels));
  await open(ids.b);
  s = await state();
  ok("two code files: strip shows both", !s.hidden && s.labels.join("|") === "alpha.py|beta.js", s.labels.join("|"));
  ok("the open file is the selected tab", s.selected.join() === "beta.js");
  await open(ids.c);
  s = await state();
  ok("three tabs in the order opened", s.labels.length === 3 && s.labels[2].startsWith("a-very-long"));
  console.log(`  strip ${s.w}x${s.h}, tab widths ${s.tabW}, tab heights ${s.tabH}, strip scroll ${s.stripScroll}/${s.stripClient}, page overflow ${s.pageOverflow}`);
  ok("a long name is cut at 14rem (224px)", Math.max(...s.tabW) <= 226);
  ok("no horizontal page overflow", s.pageOverflow <= 0);
  console.log(`  x boxes ${JSON.stringify(s.xs)}`);
  ok("every x is at least 24px square", s.xs.every((x) => x.w >= 24 && x.h >= 24));
  ok("no x overlaps its label", s.xs.every((x) => x.gap >= 0));
  ok("the long name is cut with an ellipsis", s.xs[2].cut && s.xs[2].ellipsis === "ellipsis");
  // Every tab closes itself with its own x: always there and never faded (0.6 was 2.55:1 on the light card; the colour is quiet instead).
  ok("every x shows at rest, none of them faded", s.xs.every((x) => x.op === "1"), s.xs.map((x) => x.op).join());
  await page.hover('#doc-tabs .doc-tab:has-text("beta.js")');
  await page.waitForTimeout(400);
  s = await state();
  ok("pointing at a tab shows its x", s.xs[1].op === "1");
  await page.click('#doc-tabs .doc-tab:has-text("beta.js") .doc-tab-x');
  await page.waitForTimeout(1200);
  s = await state();
  ok("the x on another tab closes it and the open file stays", s.cur === ids.c && s.labels.join("|") === `alpha.py|${s.labels[1]}` && !s.labels.includes("beta.js"), `${s.labels.join("|")} cur ${s.cur}`);
  await open(ids.b);
  await dismiss();
  await page.click('#doc-tabs .doc-tab:has-text("alpha.py")');
  await page.waitForTimeout(1500);
  s = await state();
  ok("a click opens that file and keeps the order", s.cur === ids.a && s.labels[0] === "alpha.py" && s.selected.join() === "alpha.py", s.labels.join("|"));
  await page.keyboard.press("Tab");
  await page.focus('#doc-tabs .doc-tab[aria-selected="true"]');
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(1500);
  s = await state();
  ok("ArrowRight opens the next tab", s.cur === ids.c, String(s.cur));
  await page.click('#doc-tabs .doc-tab[aria-selected="true"] .doc-tab-x');
  await page.waitForTimeout(1500);
  s = await state();
  ok("the open tab's x drops it and opens its right neighbour", s.labels.join("|") === "alpha.py|beta.js" && s.cur === ids.b, `${s.labels.join("|")} cur ${s.cur}`);
  await open(ids.c);
  await page.focus('#doc-tabs .doc-tab[aria-selected="true"]');
  await page.keyboard.press("Delete");
  await page.waitForTimeout(1500);
  s = await state();
  const focusInStrip = await page.evaluate(() => document.activeElement?.getAttribute("aria-selected") === "true");
  ok("Delete on the focused tab closes it, focus stays on the open tab", s.cur === ids.b && s.labels.join("|") === "alpha.py|beta.js" && focusInStrip, `${s.labels.join("|")} cur ${s.cur} focus ${focusInStrip}`);
  await page.click('#doc-tabs .doc-tab:has-text("alpha.py")', { button: "middle" });
  await page.waitForTimeout(800);
  s = await state();
  ok("middle-click closes another tab; one left hides the strip", s.hidden && s.cur === ids.b, `${s.labels.join("|")} hidden ${s.hidden}`);
  await open(ids.a);
  await open(ids.p);
  s = await state();
  ok("a prose document joins the strip", !s.hidden && s.labels.join("|") === "beta.js|alpha.py|Prose note" && s.selected.join() === "Prose note", s.labels.join("|"));
  //: Where the strip sits on a prose page: above the breadcrumb and the editor, never over them.
  const box = await page.evaluate(() => {
    const r = (id) => document.getElementById(id)?.getBoundingClientRect();
    const row = r("doc-tabs-row"), panes = r("doc-panes");
    return { rowBottom: Math.round(row.bottom), panesTop: Math.round(panes.top), h: Math.round(row.height) };
  });
  ok("on a prose page the strip sits above the editor", box.rowBottom <= box.panesTop, JSON.stringify(box));
  await open(ids.b);
  s = await state();
  ok("back on a code file the strip keeps every tab", !s.hidden && s.labels.length === 3, s.labels.join("|"));
  await page.evaluate(() => $("doc-back").click());
  await page.waitForTimeout(800);
  s = await state();
  const shownOnList = await page.evaluate(() => document.getElementById("doc-tabs-row").offsetParent !== null);
  ok("the Library list does not show the strip", !shownOnList);
  await page.evaluate(async (id) => apiJson(`/documents/${id}`, { method: "DELETE" }), ids.b);
  await page.evaluate(() => loadDocuments());
  await page.waitForTimeout(1200);
  await open(ids.c);
  s = await state();
  ok("a deleted file leaves the strip", !s.labels.includes("beta.js"), s.labels.join("|"));
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
