// At 390 in Settings, Models: after "Keep Atlas on this machine" is pressed, does its
// toast sit over the next switch ("Hide the No model connected notices") and take the tap?
// Prints the toast and switch rects and who answers at the switch's centre.
//
//   BASE=http://127.0.0.1:8791 PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers node scratchpad/ui-sweeps/toastoverswitch.js
const { boot } = require('./lib.js');

(async () => {
  const { browser, page } = await boot({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  await page.evaluate(() => openSettingsModal());
  await page.waitForSelector('#settings-modal:not(.hidden)');
  await page.selectOption('#settings-jump', 'models');
  await page.waitForTimeout(600);
  const out = await page.evaluate(async () => {
    const keep = document.getElementById('local-only-ai');
    const hide = document.getElementById('hide-offline-notice-wrap');
    hide.scrollIntoView({ block: 'end' });
    keep.click();
    await new Promise((r) => setTimeout(r, 900));
    const all = [...document.querySelectorAll('#toast-box > .toast')]; const toast = all[0];
    const box = (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]; };
    const h = hide.getBoundingClientRect();
    const at = document.elementFromPoint(h.left + h.width / 2, h.top + h.height / 2);
    return { toast: toast && box(toast), toastText: toast && toast.textContent.trim().slice(0, 60), hide: box(hide), all: all.map((t) => [t.textContent.trim().slice(0, 30), box(t)]), answers: at && (at.closest('.toast') ? 'toast' : at.tagName + '#' + at.id) };
  });
  console.log(JSON.stringify(out));
  await browser.close();
})();
