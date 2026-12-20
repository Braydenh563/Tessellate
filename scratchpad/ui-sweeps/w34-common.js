// Shared by the w34-*.js sweeps (L-ui-modernisation-643): runs one check body at 390x844 and 1440x900,
// prints PASS/FAIL lines with numbers, exits 1 on any miss.
// Usage: BASE=http://127.0.0.1:8785 node w34-<slug>.js
const { boot } = require("./lib.js");
let bad = 0;
async function run(name, body, opts = {}) {
  for (const [w, h] of [[390, 844], [1440, 900]]) {
    const { browser, page } = await boot({ viewport: { width: w, height: h }, ...(opts.ctx || {}) });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const ok = (n, c, d) => {
      if (!c) bad += 1;
      console.log(`${c ? "PASS" : "FAIL"}  ${name} @${w}  ${n}${d === undefined ? "" : "  - " + d}`);
    };
    try { await body(page, ok, w); } catch (e) { ok("sweep ran", false, String(e.message).split("\n")[0]); }
    ok("no page errors", errors.length === 0, errors.slice(0, 2).join(" | "));
    await browser.close();
  }
  process.exit(bad ? 1 : 0);
}
module.exports = { run };
