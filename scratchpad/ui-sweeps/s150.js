const { openBoard } = require("./wb1005-lib.js");
(async () => {
  const { browser, page } = await openBoard({ viewport: { width: 1440, height: 900 } });
  page.on("response", async (r) => { if (r.status() === 422) console.log("422", r.request().postData()?.slice(0, 300), (await r.text()).slice(0, 300)); });
  await page.waitForFunction(() => typeof wbImportMermaid === "function");
  const r = await page.evaluate(async () => {
    const n = await wbImportMermaid("timeline\n title History\n section Early\n 2002 : LinkedIn\n 2004 : Facebook : Google\n section Late\n 2010 : Instagram");
    await new Promise((r) => setTimeout(r, 800));
    return { n, frames: wbState.objects.filter((o) => o.kind === "frame").length, stickies: wbState.objects.filter((o) => o.data?.sticky || JSON.parse(JSON.stringify(o.data || {})).sticky).length };
  });
  console.log(JSON.stringify(r));
  await browser.close();
})();
