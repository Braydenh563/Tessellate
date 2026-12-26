// perf2-1005 (audit FE-03(c)): the Library tab fetches library.js alone; the
// editors come with the first document or board. Each step's requests, the
// page errors, and whether each view drew.
//   BASE=http://127.0.0.1:8859 node perf2-1005-libsplit.js
const { boot } = require("./lib.js");
(async () => {
  const { browser, page } = await boot({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));
  let fetched = [];
  page.on("request", (r) => {
    const u = r.url();
    if (/\/js\/|\/vendor\//.test(u)) fetched.push(u.split("/").pop().split("?")[0]);
  });
  const step = async (name, fn, wait = 2500) => {
    fetched = [];
    await fn();
    await page.waitForTimeout(wait);
    return { step: name, fetched: [...new Set(fetched)] };
  };
  const out = [];
  out.push(await step("library tab", () => page.click('[data-tab="library"]'), 3500));
  out.push({
    drew: await page.evaluate(() => ({
      items: document.querySelectorAll("#tab-library .library-item, #tab-library [data-kind]").length,
      documentsLoaded: typeof saveDocument === "function" && !String(saveDocument).includes("ensureModule"),
    })),
  });
  out.push(await step("documents sub-tab", () => page.evaluate(() => {
    document.querySelector('#library-subtabs [data-target="library-view-docs"]').click();
  })));
  out.push(await step("boards sub-tab", () => page.evaluate(() => {
    document.querySelector('#library-subtabs [data-target="library-view-whiteboard"]').click();
  })));
  out.push({ views: await page.evaluate(() => ({
    docsList: document.querySelectorAll("#library-docs-list > *").length,
    boards: document.querySelectorAll("#library-view-whiteboard *").length,
  })) });
  //: L-ui-modernisation-212: a 300-item board opens on the lazy editors; seeded the way wb500perf.js
  //: does, then opened cold, so the step reads its requests, script time, long tasks and objects drawn.
  out.push(await step("open a 300-item board", () => page.evaluate(async () => {
    window.__lt = 0;
    new PerformanceObserver((l) => { window.__lt += l.getEntries().length; }).observe({ entryTypes: ["longtask"] });
    const made = await (await api("/whiteboard/boards", { method: "POST", body: JSON.stringify({ name: "perf2 300", type: "board" }) })).json();
    const jobs = [];
    for (let i = 0; i < 300; i++) {
      jobs.push(api("/whiteboard/objects", { method: "POST", body: JSON.stringify({
        kind: "text", data: { content: `Item ${i}` }, board_id: made.id, x: (i % 18) * 220, y: Math.floor(i / 18) * 110, z: 1, width: 180, height: 70 }) }));
      if (jobs.length >= 25) await Promise.all(jobs.splice(0));
    }
    await Promise.all(jobs);
    window.__t0 = performance.now();
    await openWhiteboardBoard(made.id);
    window.__openMs = Math.round(performance.now() - window.__t0);
  }), 3500));
  out.push({ board300: await page.evaluate(() => ({ objects: (wbState.objects || []).length, openMs: window.__openMs, longTasks: window.__lt })) });
  out.push(await step("files sub-tab", () => page.evaluate(() => {
    document.querySelector('#library-subtabs [data-media-kind="files"]').click();
  })));
  out.push(await step("open a document", () => page.evaluate(async () => {
    const res = await api("/documents", { method: "POST", body: JSON.stringify({ title: "perf2 split", content: "# Hi\n\nWords." }) });
    await openDocument((await res.json()).id);
  }), 3500));
  out.push({ docOpen: await page.evaluate(() => !!document.querySelector("#doc-editor, .doc-editor, .cm-editor")) });
  out.push({ errors });
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})();
