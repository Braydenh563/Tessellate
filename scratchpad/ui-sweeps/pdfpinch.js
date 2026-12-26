// Two fingers on a PDF in the viewer zoom its pages, not the whole app; one finger still scrolls them.
// The server needs pypdfium2 to draw pages.   PDF=/path/to/some.pdf BASE=http://127.0.0.1:8786 node pdfpinch.js
const fs = require("fs");
const { boot } = require("./lib.js");

(async () => {
  const { browser, page } = await boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  let failed = 0;
  const ok = (name, pass, detail) => { if (!pass) failed++; console.log(`${pass ? "PASS" : "FAIL"}  ${name}  ${detail}`); };
  await page.evaluate(async (b64) => {
    const form = new FormData();
    form.append("file", new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], "doc.pdf", { type: "application/pdf" }));
    const made = await apiJson("/media/upload", { method: "POST", body: form });
    openLightbox([{ filename: "doc.pdf", id: made.id, getUrl: () => mediaSrc(made.url) }], 0);
  }, fs.readFileSync(process.env.PDF).toString("base64"));
  await page.waitForFunction(() => document.querySelector(".lightbox-pdf-page")?.naturalWidth > 0, null, { timeout: 20000 });
  const read = () => page.evaluate(() => {
    const pages = document.querySelector(".lightbox-pdf-pages");
    const doc = document.querySelector(".lightbox-doc");
    return { scale: Number(/scale\(([\d.]+)\)/.exec(pages.style.transform)?.[1] || 1), app: visualViewport.scale, top: pages.scrollTop + doc.scrollTop };
  });
  const cdp = await page.context().newCDPSession(page);
  const touch = (type, touchPoints) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints });
  const two = (gap) => [{ x: 195 - gap, y: 420, id: 1 }, { x: 195 + gap, y: 420, id: 2 }];
  const pinch = async (from, to) => {
    await touch("touchStart", two(from));
    for (let i = 1; i <= 8; i++) { await touch("touchMove", two(from + ((to - from) * i) / 8)); await page.waitForTimeout(30); }
    await touch("touchEnd", []);
    await page.waitForTimeout(400);
    return read();
  };
  const apart = await pinch(30, 90);
  ok("fingers apart zoom the pages", apart.scale > 2 && apart.scale < 4, `pages ${apart.scale}`);
  ok("the app itself stays at 100%", Math.abs(apart.app - 1) < 0.01, `app ${apart.app}`);
  const at = apart.top;
  await touch("touchStart", [{ x: 195, y: 600, id: 1 }]);
  for (let i = 1; i <= 8; i++) { await touch("touchMove", [{ x: 195, y: 600 - i * 30, id: 1 }]); await page.waitForTimeout(20); }
  await touch("touchEnd", []);
  await page.waitForTimeout(500);
  const scrolled = await read();
  ok("one finger scrolls the zoomed pages", scrolled.top > at + 50, `${Math.round(at)} -> ${Math.round(scrolled.top)}`);
  const back = await pinch(90, 30);
  ok("fingers together zoom back out", back.scale < 1.3 && Math.abs(back.app - 1) < 0.01, `pages ${back.scale}, app ${back.app}`);
  console.log(failed ? `${failed} failed` : "all passed");
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
