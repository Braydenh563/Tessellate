// L-ui-modernisation-646: counts the controls the status bar and Chat draw, against a running app.
//   BASE=http://127.0.0.1:8787 node scratchpad/ui-sweeps/controlcounts.js      (WIDTH/HEIGHT/THEME as lib.js reads them)
// Measured on the showcase notebook at 1440 by 900: status bar 14 (10 an icon alone, beside the status dot), Chat 13. The source lint
// (tests/test_control_counts_646.py) holds what index.html declares; this holds what is drawn.
const { boot } = require("./lib.js");
const STATUS_MOST = 14, STATUS_ICON_ONLY_MOST = 10, CHAT_MOST = 13;
(async () => {
  const W = +process.env.WIDTH || 1440, H = +process.env.HEIGHT || 900;
  const { browser, page } = await boot({ viewport: { width: W, height: H } });
  await page.waitForTimeout(800);
  const drawn = (root, skip) => page.evaluate(([root, skip]) => {
    const r = document.querySelector(root);
    if (!r) return null;
    return [...r.querySelectorAll("button, select, textarea, input:not([type=hidden]):not([type=file])")]
      .filter((e) => e.offsetParent && e.getBoundingClientRect().width > 1 && !(skip && e.closest(skip)))
      // A styled select draws an opener button beside its native select: one control, counted once.
      .filter((e) => !(e.tagName === "SELECT" && e.parentElement.querySelector(".select-opener")))
      .map((e) => ({ id: e.id || e.className.toString().slice(0, 24), named: !!e.textContent.trim() && e.getBoundingClientRect().width > 44 }));
  }, [root, skip]);
  let fails = 0;
  const check = (name, ok, detail) => { console.log((ok ? "PASS " : "FAIL ") + name + " " + detail); if (!ok) fails++; };
  const bar = await drawn("#status-bar");
  if (W >= 820) {
    check("status bar controls", bar.length <= STATUS_MOST, `${bar.length} <= ${STATUS_MOST}`);
    const icons = bar.filter((c) => !c.named && c.id !== "ai-status");
    check("status bar icon-only", icons.length <= STATUS_ICON_ONLY_MOST, `${icons.length} <= ${STATUS_ICON_ONLY_MOST} (${icons.map((c) => c.id).join(" ")})`);
  }
  await page.evaluate(() => document.querySelector('[data-tab="chat"]').click());
  await page.waitForTimeout(1500);
  // The model notice and Back to top are not the composer's own controls.
  const chat = await drawn("#chat-main .chat-dock", ".chat-notice, .model-offer, .scroll-top, .split-button, [data-notice]");
  const own = chat.filter((c) => !/split-button|kebab-opener|icon-only$|scroll-top/.test(c.id) || c.id === "chat-dock-more-btn");
  check("chat controls", own.length <= CHAT_MOST, `${own.length} <= ${CHAT_MOST} (${own.map((c) => c.id).join(" ")})`);
  await browser.close();
  process.exit(fails ? 1 : 0);
})();
